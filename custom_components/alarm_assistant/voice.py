"""Voice commands for alarms and timers that work without an AI.

The sentences are registered with the Home Assistant conversation agent as
sentence triggers, one trigger per language. Assist handles them locally,
and AI agents do too when "Prefer handling commands locally" is on.
Sentence triggers come before the built-in intents, so while timers are on
the timer sentences here replace the built-in timers of Home Assistant.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import logging
import re
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from .const import (
    CONF_MEDIA_PLAYER,
    CONF_SNOOZE_DURATION,
    DEFAULT_SNOOZE_DURATION,
    DOMAIN,
    SIGNAL_UPDATE,
    WEEKDAYS,
)
from .devices import device_for_satellite, media_player_for_device
from .voice_lang import (
    ALARM_ACTIONS,
    RING_STOP,
    SENTENCES,
    TEXTS,
    TIMER_ACTIONS,
    at_time,
    clock,
    say_duration,
)
from .voice_parse import (
    LANGUAGES,
    SpokenTime,
    is_valid,
    normalize,
    parse_days,
    parse_duration,
    parse_minutes,
    parse_relative,
    parse_time,
    resolve_hour,
    split_name,
)

_LOGGER = logging.getLogger(__name__)

DEFAULT_NAMES = {normalize(TEXTS[lang]["default_name"], lang) for lang in LANGUAGES}


def _register_function(hass: HomeAssistant) -> Callable | None:
    """Return a function that registers trigger sentences, for this HA version."""
    try:
        from homeassistant.components.conversation import agent_manager

        manager = agent_manager.get_agent_manager(hass)
        if hasattr(manager, "register_trigger"):
            # 2025.x and newer
            return lambda sentences, cb: manager.register_trigger(
                sentences=sentences, trigger_callback=cb
            )
        from homeassistant.components.conversation.const import DATA_DEFAULT_ENTITY

        agent = hass.data.get(DATA_DEFAULT_ENTITY)
        if agent is not None and hasattr(agent, "register_trigger"):
            # 2025.1
            return lambda sentences, cb: agent.register_trigger(sentences, cb)
    except (ImportError, AttributeError, KeyError) as err:
        _LOGGER.debug("Sentence triggers are not available: %s", err)
    return None


def async_setup_voice(
    hass: HomeAssistant, alarms: bool = True, timers: bool = False
) -> Callable[[], None] | None:
    """Register the voice commands. Returns a function that removes them."""
    if "conversation" not in hass.config.components:
        _LOGGER.info("Conversation is not set up, voice commands without AI are off")
        return None
    register = _register_function(hass)
    if register is None:
        _LOGGER.warning(
            "This Home Assistant version does not offer sentence triggers, "
            "voice commands without AI are off"
        )
        return None

    # Timer commands first: "stop the timer" must not count as an alarm stop
    actions = (TIMER_ACTIONS if timers else ()) + (ALARM_ACTIONS if alarms else ())
    removers = [_register_actions(hass, register, lang, actions) for lang in LANGUAGES]

    # A plain "stop" only belongs to us while something rings. Otherwise
    # Home Assistant keeps it, for example to pause music.
    ring_stop: list[Callable[[], None]] = []

    @callback
    def update_ring_stop() -> None:
        data = hass.data.get(DOMAIN, {})
        alarm_manager = data.get("alarm_manager")
        timer_manager = data.get("timer_manager")
        ringing = bool(
            (alarm_manager and alarm_manager.ringing_alarms())
            or (timer_manager and timer_manager.ringing_timers())
        )
        if ringing and not ring_stop:
            ring_stop.extend(
                _register_actions(hass, register, lang, (RING_STOP,))
                for lang in LANGUAGES
            )
        elif not ringing and ring_stop:
            for remover in ring_stop:
                remover()
            ring_stop.clear()

    unsub = async_dispatcher_connect(hass, SIGNAL_UPDATE, update_ring_stop)
    update_ring_stop()

    def remove() -> None:
        unsub()
        for remover in removers + ring_stop:
            remover()
        ring_stop.clear()

    return remove


def _register_actions(
    hass: HomeAssistant, register: Callable, lang: str, actions: tuple[str, ...]
) -> Callable[[], None]:
    """Register one trigger with the sentences of these actions in a language."""
    action_of: dict[str, str] = {}
    sentences: list[str] = []
    for action in actions:
        for sentence in SENTENCES[lang][action]:
            sentences.append(sentence)
            action_of[_key(sentence)] = action
    handler = VoiceHandler(hass, lang, action_of)
    return register(sentences, handler.async_handle)


def _key(template: str) -> str:
    return " ".join(template.split()).lower()


class VoiceHandler:
    """Answer the voice commands of one language."""

    def __init__(self, hass: HomeAssistant, lang: str, action_of: dict[str, str]):
        """Initialize the handler."""
        self.hass = hass
        self.lang = lang
        self.text = TEXTS[lang]
        self._action_of = action_of

    # -- entry point -------------------------------------------------------

    async def async_handle(self, user_input: Any, result: Any) -> str | None:
        """Handle a matched sentence and return the spoken answer.

        Every language has its own trigger, and a sentence can match the
        sentences of another language too ("snooze" is the same in English
        and German). Only the handler for the language of the request acts,
        the others return None so Home Assistant uses the right answer.
        """
        language = getattr(user_input, "language", None) or self.hass.config.language
        if (language or "").lower().replace("_", "-").split("-")[0] != self.lang:
            return None

        slots = {
            name: str(entity.text or entity.value).strip()
            for name, entity in result.entities.items()
        }
        action = None
        if (sentence := getattr(result, "intent_sentence", None)) is not None:
            action = self._action_of.get(_key(sentence.text))
        if action is None:
            # Fall back to the slot that was filled
            action = next(
                (
                    a
                    for s, a in (
                        ("when", "set"),
                        ("query", "delete"),
                        ("minutes", "snooze"),
                        ("duration", "timer_set"),
                    )
                    if s in slots
                ),
                None,
            )
        if action is None:
            _LOGGER.warning("Could not tell which alarm command was meant: %s", user_input.text)
            return self.text["error"]

        key = "timer_manager" if action.startswith("timer_") else "alarm_manager"
        manager = self.hass.data.get(DOMAIN, {}).get(key)
        if manager is None:
            return self.text["not_loaded"]

        device_id = getattr(user_input, "device_id", None)
        if satellite := getattr(user_input, "satellite_id", None):
            device_id = device_for_satellite(self.hass, satellite) or device_id

        _LOGGER.debug("Voice command %s (%s): %s", action, self.lang, slots)
        try:
            return await getattr(self, f"_{action}")(manager, slots, device_id)
        except Exception:
            _LOGGER.exception("Voice command %s failed", action)
            return self.text["error"]

    # -- helpers -----------------------------------------------------------

    def _config(self) -> dict:
        return self.hass.data.get(DOMAIN, {}).get("config", {})

    def _join(self, items: list[str]) -> str:
        if len(items) <= 1:
            return "".join(items)
        return f"{', '.join(items[:-1])} {self.text['joiner']} {items[-1]}"

    def _when(self, alarm: dict, when: datetime | None) -> str:
        days = alarm.get("repeat_days")
        if days and alarm.get("enabled"):
            days = [d for d in WEEKDAYS if d in days]
            if days == WEEKDAYS:
                return self.text["every_day"]
            if days == WEEKDAYS[:5]:
                return self.text["weekdays"]
            if days == WEEKDAYS[5:]:
                return self.text["weekends"]
            names = [self.text["days"][WEEKDAYS.index(d)] for d in days]
            return self.text["every"].format(days=self._join(names))
        return self._day_of(when)

    def _day_of(self, when: datetime | None) -> str:
        if when is None:
            return ""
        today = dt_util.now().date()
        if when.date() == today:
            return self.text["today"]
        if when.date() == today + timedelta(days=1):
            return self.text["tomorrow"]
        return self.text["on_day"].format(day=self.text["days"][when.weekday()])

    def _is_default_name(self, name: str) -> bool:
        return normalize(name, self.lang) in DEFAULT_NAMES

    def _item(self, alarm: dict, when: datetime) -> str:
        parts = [] if self._is_default_name(alarm["name"]) else [alarm["name"]]
        parts += [self._when(alarm, when), at_time(self.lang, when.hour, when.minute)]
        return " ".join(p for p in parts if p)

    def _list_text(self, manager) -> str:
        upcoming = manager.upcoming()
        if not upcoming:
            return self.text["list_none"]
        items = self._join([self._item(alarm, when) for when, alarm in upcoming])
        if len(upcoming) == 1:
            return self.text["list_one"].format(items=items)
        return self.text["list_many"].format(count=len(upcoming), items=items)

    def _next_time(self, manager, hour: int, minute: int) -> datetime:
        return manager._calculate_next_trigger(hour, minute, None)

    def _hour_options(self, spoken: SpokenTime) -> set[int]:
        """Possible 24 hour values of a spoken hour, for matching alarms."""
        if spoken.exact or spoken.hour > 12 or spoken.period:
            return {resolve_hour(spoken, lambda c: c)}
        return {spoken.hour % 12, spoken.hour % 12 + 12}

    # -- actions -----------------------------------------------------------

    async def _set(self, manager, slots, device_id) -> str:
        text = slots.get("when", "")
        rest, name = split_name(text, self.lang)
        if name and parse_time(rest, self.lang) is None:
            # "called gym for 7": the time came after the name
            for prep in self.text["time_preps"]:
                if match := re.search(rf"\s{re.escape(prep)}\s", f" {name} ", re.I):
                    head, tail = f" {name} "[: match.start()], f" {name} "[match.end() :]
                    if parse_time(tail, self.lang) or parse_relative(tail, self.lang):
                        name, rest = head.strip(), f"{rest} {tail}".strip()
                        break

        days, single_day = parse_days(rest, self.lang)
        minutes = parse_relative(rest, self.lang)
        if single_day and minutes is None:
            day = next(
                (
                    self.text["days"][i]
                    for i, d in enumerate(normalize(n, self.lang) for n in self.text["days"])
                    if re.search(rf"\b{d}", normalize(rest, self.lang))
                ),
                self.text["days"][0],
            )
            return self.text["single_day"].format(day=day)

        if minutes is not None:
            when = dt_util.now() + timedelta(minutes=minutes)
            hour, minute, days = when.hour, when.minute, None
        else:
            spoken = parse_time(rest, self.lang)
            if spoken is None:
                return self.text["bad_time"]
            if not is_valid(spoken):
                text = (
                    f"{spoken.hour}:{spoken.minute:02d}"
                    if self.lang == "en"
                    else clock(self.lang, spoken.hour, spoken.minute)
                )
                return self.text["invalid_time"].format(text=text)
            if days:
                # Repeating alarms are morning alarms unless said otherwise
                hour = resolve_hour(spoken, lambda c: c)
            else:
                hour = resolve_hour(
                    spoken,
                    lambda c: sorted(c, key=lambda h: self._next_time(manager, h, spoken.minute)),
                )
            minute = spoken.minute

        media_player = media_player_for_device(self.hass, device_id)
        alarm = await manager.async_add_alarm(
            name=name or self.text["default_name"],
            time=f"{hour:02d}:{minute:02d}",
            repeat_days=days,
            media_player=media_player,
        )
        label = (
            self.text["named_alarm"].format(name=name)
            if name
            else self.text["your_alarm"]
        )
        answer = self.text["set"].format(
            alarm=label,
            when=self._when(alarm, manager.next_ring(alarm)),
            at=at_time(self.lang, hour, minute),
        )
        if not media_player and not self._config().get(CONF_MEDIA_PLAYER):
            answer += self.text["no_speaker"]
        return answer

    async def _list(self, manager, slots, device_id) -> str:
        return self._list_text(manager)

    async def _next(self, manager, slots, device_id) -> str:
        upcoming = manager.upcoming()
        if not upcoming:
            return self.text["list_none"]
        when, alarm = upcoming[0]
        fields = {
            "when": self._day_of(when),
            "at": at_time(self.lang, when.hour, when.minute),
        }
        if self._is_default_name(alarm["name"]):
            return self.text["next"].format(**fields)
        return self.text["next_named"].format(name=alarm["name"], **fields)

    def _deleted_count(self, count: int) -> str:
        if count == 1:
            return self.text["deleted_single"]
        return self.text["deleted_many"].format(count=count)

    async def _delete_all(self, manager, slots, device_id) -> str:
        ids = [a["id"] for a in manager.alarms()]
        if not ids:
            return self.text["list_none"]
        count = await manager.async_delete_alarms(ids)
        return self._deleted_count(count)

    async def _delete(self, manager, slots, device_id) -> str:
        query = slots.get("query", "").strip()
        alarms = manager.alarms()

        if not query:
            if manager.ringing_alarms():
                # "Cancel the alarm" while it rings means stop it
                return await self._stop(manager, slots, device_id)
            enabled = [a for a in alarms if a["enabled"]]
            if len(enabled) == 1:
                return await self._delete_found(manager, enabled)
            if not enabled:
                return self.text["list_none"]
            first = manager.upcoming()[0][0]
            return self.text["which"].format(
                list=self._list_text(manager),
                at=at_time(self.lang, first.hour, first.minute),
            )

        if normalize(query, self.lang) in {
            normalize(w, self.lang) for w in self.text["all_words"]
        }:
            return await self._delete_all(manager, slots, device_id)

        rest, name = split_name(query, self.lang)
        found: list[dict] = []
        spoken = parse_time(rest, self.lang) if not name else None
        if spoken and is_valid(spoken):
            hours = self._hour_options(spoken)
            found = [
                a
                for a in alarms
                if int(a["time"][:2]) in hours and int(a["time"][3:5]) == spoken.minute
            ]
        if not found:
            wanted = normalize(name or rest, self.lang)
            for alarm in alarms:
                alarm_name = normalize(alarm["name"], self.lang)
                if self._is_default_name(alarm["name"]):
                    if wanted == alarm_name:
                        found.append(alarm)
                elif wanted and (wanted in alarm_name or alarm_name in wanted):
                    found.append(alarm)
        if not found:
            return self.text["not_found"].format(
                query=query, list=self._list_text(manager)
            )
        return await self._delete_found(manager, found)

    async def _delete_found(self, manager, alarms: list[dict]) -> str:
        count = await manager.async_delete_alarms([a["id"] for a in alarms])
        if len(alarms) > 1:
            return self._deleted_count(count)
        alarm = alarms[0]
        if not self._is_default_name(alarm["name"]):
            return self.text["deleted_named"].format(name=alarm["name"])
        hour, minute = int(alarm["time"][:2]), int(alarm["time"][3:5])
        return self.text["deleted_one"].format(at=at_time(self.lang, hour, minute))

    async def _stop(self, manager, slots, device_id) -> str:
        stopped = await manager.async_stop_all_ringing("stopped")
        if not stopped:
            return self.text["not_ringing"]
        if len(stopped) == 1:
            return self.text["stopped"]
        return self.text["stopped_many"].format(count=len(stopped))

    async def _snooze(self, manager, slots, device_id) -> str:
        if not manager.ringing_alarms():
            return self.text["not_ringing"]
        if "minutes" in slots:
            minutes = parse_minutes(slots["minutes"], self.lang)
            if minutes is None or not 1 <= minutes <= 120:
                return self.text["bad_minutes"]
        else:
            minutes = int(
                self._config().get(CONF_SNOOZE_DURATION, DEFAULT_SNOOZE_DURATION)
            )
        await manager.async_snooze_ringing(minutes)
        return self.text["snoozed"].format(minutes=minutes)

    async def _ring_stop(self, manager, slots, device_id) -> str:
        """A plain "stop" ends whatever rings, alarms and timers."""
        stopped = await manager.async_stop_all_ringing("stopped")
        timers = self.hass.data.get(DOMAIN, {}).get("timer_manager")
        timer_count = await timers.async_stop_ringing() if timers else 0
        if len(stopped) > 1:
            return self.text["stopped_many"].format(count=len(stopped))
        if stopped:
            return self.text["stopped"]
        if timer_count:
            return self.text["timer_stopped"]
        return self.text["not_ringing"]

    # -- timers --------------------------------------------------------------

    def _timer_name(self, raw: str | None) -> str | None:
        """Drop filler words a wildcard picked up: "mir ein" is not a name."""
        if not raw:
            return None
        fillers = {normalize(w, self.lang) for w in self.text["name_fillers"]}
        words = [w for w in raw.split() if normalize(w, self.lang) not in fillers]
        return " ".join(words).strip(" .,!?") or None

    def _find_timers(self, timers, name: str | None) -> list[dict]:
        running = timers.timers()
        if not name:
            return running
        wanted = normalize(name, self.lang)
        return [
            t
            for t in running
            if wanted in normalize(t["name"], self.lang)
            or normalize(t["name"], self.lang) in wanted
        ]

    def _is_default_timer_name(self, name: str) -> bool:
        return normalize(name, self.lang) in {
            normalize(TEXTS[lang]["timer_default_name"], lang) for lang in LANGUAGES
        }

    async def _timer_set(self, timers, slots, device_id) -> str:
        rest, name = split_name(slots.get("duration", ""), self.lang)
        name = self._timer_name(name or slots.get("name"))
        seconds = parse_duration(rest, self.lang)
        if seconds is None:
            return self.text["bad_duration"]
        media_player = media_player_for_device(self.hass, device_id)
        await timers.async_start_timer(
            name=name or self.text["timer_default_name"],
            duration_seconds=seconds,
            media_player=media_player,
        )
        duration = say_duration(self.lang, seconds)
        if name:
            answer = self.text["timer_set_named"].format(name=name, duration=duration)
        else:
            answer = self.text["timer_set"].format(duration=duration)
        if not media_player and not self._config().get(CONF_MEDIA_PLAYER):
            answer += self.text["no_speaker"]
        return answer

    async def _timer_cancel(self, timers, slots, device_id) -> str:
        if timers.ringing_timers():
            # "Stop the timer" while it rings means silence it
            await timers.async_stop_ringing()
            return self.text["timer_stopped"]
        if not timers.timers():
            return self.text["timer_none"]
        name = self._timer_name(slots.get("name"))
        found = self._find_timers(timers, name)
        if not found:
            return self.text["timer_not_found"].format(name=name)
        count = await timers.async_cancel_timers([t["id"] for t in found])
        if count == 1:
            return self.text["timer_cancelled"]
        return self.text["timers_cancelled"].format(count=count)

    async def _timer_status(self, timers, slots, device_id) -> str:
        if not timers.timers():
            return self.text["timer_none"]
        name = self._timer_name(slots.get("name"))
        found = self._find_timers(timers, name)
        if not found:
            return self.text["timer_not_found"].format(name=name)
        now = dt_util.now()

        def left(timer: dict) -> str:
            seconds = round((timer["end_time"] - now).total_seconds())
            return say_duration(self.lang, max(seconds, 1))

        if len(found) == 1:
            timer = found[0]
            if self._is_default_timer_name(timer["name"]):
                return self.text["timer_left"].format(left=left(timer))
            return self.text["timer_left_named"].format(
                name=timer["name"], left=left(timer)
            )
        items = self._join(
            [
                left(t) if self._is_default_timer_name(t["name"]) else f"{t['name']} {left(t)}"
                for t in found
            ]
        )
        return self.text["timers_left"].format(count=len(found), items=items)
