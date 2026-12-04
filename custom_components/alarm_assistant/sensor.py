"""Sensors for the next alarm and the next timer."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import AlarmAssistantEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the sensors."""
    async_add_entities([NextAlarmSensor(entry), NextTimerSensor(entry)])


class NextAlarmSensor(AlarmAssistantEntity, SensorEntity):
    """When the next alarm rings, with all alarms as attributes."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _unrecorded_attributes = frozenset({"alarms"})

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize the sensor."""
        super().__init__(entry, "next_alarm")

    @property
    def native_value(self) -> datetime | None:
        """Return when the next alarm rings."""
        manager = self._data.get("alarm_manager")
        if manager is None or not (upcoming := manager.upcoming()):
            return None
        return upcoming[0][0]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the next alarm and the list of all alarms."""
        manager = self._data.get("alarm_manager")
        if manager is None:
            return {}
        alarms = []
        for alarm in manager.alarms():
            when = manager.next_ring(alarm)
            alarms.append(
                {
                    "id": alarm["id"],
                    "name": alarm["name"],
                    "time": alarm["time"],
                    "enabled": alarm["enabled"],
                    "repeat_days": alarm.get("repeat_days") or [],
                    "media_player": alarm.get("media_player"),
                    "next_ring": when.isoformat() if when else None,
                }
            )
        attrs: dict[str, Any] = {"alarms": alarms}
        if upcoming := manager.upcoming():
            attrs["alarm_id"] = upcoming[0][1]["id"]
            attrs["alarm_name"] = upcoming[0][1]["name"]
        return attrs


class NextTimerSensor(AlarmAssistantEntity, SensorEntity):
    """When the next timer ends, with all running timers as attributes."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _unrecorded_attributes = frozenset({"timers"})

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize the sensor."""
        super().__init__(entry, "next_timer")

    def _timers(self) -> list[dict]:
        manager = self._data.get("timer_manager")
        return manager.timers() if manager else []

    @property
    def native_value(self) -> datetime | None:
        """Return when the next timer ends."""
        timers = self._timers()
        return timers[0]["end_time"] if timers else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the running timers."""
        timers = self._timers()
        attrs: dict[str, Any] = {
            "timers": [
                {
                    "id": t["id"],
                    "name": t["name"],
                    "ends": t["end_time"].isoformat(),
                    "duration_seconds": t["duration_seconds"],
                    "media_player": t.get("media_player"),
                }
                for t in timers
            ]
        }
        if timers:
            attrs["timer_id"] = timers[0]["id"]
            attrs["timer_name"] = timers[0]["name"]
        return attrs
