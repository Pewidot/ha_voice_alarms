"""Binary sensor that is on while an alarm rings."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import AlarmAssistantEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the binary sensor."""
    async_add_entities([RingingSensor(entry)])


class RingingSensor(AlarmAssistantEntity, BinarySensorEntity):
    """On while at least one alarm rings."""

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize the binary sensor."""
        super().__init__(entry, "ringing")

    def _ringing(self) -> dict:
        manager = self._data.get("alarm_manager")
        return manager.ringing_alarms() if manager else {}

    @property
    def is_on(self) -> bool:
        """Return True while an alarm rings."""
        return bool(self._ringing())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return which alarms ring and where."""
        return {
            "alarms": [
                {
                    "id": alarm_id,
                    "name": info.get("name"),
                    "media_player": info.get("media_player"),
                }
                for alarm_id, info in self._ringing().items()
            ]
        }
