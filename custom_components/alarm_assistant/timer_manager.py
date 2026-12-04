"""Timer manager for handling timer completion."""
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_call_later

from .const import (
    CONF_MEDIA_PLAYER,
    CONF_TIMER_LED_DURATION,
    DEFAULT_TIMER_LED_DURATION,
    DOMAIN,
)
from .led import KIND_TIMER, LedController
from .sound import async_play_sound
from .timer_storage import TimerStorage

_LOGGER = logging.getLogger(__name__)


class TimerManager:
    """Manages timer completion actions."""

    def __init__(self, hass: HomeAssistant, led: LedController):
        """Initialize the timer manager."""
        self.hass = hass
        self.led = led
        self.storage = TimerStorage()
        self._led_off_timers = {}

    async def stop(self):
        """Cancel pending LED resets and give the LED ring back."""
        for cancel in self._led_off_timers.values():
            cancel()
        self._led_off_timers.clear()
        await self.led.async_release_all()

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

            # Play timer sound
            await self._play_timer_sound(timer_sound, media_player_override=timer_media_player)

            # Show the timer on the LED ring for a while
            holder = f"timer_{timer_id}"
            await self.led.acquire(holder, KIND_TIMER, media_player)

            async def led_off(now, holder=holder):
                self._led_off_timers.pop(holder, None)
                await self.led.release(holder)

            if cancel := self._led_off_timers.pop(holder, None):
                cancel()
            self._led_off_timers[holder] = async_call_later(
                self.hass,
                config_data.get(CONF_TIMER_LED_DURATION, DEFAULT_TIMER_LED_DURATION),
                led_off,
            )

            # Send notification
            await self._send_notification(timer_name)

            # Mark timer as completed
            self.storage.complete_timer(timer_id)

            # Cleanup old timers
            self.storage.cleanup_completed()

        except Exception as e:
            _LOGGER.error("Error triggering timer %d: %s", timer_id, e)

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
