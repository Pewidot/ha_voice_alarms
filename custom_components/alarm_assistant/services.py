"""Actions to manage alarms from automations, scripts and dashboards."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import (
    ALARM_SOUNDS,
    CONF_SNOOZE_DURATION,
    DEFAULT_SNOOZE_DURATION,
    DOMAIN,
    WEEKDAYS,
)

SET_ALARM_SCHEMA = vol.Schema(
    {
        vol.Required("time"): cv.time,
        vol.Optional("name"): cv.string,
        vol.Optional("repeat_days"): vol.All(cv.ensure_list, [vol.In(WEEKDAYS)]),
        vol.Optional("sound"): vol.In(ALARM_SOUNDS),
        vol.Optional("media_player"): cv.entity_domain("media_player"),
    }
)
DELETE_ALARM_SCHEMA = vol.Schema(
    {
        vol.Optional("alarm_id"): vol.Coerce(int),
        vol.Optional("name"): cv.string,
        vol.Optional("all", default=False): cv.boolean,
    }
)
SNOOZE_ALARM_SCHEMA = vol.Schema(
    {vol.Optional("minutes"): vol.All(vol.Coerce(int), vol.Range(min=1, max=120))}
)


def _manager(hass: HomeAssistant):
    manager = hass.data.get(DOMAIN, {}).get("alarm_manager")
    if manager is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_loaded"
        )
    return manager


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions."""

    async def set_alarm(call: ServiceCall) -> ServiceResponse:
        manager = _manager(hass)
        when = call.data["time"]
        alarm = await manager.async_add_alarm(
            name=call.data.get("name") or "Alarm",
            time=f"{when.hour:02d}:{when.minute:02d}",
            repeat_days=call.data.get("repeat_days") or None,
            sound=call.data.get("sound"),
            media_player=call.data.get("media_player"),
        )
        next_ring = manager.next_ring(alarm)
        return {
            "alarm_id": alarm["id"],
            "next_ring": next_ring.isoformat() if next_ring else None,
        }

    async def delete_alarm(call: ServiceCall) -> ServiceResponse:
        manager = _manager(hass)
        alarms = manager.alarms()
        if call.data["all"]:
            ids = [a["id"] for a in alarms]
        elif "alarm_id" in call.data:
            ids = [a["id"] for a in alarms if a["id"] == call.data["alarm_id"]]
            query = str(call.data["alarm_id"])
        elif "name" in call.data:
            wanted = call.data["name"].lower()
            ids = [a["id"] for a in alarms if wanted in a["name"].lower()]
            query = call.data["name"]
        else:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="delete_what"
            )
        if not ids and not call.data["all"]:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="alarm_not_found",
                translation_placeholders={"query": query},
            )
        return {"deleted": await manager.async_delete_alarms(ids)}

    async def stop_alarm(call: ServiceCall) -> ServiceResponse:
        stopped = await _manager(hass).async_stop_all_ringing("stopped")
        return {"stopped": len(stopped)}

    async def snooze_alarm(call: ServiceCall) -> ServiceResponse:
        manager = _manager(hass)
        minutes = call.data.get("minutes") or hass.data[DOMAIN].get("config", {}).get(
            CONF_SNOOZE_DURATION, DEFAULT_SNOOZE_DURATION
        )
        snoozed = await manager.async_snooze_ringing(int(minutes))
        return {"snoozed": len(snoozed), "minutes": int(minutes)}

    for name, handler, schema in (
        ("set_alarm", set_alarm, SET_ALARM_SCHEMA),
        ("delete_alarm", delete_alarm, DELETE_ALARM_SCHEMA),
        ("stop_alarm", stop_alarm, vol.Schema({})),
        ("snooze_alarm", snooze_alarm, SNOOZE_ALARM_SCHEMA),
    ):
        hass.services.async_register(
            DOMAIN,
            name,
            handler,
            schema=schema,
            supports_response=SupportsResponse.OPTIONAL,
        )
