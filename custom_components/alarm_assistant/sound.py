"""Resolve and play alarm and timer sounds."""

from __future__ import annotations

import logging

from homeassistant.components.media_player.browse_media import (
    async_process_play_media_url,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .const import (
    CONF_ALARM_SOUND,
    CONF_ALARM_VOLUME,
    CONF_CUSTOM_SOUND_PATH,
    CONF_TIMER_SOUND,
    DOMAIN,
    LEGACY_CUSTOM_SOUND,
    SERVICE_DEFAULTS,
    SOUND_FILES,
    SOUNDS_URL_PATH,
)

_LOGGER = logging.getLogger(__name__)


def _config(hass: HomeAssistant) -> dict:
    return hass.data.get(DOMAIN, {}).get("config", {})


def resolve_sound_name(
    hass: HomeAssistant, sound: str | None, kind: str = "alarm"
) -> str:
    """Return the sound to play.

    No sound, or "default", means the sound chosen in the integration
    settings. Alarms created before this change stored "default" even when
    the user never picked a sound, so they follow the setting as well.
    Timers use the timer sound and fall back to the alarm sound.
    """
    if sound and sound != "default":
        return sound
    config = _config(hass)
    if kind == "timer" and config.get(CONF_TIMER_SOUND):
        return config[CONF_TIMER_SOUND]
    return config.get(CONF_ALARM_SOUND) or SERVICE_DEFAULTS[CONF_ALARM_SOUND]


def resolve_sound_url(
    hass: HomeAssistant, sound: str | None, kind: str = "alarm"
) -> str:
    """Return a URL the media player can fetch."""
    name = resolve_sound_name(hass, sound, kind)
    # Many media players cannot resolve a path like /alarm_assistant/...
    # on their own, so send a full URL to Home Assistant.
    try:
        if name == "custom":
            path = _config(hass).get(CONF_CUSTOM_SOUND_PATH) or LEGACY_CUSTOM_SOUND
            return async_process_play_media_url(hass, path)
        # The bundled sounds need no login, so the URL is not signed. Some
        # devices cannot handle the long signed URLs.
        path = f"{SOUNDS_URL_PATH}/{SOUND_FILES.get(name, SOUND_FILES['default'])}"
        return f"{get_url(hass)}{path}"
    except (HomeAssistantError, NoURLAvailableError) as err:
        _LOGGER.warning(
            "Could not build a full URL for %s (%s). Set the local network URL "
            "under Settings > System > Network",
            path,
            err,
        )
        return path


async def async_play_sound(
    hass: HomeAssistant,
    sound: str | None,
    media_player: str | None,
    kind: str = "alarm",
) -> str | None:
    """Set the volume and play a sound. Returns the URL that was sent."""
    if not media_player:
        _LOGGER.warning(
            "No media player for the sound. Set one in the integration options"
        )
        return None

    url = resolve_sound_url(hass, sound, kind)
    volume = _config(hass).get(CONF_ALARM_VOLUME, SERVICE_DEFAULTS[CONF_ALARM_VOLUME])

    try:
        await hass.services.async_call(
            "media_player",
            "volume_set",
            {"entity_id": media_player, "volume_level": volume},
            blocking=True,
        )
    except Exception as err:  # noqa: BLE001 - some players have no volume control
        _LOGGER.debug("Could not set volume on %s: %s", media_player, err)

    await hass.services.async_call(
        "media_player",
        "play_media",
        {
            "entity_id": media_player,
            "media_content_id": url,
            "media_content_type": "music",
        },
        blocking=False,
    )
    _LOGGER.info("Playing %s on %s", url, media_player)
    return url
