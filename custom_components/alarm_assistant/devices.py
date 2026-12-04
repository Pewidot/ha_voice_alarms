"""Find the speaker and LED ring that belong to a voice satellite."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er


def _device_entities(hass: HomeAssistant, device_id: str) -> list[er.RegistryEntry]:
    ent_reg = er.async_get(hass)
    return [
        entry
        for entry in er.async_entries_for_device(ent_reg, device_id)
        if entry.disabled_by is None
    ]


def media_player_for_device(hass: HomeAssistant, device_id: str | None) -> str | None:
    """Return the media player on the device the user talked to, if it has one."""
    if not device_id:
        return None
    players = sorted(
        entry.entity_id
        for entry in _device_entities(hass, device_id)
        if entry.domain == "media_player"
    )
    return players[0] if players else None


def device_for_satellite(hass: HomeAssistant, satellite_id: str | None) -> str | None:
    """Return the device of an assist_satellite entity."""
    if not satellite_id:
        return None
    entry = er.async_get(hass).async_get(satellite_id)
    return entry.device_id if entry else None


def satellite_light(hass: HomeAssistant, media_player: str | None) -> str | None:
    """Return the LED ring of the voice satellite that owns this media player.

    Only devices with an assist_satellite entity count, so a TV with an
    ambient light next to its media player is left alone.
    """
    if not media_player:
        return None
    entry = er.async_get(hass).async_get(media_player)
    if entry is None or entry.device_id is None:
        return None
    entries = _device_entities(hass, entry.device_id)
    if not any(e.domain == "assist_satellite" for e in entries):
        return None
    lights = sorted(e.entity_id for e in entries if e.domain == "light")
    for light in lights:
        if "led" in light or "ring" in light:
            return light
    return lights[0] if lights else None


def find_media_player(hass: HomeAssistant, requested: str) -> str | None:
    """Find a media player by entity ID or by its name."""
    requested = requested.strip()
    if requested.startswith("media_player.") and hass.states.get(requested):
        return requested
    wanted = requested.lower().removeprefix("media_player.").replace("_", " ")
    players = hass.states.async_all("media_player")
    exact = [s.entity_id for s in players if s.name.lower() == wanted]
    if len(exact) == 1:
        return exact[0]
    partial = [
        s.entity_id
        for s in players
        if wanted in s.name.lower() or wanted in s.entity_id.replace("_", " ")
    ]
    return partial[0] if len(partial) == 1 else None


def resolve_target(
    hass: HomeAssistant, requested: str | None, device_id: str | None
) -> tuple[str | None, str | None]:
    """Pick the media player for a new alarm or timer.

    Order: the speaker the user asked for, then the media player of the
    device the user talked to. None means the default speaker from the
    settings is used when it rings. Returns (media_player, error).
    """
    if requested:
        if found := find_media_player(hass, requested):
            return found, None
        available = sorted(s.entity_id for s in hass.states.async_all("media_player"))
        return None, (
            f"There is no media player called '{requested}'. "
            f"Available media players: {', '.join(available) or 'none'}"
        )
    return media_player_for_device(hass, device_id), None
