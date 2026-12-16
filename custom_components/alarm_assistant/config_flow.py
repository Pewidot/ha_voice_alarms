"""Config flow for the Voice Alarm Assistant integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector

from .const import (
    ADDON_NAME,
    ALARM_SOUNDS,
    CONF_ALARM_ENABLED,
    CONF_ALARM_LED,
    CONF_ALARM_LED_MODE,
    CONF_ALARM_SOUND,
    CONF_ALARM_VOLUME,
    CONF_AUTO_DISMISS_DURATION,
    CONF_CUSTOM_SOUND_PATH,
    CONF_LED_BRIGHTNESS,
    CONF_LED_COLOR,
    CONF_LED_ENTITY,
    CONF_MEDIA_PLAYER,
    CONF_SNOOZE_DURATION,
    CONF_TIMER_ENABLED,
    CONF_TIMER_LED,
    CONF_TIMER_LED_COLOR,
    CONF_TIMER_LED_DURATION,
    CONF_TIMER_LED_MODE,
    CONF_TIMER_SOUND,
    CONF_VOICE_COMMANDS,
    CONF_VOLUME_MODE,
    DEFAULT_AUTO_DISMISS_DURATION,
    DEFAULT_LED_BRIGHTNESS,
    DEFAULT_LED_COLOR,
    DEFAULT_LED_MODE,
    DEFAULT_SNOOZE_DURATION,
    DEFAULT_TIMER_LED_COLOR,
    DEFAULT_TIMER_LED_DURATION,
    DEFAULT_VOLUME_MODE,
    DOMAIN,
    LED_MODES,
    SERVICE_DEFAULTS,
    VOLUME_MODES,
)

SECTION_ALARMS = "alarms"
SECTION_TIMERS = "timers"
SECTION_SOUND = "sound"
SECTION_LED = "led"
SECTIONS = (SECTION_ALARMS, SECTION_TIMERS, SECTION_SOUND, SECTION_LED)

# Fields that may be left empty. A cleared field is missing from the form
# result, so it is stored as None to override an older value.
CLEARABLE = (CONF_MEDIA_PLAYER, CONF_LED_ENTITY, CONF_CUSTOM_SOUND_PATH)


def _sound_selector() -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=ALARM_SOUNDS,
            translation_key="sound",
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _volume_mode_selector() -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=VOLUME_MODES,
            translation_key="volume_mode",
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _led_mode_selector() -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=LED_MODES,
            translation_key="led_mode",
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _number(
    minimum: float, maximum: float, step: float, unit: str | None, slider: bool = False
) -> selector.NumberSelector:
    config = selector.NumberSelectorConfig(
        min=minimum,
        max=maximum,
        step=step,
        mode=(
            selector.NumberSelectorMode.SLIDER
            if slider
            else selector.NumberSelectorMode.BOX
        ),
    )
    if unit:
        config["unit_of_measurement"] = unit
    return selector.NumberSelector(config)


def _color(value: Any, fallback: list[int]) -> list[int]:
    """Return a valid RGB list for the color picker."""
    if isinstance(value, (list, tuple)) and len(value) == 3:
        return [int(c) for c in value]
    return list(fallback)


def build_schema(values: dict[str, Any], new_entry: bool = False) -> vol.Schema:
    """Build the settings form, filled with the current values."""

    def get(key: str, default: Any) -> Any:
        value = values.get(key)
        return default if value is None else value

    def suggested(key: str) -> dict[str, Any]:
        return {"suggested_value": values.get(key)}

    alarm_sound = get(CONF_ALARM_SOUND, SERVICE_DEFAULTS[CONF_ALARM_SOUND])
    # Existing setups keep timers on. New setups start with them off, since
    # Home Assistant has its own voice timers.
    timers_default = not new_entry

    alarms = vol.Schema(
        {
            vol.Required(CONF_ALARM_SOUND, default=alarm_sound): _sound_selector(),
            vol.Required(
                CONF_SNOOZE_DURATION,
                default=int(get(CONF_SNOOZE_DURATION, DEFAULT_SNOOZE_DURATION)),
            ): _number(1, 60, 1, "min"),
            vol.Required(
                CONF_AUTO_DISMISS_DURATION,
                default=int(
                    get(CONF_AUTO_DISMISS_DURATION, DEFAULT_AUTO_DISMISS_DURATION)
                ),
            ): _number(1, 120, 1, "min"),
        }
    )

    timers = vol.Schema(
        {
            vol.Required(
                CONF_TIMER_SOUND, default=get(CONF_TIMER_SOUND, alarm_sound)
            ): _sound_selector(),
            # How long a finished timer rings (sound and LED)
            vol.Required(
                CONF_TIMER_LED_DURATION,
                default=int(get(CONF_TIMER_LED_DURATION, DEFAULT_TIMER_LED_DURATION)),
            ): _number(5, 600, 5, "s"),
        }
    )

    sound = vol.Schema(
        {
            vol.Required(
                CONF_VOLUME_MODE, default=get(CONF_VOLUME_MODE, DEFAULT_VOLUME_MODE)
            ): _volume_mode_selector(),
            vol.Required(
                CONF_ALARM_VOLUME,
                default=float(
                    get(CONF_ALARM_VOLUME, SERVICE_DEFAULTS[CONF_ALARM_VOLUME])
                ),
            ): _number(0, 1, 0.05, None, slider=True),
            vol.Optional(
                CONF_CUSTOM_SOUND_PATH, description=suggested(CONF_CUSTOM_SOUND_PATH)
            ): selector.TextSelector(),
        }
    )

    led = vol.Schema(
        {
            vol.Optional(
                CONF_LED_ENTITY, description=suggested(CONF_LED_ENTITY)
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="light")),
            vol.Required(
                CONF_LED_BRIGHTNESS,
                default=int(get(CONF_LED_BRIGHTNESS, DEFAULT_LED_BRIGHTNESS)),
            ): _number(1, 100, 1, "%", slider=True),
            vol.Required(
                CONF_ALARM_LED, default=bool(get(CONF_ALARM_LED, True))
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_ALARM_LED_MODE, default=get(CONF_ALARM_LED_MODE, DEFAULT_LED_MODE)
            ): _led_mode_selector(),
            vol.Required(
                CONF_LED_COLOR,
                default=_color(values.get(CONF_LED_COLOR), DEFAULT_LED_COLOR),
            ): selector.ColorRGBSelector(),
            vol.Required(
                CONF_TIMER_LED, default=bool(get(CONF_TIMER_LED, True))
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_TIMER_LED_MODE, default=get(CONF_TIMER_LED_MODE, DEFAULT_LED_MODE)
            ): _led_mode_selector(),
            vol.Required(
                CONF_TIMER_LED_COLOR,
                default=_color(
                    values.get(CONF_TIMER_LED_COLOR), DEFAULT_TIMER_LED_COLOR
                ),
            ): selector.ColorRGBSelector(),
        }
    )

    return vol.Schema(
        {
            vol.Required(
                CONF_ALARM_ENABLED, default=bool(get(CONF_ALARM_ENABLED, True))
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_TIMER_ENABLED,
                default=bool(get(CONF_TIMER_ENABLED, timers_default)),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_VOICE_COMMANDS, default=bool(get(CONF_VOICE_COMMANDS, True))
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_MEDIA_PLAYER, description=suggested(CONF_MEDIA_PLAYER)
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="media_player")
            ),
            vol.Required(SECTION_ALARMS): section(alarms, {"collapsed": False}),
            vol.Required(SECTION_TIMERS): section(timers, {"collapsed": True}),
            vol.Required(SECTION_SOUND): section(sound, {"collapsed": True}),
            vol.Required(SECTION_LED): section(led, {"collapsed": True}),
        }
    )


def flatten(user_input: dict[str, Any]) -> dict[str, Any]:
    """Turn the form result into the flat settings the integration uses."""
    data: dict[str, Any] = {}
    for key, value in user_input.items():
        if key in SECTIONS:
            data.update(value or {})
        else:
            data[key] = value
    for key in CLEARABLE:
        if not data.get(key):
            data[key] = None
    for key in (
        CONF_SNOOZE_DURATION,
        CONF_AUTO_DISMISS_DURATION,
        CONF_LED_BRIGHTNESS,
        CONF_TIMER_LED_DURATION,
    ):
        if key in data:
            data[key] = int(data[key])
    for key in (CONF_LED_COLOR, CONF_TIMER_LED_COLOR):
        if key in data:
            data[key] = [int(c) for c in data[key]]
    return data


class AlarmAssistantConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for the Voice Alarm Assistant integration."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial configuration step."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=ADDON_NAME, data=flatten(user_input), options={}
            )

        return self.async_show_form(
            step_id="user", data_schema=build_schema({}, new_entry=True)
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Provide an options flow for existing entries."""
        return AlarmAssistantOptionsFlow()


class AlarmAssistantOptionsFlow(config_entries.OptionsFlow):
    """Change the settings of an existing Voice Alarm Assistant entry."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Show and save the settings."""
        if user_input is not None:
            return self.async_create_entry(data=flatten(user_input))

        current = {**self.config_entry.data, **(self.config_entry.options or {})}
        return self.async_show_form(step_id="init", data_schema=build_schema(current))
