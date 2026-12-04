"""Alarm manager for scheduling and triggering alarms."""
import asyncio
import logging
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_point_in_time
from homeassistant.util import dt as dt_util

from .alarm_storage import AlarmStorage
from .const import (
    CONF_AUTO_DISMISS_DURATION,
    CONF_MEDIA_PLAYER,
    DEFAULT_AUTO_DISMISS_DURATION,
    DOMAIN,
    EVENT_ALARM_RINGING,
    EVENT_ALARM_STOPPED,
    RINGING_CHECK_INTERVAL,
    RINGING_RESTART_GRACE,
    SIGNAL_UPDATE,
)
from .led import KIND_ALARM, LedController
from .sound import async_play_sound

_LOGGER = logging.getLogger(__name__)


class AlarmManager:
    """Manages alarm scheduling and triggering."""

    def __init__(self, hass: HomeAssistant, led: LedController):
        """Initialize the alarm manager."""
        self.hass = hass
        self.led = led
        self.storage = AlarmStorage()
        self._scheduled_timers = {}
        self._auto_dismiss_timers = {}
        self._ringing_watchdogs = {}
        self._snooze_timers = {}
        self._snoozed_until: dict[int, datetime] = {}
        self._running = False

    async def start(self):
        """Start the alarm manager and schedule all alarms."""
        if self._running:
            return

        self._running = True
        _LOGGER.info("Starting alarm manager")

        # Load and schedule all enabled alarms
        alarms = self.storage.get_enabled_alarms()
        for alarm in alarms:
            await self._schedule_alarm(alarm)
        self._notify()

        _LOGGER.info("Alarm manager started with %d active alarms", len(alarms))

    def _notify(self) -> None:
        """Tell the entities that alarms changed."""
        async_dispatcher_send(self.hass, SIGNAL_UPDATE)

    def alarms(self) -> list[dict]:
        """Return all stored alarms."""
        return self.storage.get_all_alarms()

    def ringing_alarms(self) -> dict:
        """Return the ringing alarms: alarm_id -> {"media_player", "name"}."""
        return dict(self._ringing())

    def next_ring(self, alarm: dict) -> datetime | None:
        """Return when an alarm rings next, counting a pending snooze."""
        times = []
        if snoozed := self._snoozed_until.get(alarm["id"]):
            times.append(snoozed)
        if alarm.get("enabled"):
            hour, minute = map(int, alarm["time"].split(":"))
            if regular := self._calculate_next_trigger(
                hour, minute, alarm.get("repeat_days")
            ):
                times.append(regular)
        return min(times) if times else None

    def upcoming(self) -> list[tuple[datetime, dict]]:
        """Return (next ring, alarm) for every alarm that will ring, soonest first."""
        result = []
        for alarm in self.alarms():
            if (when := self.next_ring(alarm)) is not None:
                result.append((when, alarm))
        result.sort(key=lambda item: item[0])
        return result

    async def async_add_alarm(
        self,
        name: str,
        time: str,
        repeat_days: list[str] | None = None,
        sound: str | None = None,
        media_player: str | None = None,
    ) -> dict:
        """Store and schedule a new alarm."""
        alarm_id = self.storage.add_alarm(
            name=name,
            time=time,
            repeat_days=repeat_days,
            sound=sound,
            media_player=media_player,
        )
        alarm = self.storage.get_alarm(alarm_id)
        await self._schedule_alarm(alarm)
        self._notify()
        return alarm

    async def stop(self):
        """Stop the alarm manager and cancel all scheduled alarms."""
        _LOGGER.info("Stopping alarm manager")
        self._running = False

        # Cancel all scheduled timers
        for timer_cancel in self._scheduled_timers.values():
            timer_cancel()
        self._scheduled_timers.clear()

        # Cancel all auto-dismiss timers
        for timer_cancel in self._auto_dismiss_timers.values():
            timer_cancel()
        self._auto_dismiss_timers.clear()

        # Cancel pending snoozes
        for timer_cancel in self._snooze_timers.values():
            timer_cancel()
        self._snooze_timers.clear()
        self._snoozed_until.clear()

        # Silence anything still ringing and give the LED ring back
        await self.async_stop_all_ringing("unloaded")

        # Cancel all ringing watchdogs
        for task in self._ringing_watchdogs.values():
            task.cancel()
        self._ringing_watchdogs.clear()

    async def _schedule_alarm(self, alarm: dict):
        """Schedule a single alarm."""
        alarm_id = alarm["id"]
        time_str = alarm["time"]
        repeat_days = alarm.get("repeat_days")

        try:
            # Parse the alarm time
            hour, minute = map(int, time_str.split(":"))

            # Calculate next trigger time
            next_trigger = self._calculate_next_trigger(hour, minute, repeat_days)

            if next_trigger:
                # Schedule the alarm. The callback must be a coroutine function
                # so it runs on the event loop - a plain lambda would be run in
                # an executor thread, where async_create_task raises RuntimeError
                async def _handle_trigger(now, alarm=alarm):
                    await self._trigger_alarm(alarm)

                # Never keep two timers for the same alarm, or it rings twice
                if old_cancel := self._scheduled_timers.pop(alarm_id, None):
                    old_cancel()
                timer_cancel = async_track_point_in_time(
                    self.hass, _handle_trigger, next_trigger
                )
                self._scheduled_timers[alarm_id] = timer_cancel
                _LOGGER.info(
                    "Scheduled alarm %d (%s) for %s",
                    alarm_id,
                    alarm["name"],
                    next_trigger,
                )

        except Exception as e:
            _LOGGER.error("Error scheduling alarm %d: %s", alarm_id, e)

    def _calculate_next_trigger(
        self, hour: int, minute: int, repeat_days: list[str] | None
    ) -> datetime | None:
        """Calculate the next trigger time for an alarm."""
        now = dt_util.now()

        # Create a timezone-aware datetime for today at the alarm time
        # Start with the beginning of today in local timezone
        today_start = dt_util.start_of_local_day()
        alarm_time = today_start.replace(hour=hour, minute=minute, second=0, microsecond=0)

        if repeat_days:
            # Repeating alarm - find next occurrence
            day_map = {
                "mon": 0,
                "tue": 1,
                "wed": 2,
                "thu": 3,
                "fri": 4,
                "sat": 5,
                "sun": 6,
            }
            target_days = [day_map[day.lower()] for day in repeat_days if day.lower() in day_map]

            if not target_days:
                return None

            # Find the next day that matches
            for days_ahead in range(8):  # Check up to 7 days ahead + today
                check_time = today_start + timedelta(days=days_ahead)
                check_time = check_time.replace(hour=hour, minute=minute, second=0, microsecond=0)

                if check_time.weekday() in target_days and check_time > now:
                    return check_time

            return None
        else:
            # One-time alarm
            if alarm_time > now:
                return alarm_time
            else:
                # If time has passed today, schedule for tomorrow
                tomorrow_time = today_start + timedelta(days=1)
                alarm_time = tomorrow_time.replace(hour=hour, minute=minute, second=0, microsecond=0)
                return alarm_time

    def _ringing(self) -> dict:
        """Return the ringing alarms: alarm_id -> {"media_player", "name"}."""
        return self.hass.data.setdefault(DOMAIN, {}).setdefault("ringing_alarms", {})

    async def _trigger_alarm(self, alarm: dict, snoozed: bool = False):
        """Trigger an alarm (play sound, send notification, etc.)."""
        alarm_id = alarm["id"]
        # Forget the timer that fired. A snooze leaves the regular schedule
        # (the next ring of a repeating alarm) alone.
        if snoozed:
            self._snooze_timers.pop(alarm_id, None)
            self._snoozed_until.pop(alarm_id, None)
        elif cancel := self._scheduled_timers.pop(alarm_id, None):
            cancel()  # no-op when it fired, stops a pending one otherwise

        # The alarm may have been deleted since it was scheduled
        current = self.storage.get_alarm(alarm_id)
        if current is None:
            _LOGGER.info("Alarm %d was deleted, not ringing", alarm_id)
            return
        if not snoozed:
            alarm = current

        alarm_name = alarm["name"]
        alarm_sound = alarm.get("sound")
        alarm_media_player = alarm.get("media_player")

        _LOGGER.info("Triggering alarm %d: %s", alarm_id, alarm_name)

        try:
            # Resolve effective media player
            config_data = self.hass.data.get(DOMAIN, {}).get("config", {})
            effective_media_player = alarm_media_player or config_data.get(CONF_MEDIA_PLAYER)

            self._ringing()[alarm_id] = {
                "media_player": effective_media_player,
                "name": alarm_name,
            }
            self.hass.bus.async_fire(
                EVENT_ALARM_RINGING,
                {
                    "alarm_id": alarm_id,
                    "name": alarm_name,
                    "time": alarm.get("time"),
                    "media_player": effective_media_player,
                    "snoozed": snoozed,
                },
            )

            # Play alarm sound
            await self._play_alarm_sound(alarm_sound, media_player_override=alarm_media_player)

            # Activate LED ring. Done after the sound is started because some
            # voice satellites repaint their LED ring on volume/playback changes
            await self.led.acquire(
                f"alarm_{alarm_id}", KIND_ALARM, effective_media_player
            )

            # Keep the sound ringing until the alarm is stopped, snoozed
            # or auto-dismissed (saying the wake word interrupts playback)
            if effective_media_player:
                self._start_ringing_watchdog(
                    alarm_id, alarm_sound, effective_media_player
                )

            # Send notification (optional)
            await self._send_notification(alarm_name, alarm_id)

            # Schedule auto-dismiss after configured duration
            await self._schedule_auto_dismiss(alarm_id)

            # A snooze is a repeat of a ring that was already handled below
            if not snoozed:
                if not alarm.get("repeat_days"):
                    # One-time alarm, disable it
                    self.storage.toggle_alarm(alarm_id, False)
                    _LOGGER.info("Disabled one-time alarm %d", alarm_id)
                else:
                    # Reschedule repeating alarm for next occurrence
                    await self._schedule_alarm(alarm)

        except Exception as e:
            _LOGGER.error("Error triggering alarm %d: %s", alarm_id, e)
        self._notify()

    async def async_stop_ringing(self, alarm_id: int, reason: str) -> dict | None:
        """Stop one ringing alarm. Returns its ringing info, or None."""
        self.cancel_ringing_watchdog(alarm_id)
        if cancel := self._auto_dismiss_timers.pop(alarm_id, None):
            cancel()

        info = self._ringing().pop(alarm_id, None)
        if info is None:
            return None

        _LOGGER.info("Alarm %d stopped (%s)", alarm_id, reason)
        self.hass.bus.async_fire(
            EVENT_ALARM_STOPPED,
            {"alarm_id": alarm_id, "name": info.get("name"), "reason": reason},
        )
        config_data = self.hass.data.get(DOMAIN, {}).get("config", {})
        media_player = info.get("media_player") or config_data.get(CONF_MEDIA_PLAYER)
        if media_player:
            try:
                await self.hass.services.async_call(
                    "media_player",
                    "media_stop",
                    {"entity_id": media_player},
                    blocking=False,
                )
            except Exception as e:
                _LOGGER.warning("Could not stop media player %s: %s", media_player, e)

        try:
            await self.hass.services.async_call(
                "persistent_notification",
                "dismiss",
                {"notification_id": f"alarm_{alarm_id}"},
                blocking=False,
            )
        except Exception as e:
            _LOGGER.warning("Could not dismiss notification: %s", e)

        await self.led.release(f"alarm_{alarm_id}")
        self._notify()
        return info

    async def async_stop_all_ringing(self, reason: str) -> list[int]:
        """Stop every ringing alarm. Returns the stopped alarm IDs."""
        stopped = []
        for alarm_id in list(self._ringing()):
            if await self.async_stop_ringing(alarm_id, reason) is not None:
                stopped.append(alarm_id)
        return stopped

    async def async_snooze_ringing(self, minutes: int) -> list[int]:
        """Silence the ringing alarms and ring them again after a while."""
        snoozed = []
        for alarm_id in list(self._ringing()):
            info = await self.async_stop_ringing(alarm_id, "snoozed")
            alarm = self.storage.get_alarm(alarm_id)
            if info is None or alarm is None:
                continue
            alarm = {
                **alarm,
                "name": info.get("name") or alarm["name"],
                "media_player": alarm.get("media_player") or info.get("media_player"),
            }

            async def _ring_again(now, alarm=alarm):
                await self._trigger_alarm(alarm, snoozed=True)

            if old_cancel := self._snooze_timers.pop(alarm_id, None):
                old_cancel()
            self._snooze_timers[alarm_id] = async_call_later(
                self.hass, minutes * 60, _ring_again
            )
            self._snoozed_until[alarm_id] = dt_util.now() + timedelta(minutes=minutes)
            snoozed.append(alarm_id)
        if snoozed:
            self._notify()
        return snoozed

    async def async_delete_alarms(self, alarm_ids: list[int]) -> int:
        """Delete alarms and make sure none of them rings again."""
        deleted = 0
        for alarm_id in alarm_ids:
            if self.storage.delete_alarm(alarm_id):
                deleted += 1
            if cancel := self._scheduled_timers.pop(alarm_id, None):
                cancel()
            if cancel := self._snooze_timers.pop(alarm_id, None):
                cancel()
            self._snoozed_until.pop(alarm_id, None)
            await self.async_stop_ringing(alarm_id, "deleted")
        self._notify()
        return deleted

    async def _play_alarm_sound(self, sound: str | None, media_player_override: str | None = None):
        """Play the alarm sound using a media player."""
        config_data = self.hass.data.get(DOMAIN, {}).get("config", {})
        media_player = media_player_override or config_data.get(CONF_MEDIA_PLAYER)
        try:
            await async_play_sound(self.hass, sound, media_player)
        except Exception as e:
            _LOGGER.error("Error playing alarm sound: %s", e)

    def _is_ringing(self, alarm_id: int) -> bool:
        """Return True if the alarm is still in the ringing state."""
        return alarm_id in self.hass.data.get(DOMAIN, {}).get("ringing_alarms", {})

    def _satellite_busy(self, media_player: str) -> bool:
        """Return True if a voice satellite on the same device is mid-interaction."""
        ent_reg = er.async_get(self.hass)
        mp_entry = ent_reg.async_get(media_player)
        if not mp_entry or not mp_entry.device_id:
            return False
        for entry in er.async_entries_for_device(ent_reg, mp_entry.device_id):
            if entry.domain != "assist_satellite":
                continue
            state = self.hass.states.get(entry.entity_id)
            if state and state.state in ("listening", "processing", "responding"):
                return True
        return False

    def _start_ringing_watchdog(self, alarm_id: int, sound: str, media_player: str):
        """Start a watchdog that keeps the alarm sound playing while ringing."""
        self.cancel_ringing_watchdog(alarm_id)
        self._ringing_watchdogs[alarm_id] = self.hass.async_create_background_task(
            self._ringing_watchdog(alarm_id, sound, media_player),
            f"{DOMAIN}_ringing_watchdog_{alarm_id}",
        )

    def cancel_ringing_watchdog(self, alarm_id: int):
        """Cancel the ringing watchdog for an alarm."""
        task = self._ringing_watchdogs.pop(alarm_id, None)
        if task:
            task.cancel()

    async def _ringing_watchdog(self, alarm_id: int, sound: str, media_player: str):
        """Restart alarm playback whenever it stops while the alarm is ringing.

        Saying the wake word makes the voice satellite stop the alarm sound to
        listen, and short sound files simply end. In both cases the alarm is
        still ringing (not stopped or snoozed), so the sound must come back.
        Before restarting, wait for a running voice interaction to finish so
        a "stop alarm" or "snooze" command gets a chance to be handled.

        The LED ring gets the same treatment: the device firmware may repaint
        it when playback starts or after a voice interaction, so the alarm
        color is applied again each time playback is seen running.
        """
        try:
            led_refreshed = False
            while self._is_ringing(alarm_id):
                await asyncio.sleep(RINGING_CHECK_INTERVAL)
                if not self._is_ringing(alarm_id):
                    break

                state = self.hass.states.get(media_player)
                if state and state.state in ("playing", "buffering"):
                    if not led_refreshed:
                        await self.led.refresh(f"alarm_{alarm_id}")
                        led_refreshed = True
                    continue
                led_refreshed = False

                # Playback stopped - give a possible voice interaction time
                # to stop or snooze the alarm before restarting the sound
                await asyncio.sleep(RINGING_RESTART_GRACE)
                while self._is_ringing(alarm_id) and self._satellite_busy(media_player):
                    await asyncio.sleep(RINGING_CHECK_INTERVAL)
                if not self._is_ringing(alarm_id):
                    break

                _LOGGER.debug("Restarting alarm sound for alarm %d", alarm_id)
                await self._play_alarm_sound(sound, media_player_override=media_player)

                if not self._is_ringing(alarm_id):
                    # Alarm was stopped while we were restarting - silence it again
                    await self.hass.services.async_call(
                        "media_player",
                        "media_stop",
                        {"entity_id": media_player},
                        blocking=False,
                    )
                    break
        finally:
            if self._ringing_watchdogs.get(alarm_id) is asyncio.current_task():
                self._ringing_watchdogs.pop(alarm_id, None)

    async def _send_notification(self, alarm_name: str, alarm_id: int):
        """Send a notification for the alarm."""
        try:
            await self.hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "title": "Alarm",
                    "message": f"Alarm '{alarm_name}' is ringing!",
                    "notification_id": f"alarm_{alarm_id}",
                },
                blocking=False,
            )
        except Exception as e:
            _LOGGER.error("Error sending alarm notification: %s", e)

    async def _schedule_auto_dismiss(self, alarm_id: int):
        """Schedule automatic dismissal of a ringing alarm."""
        # Get auto-dismiss duration from config or use default
        config_data = self.hass.data.get(DOMAIN, {}).get("config", {})
        auto_dismiss_minutes = config_data.get(
            CONF_AUTO_DISMISS_DURATION, DEFAULT_AUTO_DISMISS_DURATION
        )

        async def auto_dismiss_callback(now):
            """Callback to automatically dismiss the alarm."""
            _LOGGER.info("Auto-dismissing alarm %d after %d minutes", alarm_id, auto_dismiss_minutes)
            self._auto_dismiss_timers.pop(alarm_id, None)
            await self.async_stop_ringing(alarm_id, "auto_dismissed")

        # Schedule the auto-dismiss
        cancel_timer = async_call_later(
            self.hass, auto_dismiss_minutes * 60, auto_dismiss_callback
        )
        self._auto_dismiss_timers[alarm_id] = cancel_timer
        _LOGGER.info("Scheduled auto-dismiss for alarm %d in %d minutes", alarm_id, auto_dismiss_minutes)

    async def reschedule_all(self):
        """Reschedule all alarms (useful after configuration changes)."""
        _LOGGER.info("Rescheduling all alarms")

        # Cancel existing timers
        for timer_cancel in self._scheduled_timers.values():
            timer_cancel()
        self._scheduled_timers.clear()

        # Reload and reschedule
        alarms = self.storage.get_enabled_alarms()
        for alarm in alarms:
            await self._schedule_alarm(alarm)
        self._notify()
