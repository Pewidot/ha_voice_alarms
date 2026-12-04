"""LLM Tools for controlling ringing alarms (stop, snooze)."""
import logging
from datetime import timedelta

import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.helpers import llm
from homeassistant.util import dt as dt_util
from homeassistant.util.json import JsonObjectType

from .const import CONF_SNOOZE_DURATION, DEFAULT_SNOOZE_DURATION, DOMAIN
from .tool_base import AlarmAssistantTool

_LOGGER = logging.getLogger(__name__)


class StopAlarmTool(AlarmAssistantTool):
    """Tool for stopping a ringing alarm."""

    name = "stop_alarm"
    description = "Stop or dismiss a currently ringing alarm. Use this when the user wants to turn off an alarm that is currently sounding. This stops the alarm sound immediately."
    response_instruction = """
    Confirm to the user that the alarm has been stopped.
    Keep your response concise and friendly, in plain text without formatting.
    """

    parameters = vol.Schema({})

    def wrap_response(self, response: dict) -> dict:
        response["instruction"] = self.response_instruction
        return response

    async def _async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> JsonObjectType:
        """Call the tool to stop ringing alarm."""
        _LOGGER.info("Stopping ringing alarm")

        try:
            alarm_manager = hass.data.get(DOMAIN, {}).get("alarm_manager")
            stopped = (
                await alarm_manager.async_stop_all_ringing("stopped")
                if alarm_manager
                else []
            )
            if not stopped:
                # A ringing timer is stopped the same way
                timer_manager = hass.data.get(DOMAIN, {}).get("timer_manager")
                if timer_manager and await timer_manager.async_stop_ringing():
                    return self.wrap_response(
                        {"success": True, "count": 0, "message": "Stopped the ringing timer"}
                    )
                return {"error": "No alarm is currently ringing"}

            count = len(stopped)
            return self.wrap_response(
                {
                    "success": True,
                    "count": count,
                    "message": f"Stopped {count} ringing alarm{'s' if count != 1 else ''}",
                }
            )

        except Exception as e:
            _LOGGER.error("Error stopping alarm: %s", e)
            return {"error": f"Failed to stop alarm: {e!s}"}


class SnoozeAlarmTool(AlarmAssistantTool):
    """Tool for snoozing a ringing alarm."""

    name = "snooze_alarm"
    description = "Snooze a currently ringing alarm. The alarm will stop now and ring again after the snooze duration (default 9 minutes). Use this when the user wants to sleep a bit longer."
    response_instruction = """
    Confirm to the user that the alarm has been snoozed and when it will ring again.
    Keep your response concise and friendly, in plain text without formatting.
    """

    parameters = vol.Schema(
        {
            vol.Optional(
                "duration_minutes",
                description="How many minutes to snooze for. Default is 9 minutes if not specified.",
            ): int,
        }
    )

    def wrap_response(self, response: dict) -> dict:
        response["instruction"] = self.response_instruction
        return response

    async def _async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> JsonObjectType:
        """Call the tool to snooze ringing alarm."""
        duration_minutes = tool_input.tool_args.get("duration_minutes")

        # Get snooze duration from config or use default
        if duration_minutes is None:
            config_data = hass.data.get(DOMAIN, {}).get("config", {})
            duration_minutes = config_data.get(
                CONF_SNOOZE_DURATION, DEFAULT_SNOOZE_DURATION
            )

        _LOGGER.info("Snoozing alarm for %d minutes", duration_minutes)

        try:
            alarm_manager = hass.data.get(DOMAIN, {}).get("alarm_manager")
            snoozed = (
                await alarm_manager.async_snooze_ringing(duration_minutes)
                if alarm_manager
                else []
            )
            if not snoozed:
                return {"error": "No alarm is currently ringing"}

            count = len(snoozed)
            snooze_time = dt_util.now() + timedelta(minutes=duration_minutes)
            snooze_time = snooze_time.strftime("%H:%M")

            return self.wrap_response(
                {
                    "success": True,
                    "count": count,
                    "duration_minutes": duration_minutes,
                    "snooze_until": snooze_time,
                    "message": f"Snoozed {count} alarm{'s' if count != 1 else ''} for {duration_minutes} minutes. Will ring again at {snooze_time}",
                }
            )

        except Exception as e:
            _LOGGER.error("Error snoozing alarm: %s", e)
            return {"error": f"Failed to snooze alarm: {e!s}"}
