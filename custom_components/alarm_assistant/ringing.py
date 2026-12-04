"""Keep the sound going while an alarm or a timer rings."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import RINGING_CHECK_INTERVAL, RINGING_RESTART_GRACE

_LOGGER = logging.getLogger(__name__)


def satellite_busy(hass: HomeAssistant, media_player: str) -> bool:
    """Return True if a voice satellite on the same device is mid-interaction."""
    ent_reg = er.async_get(hass)
    mp_entry = ent_reg.async_get(media_player)
    if not mp_entry or not mp_entry.device_id:
        return False
    for entry in er.async_entries_for_device(ent_reg, mp_entry.device_id):
        if entry.domain != "assist_satellite":
            continue
        state = hass.states.get(entry.entity_id)
        if state and state.state in ("listening", "processing", "responding"):
            return True
    return False


async def async_keep_ringing(
    hass: HomeAssistant,
    media_player: str,
    is_ringing: Callable[[], bool],
    play: Callable[[], Awaitable],
    on_playing: Callable[[], Awaitable] | None = None,
) -> None:
    """Restart playback whenever it stops while still ringing.

    Saying the wake word makes a voice satellite stop the sound to listen,
    and short sound files simply end. Before restarting, a running voice
    interaction gets time to finish, so "stop" or "snooze" can be handled.

    on_playing runs once each time playback is seen running. The LED ring
    uses it, since some firmware repaints the ring when playback starts.
    """
    refreshed = False
    while is_ringing():
        await asyncio.sleep(RINGING_CHECK_INTERVAL)
        if not is_ringing():
            break

        state = hass.states.get(media_player)
        if state and state.state in ("playing", "buffering"):
            if not refreshed and on_playing is not None:
                await on_playing()
                refreshed = True
            continue
        refreshed = False

        # Playback stopped, give a voice command time to end the ringing
        await asyncio.sleep(RINGING_RESTART_GRACE)
        while is_ringing() and satellite_busy(hass, media_player):
            await asyncio.sleep(RINGING_CHECK_INTERVAL)
        if not is_ringing():
            break

        _LOGGER.debug("Restarting the sound on %s", media_player)
        await play()

        if not is_ringing():
            # Ended while the sound was restarting, silence it again
            await hass.services.async_call(
                "media_player",
                "media_stop",
                {"entity_id": media_player},
                blocking=False,
            )
            break
