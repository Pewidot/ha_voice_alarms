"""Voice commands for alarms that work without an AI.

The sentences are registered with the Home Assistant conversation agent as
sentence triggers, one trigger per language. Assist handles them locally,
and AI agents do too when "Prefer handling commands locally" is on.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import logging
import re
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import (
    CONF_MEDIA_PLAYER,
    CONF_SNOOZE_DURATION,
    DEFAULT_SNOOZE_DURATION,
    DOMAIN,
    WEEKDAYS,
)
from .devices import device_for_satellite, media_player_for_device
from .voice_lang import ACTIONS, SENTENCES, TEXTS, at_time
from .voice_parse import (
    LANGUAGES,
    SpokenTime,
    is_valid,
    normalize,
    parse_days,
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


def async_setup_voice(hass: HomeAssistant) -> Callable[[], None] | None:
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

    removers = []
    for lang in LANGUAGES:
        action_of: dict[str, str] = {}
        sentences: list[str] = []
        for action in ACTIONS:
            for sentence in SENTENCES[lang][action]:
                sentences.append(sentence)
                action_of[_key(sentence)] = action
        handler = VoiceHandler(hass, lang, action_of)
        removers.append(register(sentences, handler.async_handle))

    def remove() -> None:
        for remover in removers:
            remover()

    return remove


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
                (a for s, a in (("when", "set"), ("query", "delete"), ("minutes", "snooze")) if s in slots),
                None,
            )
        if action is None:
            _LOGGER.warning("Could not tell which alarm command was meant: %s", user_input.text)
            return self.text["error"]

        manager = self.hass.data.get(DOMAIN, {}).get("alarm_manager")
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
                return self.text["invalid_time"].format(
                    text=f"{spoken.hour}:{spoken.minute:02d}"
                )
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
