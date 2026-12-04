"""Drive the LED ring while an alarm rings or after a timer has finished."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
from typing import Any

from homeassistant.core import HomeAssistant

from .const import (
    CONF_ALARM_LED,
    CONF_ALARM_LED_MODE,
    CONF_LED_BRIGHTNESS,
    CONF_LED_COLOR,
    CONF_LED_ENTITY,
    CONF_TIMER_LED,
    CONF_TIMER_LED_COLOR,
    CONF_TIMER_LED_MODE,
    DEFAULT_LED_BRIGHTNESS,
    DEFAULT_LED_COLOR,
    DEFAULT_LED_MODE,
    DEFAULT_TIMER_LED_COLOR,
    DOMAIN,
    LED_BLINK_INTERVAL,
    LED_PULSE_INTERVAL,
    LED_PULSE_LOW,
)
from .devices import satellite_light

_LOGGER = logging.getLogger(__name__)

KIND_ALARM = "alarm"
KIND_TIMER = "timer"


@dataclass
class _Request:
    kind: str
    light: str


@dataclass
class _Style:
    color: list[int]
    mode: str
    brightness: int  # percent


class LedController:
    """Show alarms and timers on LED rings and put the rings back afterwards.

    Every ringing alarm and finished timer "holds" a light. The state of a
    light is saved when the first holder takes it and restored when the last
    one lets go. Alarms win over timers when both use the same light.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the controller."""
        self.hass = hass
        self._requests: dict[str, _Request] = {}
        self._saved: dict[str, dict[str, Any]] = {}
        self._effects: dict[str, asyncio.Task] = {}
        self._warned: set[str] = set()

    def _config(self) -> dict[str, Any]:
        return self.hass.data.get(DOMAIN, {}).get("config", {})

    def light_for(self, kind: str, media_player: str | None = None) -> str | None:
        """Return the light to use for an alarm or timer, or None."""
        config = self._config()
        if not config.get(CONF_ALARM_LED if kind == KIND_ALARM else CONF_TIMER_LED, True):
            return None
        # A voice satellite lights its own ring when it plays the sound
        if light := satellite_light(self.hass, media_player):
            return light
        return config.get(CONF_LED_ENTITY) or None

    def _style(self, kind: str) -> _Style:
        config = self._config()
        if kind == KIND_ALARM:
            color = config.get(CONF_LED_COLOR) or DEFAULT_LED_COLOR
            mode = config.get(CONF_ALARM_LED_MODE) or DEFAULT_LED_MODE
        else:
            color = config.get(CONF_TIMER_LED_COLOR) or DEFAULT_TIMER_LED_COLOR
            mode = config.get(CONF_TIMER_LED_MODE) or DEFAULT_LED_MODE
        brightness = config.get(CONF_LED_BRIGHTNESS) or DEFAULT_LED_BRIGHTNESS
        return _Style([int(c) for c in color], mode, int(brightness))

    def _active_kind(self, light: str) -> str | None:
        kinds = {r.kind for r in self._requests.values() if r.light == light}
        if KIND_ALARM in kinds:
            return KIND_ALARM
        return KIND_TIMER if kinds else None

    async def acquire(
        self, holder: str, kind: str, media_player: str | None = None
    ) -> None:
        """Show the alarm or timer on its light."""
        if holder in self._requests:
            await self._apply(self._requests[holder].light)
            return
        light = self.light_for(kind, media_player)
        if light is None:
            return
        if self._active_kind(light) is None:
            self._save(light)
        self._requests[holder] = _Request(kind, light)
        await self._apply(light)

    async def release(self, holder: str) -> None:
        """Stop showing an alarm or timer. Restores the light when it was the last."""
        request = self._requests.pop(holder, None)
        if request is None:
            return
        if self._active_kind(request.light) is not None:
            # Something else still uses this light, show that instead
            await self._apply(request.light)
            return
        self._cancel_effect(request.light)
        await self._restore(request.light)

    async def refresh(self, holder: str) -> None:
        """Paint the color again. Some satellites repaint the ring on playback."""
        request = self._requests.get(holder)
        if request is None or request.light in self._effects:
            return
        kind = self._active_kind(request.light)
        if kind is not None:
            style = self._style(kind)
            await self._turn_on(request.light, style.color, style.brightness)

    async def async_release_all(self) -> None:
        """Give every light back, used when the integration unloads."""
        for holder in list(self._requests):
            await self.release(holder)

    def _save(self, light: str) -> None:
        state = self.hass.states.get(light)
        if state is None or state.state == "unavailable":
            self._saved.pop(light, None)
            return
        rgb = state.attributes.get("rgb_color")
        alarm_color = [int(c) for c in self._config().get(CONF_LED_COLOR) or DEFAULT_LED_COLOR]
        if (
            state.state == "on"
            and rgb is not None
            and list(rgb) == alarm_color
            and state.attributes.get("brightness") == 255
        ):
            # Still showing the alarm color from a ring that an older version
            # did not clean up. Saving that would keep the ring red forever.
            self._saved[light] = {"state": "off"}
        else:
            self._saved[light] = {
                "state": state.state,
                "brightness": state.attributes.get("brightness"),
                "rgb_color": rgb,
            }
        _LOGGER.debug("Saved state of %s: %s", light, self._saved[light])

    async def _restore(self, light: str) -> None:
        # Without a saved state (the light was unavailable when the alarm
        # started) switch it off rather than leaving the alarm color on.
        saved = self._saved.pop(light, None) or {"state": "off"}
        if saved["state"] != "on":
            await self._call("turn_off", {"entity_id": light})
            return
        data: dict[str, Any] = {"entity_id": light}
        if saved.get("brightness") is not None:
            data["brightness"] = saved["brightness"]
        if saved.get("rgb_color") is not None:
            data["rgb_color"] = list(saved["rgb_color"])
        await self._call("turn_on", data)

    async def _apply(self, light: str) -> None:
        kind = self._active_kind(light)
        if kind is None:
            return
        style = self._style(kind)
        self._cancel_effect(light)
        if style.mode == "solid":
            await self._turn_on(light, style.color, style.brightness)
            return
        self._effects[light] = self.hass.async_create_background_task(
            self._run_effect(light, style), f"{DOMAIN}_led_{light}"
        )

    async def _run_effect(self, light: str, style: _Style) -> None:
        try:
            if style.mode == "blink":
                while True:
                    await self._turn_on(light, style.color, style.brightness, 0)
                    await asyncio.sleep(LED_BLINK_INTERVAL)
                    await self._call("turn_off", {"entity_id": light, "transition": 0})
                    await asyncio.sleep(LED_BLINK_INTERVAL)
            else:  # pulse
                low = max(1, round(style.brightness * LED_PULSE_LOW))
                while True:
                    await self._turn_on(
                        light, style.color, style.brightness, LED_PULSE_INTERVAL
                    )
                    await asyncio.sleep(LED_PULSE_INTERVAL)
                    await self._turn_on(light, style.color, low, LED_PULSE_INTERVAL)
                    await asyncio.sleep(LED_PULSE_INTERVAL)
        finally:
            if self._effects.get(light) is asyncio.current_task():
                self._effects.pop(light, None)

    def _cancel_effect(self, light: str) -> None:
        if task := self._effects.pop(light, None):
            task.cancel()

    async def _turn_on(
        self,
        light: str,
        color: list[int],
        brightness: int,
        transition: float | None = None,
    ) -> None:
        data: dict[str, Any] = {
            "entity_id": light,
            "rgb_color": color,
            "brightness_pct": brightness,
        }
        if transition is not None:
            data["transition"] = transition
        await self._call("turn_on", data)

    async def _call(self, service: str, data: dict[str, Any]) -> None:
        light = data["entity_id"]
        state = self.hass.states.get(light)
        if state is None or state.state == "unavailable":
            # Warn only once, this runs over and over while an alarm rings
            if light not in self._warned:
                _LOGGER.warning("LED %s is not available", light)
                self._warned.add(light)
            return
        self._warned.discard(light)
        try:
            await self.hass.services.async_call("light", service, data, blocking=False)
        except Exception as err:  # noqa: BLE001 - never let the LED break an alarm
            _LOGGER.warning("Could not change LED %s: %s", light, err)
