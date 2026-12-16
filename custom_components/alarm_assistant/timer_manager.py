"""Timer manager for handling timer completion."""
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later

from .const import (
    CONF_MEDIA_PLAYER,
    CONF_TIMER_LED_DURATION,
    DEFAULT_TIMER_LED_DURATION,
    DOMAIN,
    EVENT_TIMER_FINISHED,
    SIGNAL_UPDATE,
)
from .led import KIND_TIMER, LedController
from .ringing import async_keep_ringing
from .sound import async_play_sound
from .timer_storage import TimerStorage
from .volume import async_acquire, async_release

_LOGGER = logging.getLogger(__name__)


class TimerManager:
    """Manages timer completion actions."""

    def __init__(self, hass: HomeAssistant, led: LedController):
        """Initialize the timer manager."""
        self.hass = hass
        self.led = led
        self.storage = TimerStorage()
        self._scheduled = {}
        # Finished timers that still ring: id -> name and media player
        self._ringing: dict[int, dict] = {}
        self._ring_end = {}
        self._ring_tasks = {}

    async def stop(self):
        """Cancel running timers and ringing ones, give the LED ring back."""
        for cancel in self._scheduled.values():
            cancel()
        self._scheduled.clear()
        # Timers only live in memory. Without their callbacks they would
        # show as running forever, so end them.
        self.storage.cancel_all_timers()
        for timer_id in list(self._ringing):
            await self._end_ringing(timer_id, stop_sound=False, notify=False)
        await self.led.async_release_all()

    def _notify(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL_UPDATE)

    def timers(self) -> list[dict]:
        """Return the running timers, the one that ends first comes first."""
        return sorted(self.storage.get_all_timers(), key=lambda t: t["end_time"])

    async def async_start_timer(
        self,
        name: str,
        duration_seconds: int,
        sound: str | None = None,
        media_player: str | None = None,
    ) -> dict:
        """Store and start a timer."""
        timer_id, _ = self.storage.add_timer(
            name=name,
            duration_seconds=duration_seconds,
            sound=sound,
            media_player=media_player,
        )

        async def _finished(now, timer_id=timer_id):
            self._scheduled.pop(timer_id, None)
            await self.trigger_timer(timer_id)

        self._scheduled[timer_id] = async_call_later(
            self.hass, duration_seconds, _finished
        )
        self._notify()
        return self.storage.get_timer(timer_id)

    def ringing_timers(self) -> dict[int, dict]:
        """Return the finished timers that still ring."""
        return dict(self._ringing)

    async def async_stop_ringing(self) -> int:
        """Silence every ringing timer. Returns how many rang."""
        ids = list(self._ringing)
        for timer_id in ids:
            await self._end_ringing(timer_id, stop_sound=True, notify=False)
        if ids:
            self._notify()
        return len(ids)

    async def _end_ringing(
        self, timer_id: int, stop_sound: bool, notify: bool = True
    ) -> None:
        info = self._ringing.pop(timer_id, None)
        if cancel := self._ring_end.pop(timer_id, None):
            cancel()
        if task := self._ring_tasks.pop(timer_id, None):
            task.cancel()
        await self.led.release(f"timer_{timer_id}")
        if stop_sound and info and info.get("media_player"):
            await self.hass.services.async_call(
                "media_player",
                "media_stop",
                {"entity_id": info["media_player"]},
                blocking=False,
            )
        # Give the speaker the volume it had before the timer
        if info and info.get("media_player"):
            await async_release(
                self.hass, info["media_player"], f"timer_{timer_id}"
            )
        if notify and info is not None:
            self._notify()

    async def async_cancel_timers(self, timer_ids: list[int]) -> int:
        """Cancel timers. Returns how many were running."""
        count = 0
        for timer_id in timer_ids:
            timer = self.storage.get_timer(timer_id)
            if timer and timer["active"]:
                self.storage.cancel_timer(timer_id)
                count += 1
            if cancel := self._scheduled.pop(timer_id, None):
                cancel()
        self._notify()
        return count

    async def trigger_timer(self, timer_id: int):
        """Trigger a timer (play sound, send notification, etc.)."""
        timer = self.storage.get_timer(timer_id)
        if not timer or not timer["active"]:
            return

        timer_name = timer["name"]
        timer_sound = timer.get("sound")
        timer_media_player = timer.get("media_player")

        _LOGGER.info("Timer completed: %d (%s)", timer_id, timer_name)

        try:
            config_data = self.hass.data.get(DOMAIN, {}).get("config", {})
            media_player = timer_media_player or config_data.get(CONF_MEDIA_PLAYER)

            # Ring (sound and LED) until stopped, at most for the set time
            self._ringing[timer_id] = {"name": timer_name, "media_player": media_player}
            # Raise the volume before the sound starts
            if media_player:
                await async_acquire(self.hass, media_player, f"timer_{timer_id}")
            await self._play_timer_sound(timer_sound, media_player_override=timer_media_player)
            holder = f"timer_{timer_id}"
            await self.led.acquire(holder, KIND_TIMER, media_player)

            async def ring_end(now, timer_id=timer_id):
                self._ring_end.pop(timer_id, None)
                await self._end_ringing(timer_id, stop_sound=True)

            if cancel := self._ring_end.pop(timer_id, None):
                cancel()
            self._ring_end[timer_id] = async_call_later(
                self.hass,
                config_data.get(CONF_TIMER_LED_DURATION, DEFAULT_TIMER_LED_DURATION),
                ring_end,
            )
            if media_player:
                self._ring_tasks[timer_id] = self.hass.async_create_background_task(
                    async_keep_ringing(
                        self.hass,
                        media_player,
                        lambda: timer_id in self._ringing,
                        lambda: self._play_timer_sound(
                            timer_sound, media_player_override=media_player
                        ),
                        lambda: self.led.refresh(holder),
                    ),
                    f"{DOMAIN}_timer_ringing_{timer_id}",
                )

            # Send notification
            await self._send_notification(timer_name)

            # Mark timer as completed
            self.storage.complete_timer(timer_id)

            # Cleanup old timers
            self.storage.cleanup_completed()

            self.hass.bus.async_fire(
                EVENT_TIMER_FINISHED,
                {"timer_id": timer_id, "name": timer_name, "media_player": media_player},
            )

        except Exception as e:
            _LOGGER.error("Error triggering timer %d: %s", timer_id, e)
        self._notify()

    async def _play_timer_sound(self, sound: str | None, media_player_override: str | None = None):
        """Play the timer sound using a media player."""
        config_data = self.hass.data.get(DOMAIN, {}).get("config", {})
        media_player = media_player_override or config_data.get(CONF_MEDIA_PLAYER)
        try:
            await async_play_sound(self.hass, sound, media_player, kind="timer")
        except Exception as e:
            _LOGGER.error("Error playing timer sound: %s", e)

    async def _send_notification(self, timer_name: str):
        """Send a notification for the timer."""
        try:
            await self.hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "title": "Timer Complete",
                    "message": f"Timer '{timer_name}' has finished!",
                    "notification_id": f"timer_{timer_name}",
                },
                blocking=False,
            )
        except Exception as e:
            _LOGGER.error("Error sending timer notification: %s", e)
