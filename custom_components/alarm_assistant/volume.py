"""Raise the volume of the speaker that rings, then give it back."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import logging

from homeassistant.components.media_player.const import ATTR_MEDIA_VOLUME_LEVEL
from homeassistant.core import HomeAssistant

from .const import (
    CONF_ALARM_VOLUME,
    CONF_VOLUME_MODE,
    DEFAULT_VOLUME_MODE,
    DOMAIN,
    SERVICE_DEFAULTS,
    VOLUME_MODE_PROGRESSIVE,
    VOLUME_RAMP_DURATION,
    VOLUME_RAMP_END,
    VOLUME_RAMP_START,
    VOLUME_RAMP_STEP,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class RingingVolume:
    """The volume a speaker had before it rang, and who makes it ring."""

    saved: float | None
    holders: set[str] = field(default_factory=set)
    ramp: asyncio.Task | None = None


def _config(hass: HomeAssistant) -> dict:
    return hass.data.get(DOMAIN, {}).get("config", {})


def _ringing_volumes(hass: HomeAssistant) -> dict[str, RingingVolume]:
    return hass.data.setdefault(DOMAIN, {}).setdefault("ringing_volumes", {})


def _state_volume(hass: HomeAssistant, media_player: str) -> float | None:
    """Return the volume the media player reports, or None."""
    state = hass.states.get(media_player)
    if state is None:
        return None
    level = state.attributes.get(ATTR_MEDIA_VOLUME_LEVEL)
    if isinstance(level, (int, float)):
        return float(level)
    return None


async def async_set_volume(
    hass: HomeAssistant, media_player: str, level: float
) -> bool:
    """Set the volume. Returns False when the speaker has no volume control."""
    try:
        await hass.services.async_call(
            "media_player",
            "volume_set",
            {"entity_id": media_player, "volume_level": round(level, 3)},
            blocking=True,
        )
        return True
    except Exception as err:  # noqa: BLE001 - some players have no volume control
        _LOGGER.debug("Could not set the volume on %s: %s", media_player, err)
        return False


async def async_acquire(
    hass: HomeAssistant, media_player: str | None, holder: str
) -> None:
    """Raise the volume for a speaker that is about to ring.

    The volume is saved once per speaker, before the first ring, so several
    alarms and timers on the same speaker still give back the volume it had
    when the first of them started. The holder names the ringing alarm or
    timer, and is what async_release uses to know who is done.
    """
    if not media_player:
        return

    volumes = _ringing_volumes(hass)
    entry = volumes.get(media_player)
    if entry is not None:
        entry.holders.add(holder)
        return

    saved = _state_volume(hass, media_player)
    if saved is None:
        _LOGGER.debug(
            "No volume reported by %s, its volume cannot be restored", media_player
        )

    entry = RingingVolume(saved=saved, holders={holder})
    volumes[media_player] = entry

    mode = _config(hass).get(CONF_VOLUME_MODE, DEFAULT_VOLUME_MODE)
    if mode == VOLUME_MODE_PROGRESSIVE:
        await async_set_volume(hass, media_player, VOLUME_RAMP_START)
        entry.ramp = hass.async_create_background_task(
            _async_ramp(hass, media_player, entry), f"{DOMAIN}_volume_ramp"
        )
        return

    fixed = _config(hass).get(CONF_ALARM_VOLUME, SERVICE_DEFAULTS[CONF_ALARM_VOLUME])
    await async_set_volume(hass, media_player, float(fixed))


async def _async_ramp(
    hass: HomeAssistant, media_player: str, entry: RingingVolume
) -> None:
    """Step the volume up from the starting level to the maximum."""
    steps = max(1, round(VOLUME_RAMP_DURATION / VOLUME_RAMP_STEP))
    span = VOLUME_RAMP_END - VOLUME_RAMP_START
    try:
        for step in range(1, steps + 1):
            await asyncio.sleep(VOLUME_RAMP_STEP)
            if not entry.holders:
                return
            level = VOLUME_RAMP_START + span * step / steps
            await async_set_volume(hass, media_player, level)
    finally:
        entry.ramp = None


async def _async_restore(
    hass: HomeAssistant, media_player: str, entry: RingingVolume
) -> None:
    """Stop the ramp and give the speaker the volume it had before."""
    if entry.ramp is not None:
        entry.ramp.cancel()
        try:
            # Wait for the step in flight, so it cannot raise the volume
            # again after the restore below.
            await entry.ramp
        except asyncio.CancelledError:
            pass
        entry.ramp = None
    if entry.saved is not None:
        await async_set_volume(hass, media_player, entry.saved)


async def async_release(
    hass: HomeAssistant, media_player: str | None, holder: str
) -> None:
    """Give the volume back once nobody rings on that speaker any more."""
    if not media_player:
        return

    volumes = _ringing_volumes(hass)
    entry = volumes.get(media_player)
    if entry is None:
        return

    entry.holders.discard(holder)
    if entry.holders:
        return

    del volumes[media_player]
    await _async_restore(hass, media_player, entry)


async def async_release_all(hass: HomeAssistant) -> None:
    """Give every speaker its volume back, whatever still holds it."""
    volumes = _ringing_volumes(hass)
    for media_player, entry in list(volumes.items()):
        volumes.pop(media_player, None)
        await _async_restore(hass, media_player, entry)
