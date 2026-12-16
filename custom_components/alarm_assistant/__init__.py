"""The Voice Alarm Assistant integration."""
from .const import DOMAIN

__all__ = ["DOMAIN"]

import logging
from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .alarm_manager import AlarmManager
from .const import (
    ADDON_NAME,
    CONF_ALARM_ENABLED,
    CONF_TIMER_ENABLED,
    CONF_VOICE_COMMANDS,
    SOUNDS_URL_PATH,
)
from .led import LedController
from .llm_functions import cleanup_llm_functions, setup_llm_functions
from .services import async_setup_services
from .timer_manager import TimerManager
from .voice import async_setup_voice
from .volume import async_release_all

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the Voice Alarm Assistant integration."""
    hass.data.setdefault(DOMAIN, {})
    _LOGGER.info(f"Setting up {ADDON_NAME} integration")

    # Serve the bundled sounds. HACS only installs custom_components, so
    # sounds in /config/www would be missing after a HACS install.
    if hass.http is not None:
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    SOUNDS_URL_PATH, str(Path(__file__).parent / "sounds"), True
                )
            ]
        )

    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Voice Alarm Assistant from a config entry."""
    _LOGGER.info(f"Setting up {ADDON_NAME} for entry: %s", entry.entry_id)

    # Initialize the alarm manager and timer manager
    led = LedController(hass)
    alarm_manager = AlarmManager(hass, led)
    timer_manager = TimerManager(hass, led)
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN]["alarm_manager"] = alarm_manager
    hass.data[DOMAIN]["timer_manager"] = timer_manager
    hass.data[DOMAIN]["ringing_alarms"] = {}

    # Set up LLM functions
    config_data = {**entry.data, **entry.options}
    await setup_llm_functions(hass, config_data)

    # Start the alarm manager
    await alarm_manager.start()

    # Sensors for the next alarm and timer, and whether an alarm rings
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    _update_voice(hass, config_data)

    # Register update listener for options changes
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    _LOGGER.info(f"{ADDON_NAME} successfully set up")
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    _LOGGER.info(f"Unloading {ADDON_NAME} for entry: %s", entry.entry_id)

    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False

    # Stop the alarm manager
    alarm_manager = hass.data[DOMAIN].get("alarm_manager")
    if alarm_manager:
        await alarm_manager.stop()
    timer_manager = hass.data[DOMAIN].get("timer_manager")
    if timer_manager:
        await timer_manager.stop()

    # Give every speaker back the volume it had before it rang
    await async_release_all(hass)

    _update_voice(hass, None)

    # Clean up LLM functions
    await cleanup_llm_functions(hass)

    # Clean up alarm manager and timer manager from hass.data
    hass.data[DOMAIN].pop("alarm_manager", None)
    hass.data[DOMAIN].pop("timer_manager", None)

    _LOGGER.info(f"{ADDON_NAME} successfully unloaded")
    return True


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the config entry when options change."""
    _LOGGER.info(f"Reloading {ADDON_NAME} for entry: %s", entry.entry_id)

    # Update config and reschedule alarms
    config_data = {**entry.data, **entry.options}
    await setup_llm_functions(hass, config_data)
    _update_voice(hass, config_data)

    # Reschedule all alarms with new configuration
    alarm_manager = hass.data[DOMAIN].get("alarm_manager")
    if alarm_manager:
        await alarm_manager.reschedule_all()

    _LOGGER.info(f"{ADDON_NAME} successfully reloaded")


def _update_voice(hass: HomeAssistant, config_data: dict | None) -> None:
    """Register the voice commands without AI, or remove them (None)."""
    if remove := hass.data[DOMAIN].pop("remove_voice", None):
        remove()
    if config_data is None:
        return
    if not config_data.get(CONF_VOICE_COMMANDS, True):
        return
    alarms = bool(config_data.get(CONF_ALARM_ENABLED, True))
    timers = bool(config_data.get(CONF_TIMER_ENABLED, True))
    if alarms or timers:
        hass.data[DOMAIN]["remove_voice"] = async_setup_voice(hass, alarms, timers)
