"""LLM Tools for timer management."""
import logging

import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.helpers import llm
from homeassistant.util.json import JsonObjectType

from .const import DOMAIN
from .devices import resolve_target
from .timer_storage import TimerStorage
from .tool_base import AlarmAssistantTool

_LOGGER = logging.getLogger(__name__)


class SetTimerTool(AlarmAssistantTool):
    """Tool for setting a timer."""

    name = "set_timer"
    description = "Set a countdown timer for a specific duration. Use this when the user wants to set a timer (not an alarm). Timers count down from a duration, while alarms trigger at a specific time."
    response_instruction = """
    Confirm to the user that the timer has been set with the duration and name.
    Keep your response concise and friendly, in plain text without formatting.
    """

    parameters = vol.Schema(
        {
            vol.Required(
                "duration_minutes",
                description="Duration in minutes. For example: 5 for 5 minutes, 30 for 30 minutes. For hours, multiply by 60 (e.g., 120 for 2 hours).",
            ): int,
            vol.Optional(
                "duration_seconds",
                description="Additional seconds to add to the duration. For example: 30 for 30 seconds. Default is 0.",
            ): int,
            vol.Required(
                "name",
                description="A descriptive name for the timer. Example: 'pizza', 'laundry', 'meeting', 'workout'",
            ): str,
            vol.Optional(
                "sound",
                description="Only set this when the user asks for a specific sound. Options: gentle, beep, chime, bell, custom. Leave it out to use the sound chosen in the settings.",
            ): str,
            vol.Optional(
                "media_player",
                description="Only set this when the user names a speaker. Leave it out and the timer rings on the device the user is talking to (or the default speaker). Example: 'media_player.kitchen_speaker'",
            ): str,
        }
    )

    def wrap_response(self, response: dict) -> dict:
        response["instruction"] = self.response_instruction
        return response

    def _format_duration(self, total_seconds: int) -> str:
        """Format duration as human readable string."""
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60

        parts = []
        if hours > 0:
            parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
        if minutes > 0:
            parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")
        if seconds > 0:
            parts.append(f"{seconds} second{'s' if seconds != 1 else ''}")

        return " ".join(parts) if parts else "0 seconds"

    async def _async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> JsonObjectType:
        """Call the tool to set a timer."""
        duration_minutes = tool_input.tool_args["duration_minutes"]
        duration_seconds = tool_input.tool_args.get("duration_seconds", 0)
        name = tool_input.tool_args["name"]
        sound = tool_input.tool_args.get("sound")
        media_player = tool_input.tool_args.get("media_player")

        total_seconds = (duration_minutes * 60) + duration_seconds

        if total_seconds <= 0:
            return {"error": "Duration must be greater than 0"}

        if total_seconds > 86400:  # 24 hours
            return {"error": "Timer duration cannot exceed 24 hours"}

        # Ring on the speaker the user named, or on the device they talk to
        media_player, error_msg = resolve_target(
            hass, media_player, llm_context.device_id
        )
        if error_msg:
            return {"error": error_msg}

        _LOGGER.info("Setting timer: %s for %d seconds", name, total_seconds)

        timer_manager = hass.data.get(DOMAIN, {}).get("timer_manager")
        if timer_manager is None:
            return {"error": "The Voice Alarm Assistant integration is not loaded"}

        try:
            timer = await timer_manager.async_start_timer(
                name=name,
                duration_seconds=total_seconds,
                sound=sound,
                media_player=media_player,
            )
            duration_str = self._format_duration(total_seconds)
            response = {
                "success": True,
                "timer_id": timer["id"],
                "duration_seconds": total_seconds,
                "end_time": timer["end_time"].strftime("%H:%M:%S"),
                "message": f"Timer '{name}' set for {duration_str}",
            }

            return self.wrap_response(response)

        except Exception as e:
            _LOGGER.error("Error setting timer: %s", e)
            return {"error": f"Failed to set timer: {e!s}"}


class ListTimersTool(AlarmAssistantTool):
    """Tool for listing all timers."""

    name = "list_timers"
    description = "List all currently running timers. Use this when the user asks what timers are set or running."
    response_instruction = """
    Present the list of timers to the user in a clear, conversational way.
    Include the name and remaining time for each timer.
    If there are no timers, let the user know in a friendly way.
    Keep your response concise and in plain text without formatting.
    """

    parameters = vol.Schema({})

    def wrap_response(self, response: dict) -> dict:
        response["instruction"] = self.response_instruction
        return response

    def _format_remaining(self, seconds: int) -> str:
        """Format remaining time as human readable string."""
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60

        if hours > 0:
            return f"{hours}h {minutes}m {secs}s"
        elif minutes > 0:
            return f"{minutes}m {secs}s"
        else:
            return f"{secs}s"

    async def _async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> JsonObjectType:
        """Call the tool to list timers."""
        _LOGGER.info("Listing all timers")

        try:
            storage = TimerStorage()
            timers = storage.get_all_timers()

            if not timers:
                return self.wrap_response(
                    {"timers": [], "message": "No timers are currently running"}
                )

            timer_list = []
            for timer in timers:
                remaining = storage.get_remaining_seconds(timer["id"])
                if remaining is not None and remaining > 0:
                    timer_info = {
                        "id": timer["id"],
                        "name": timer["name"],
                        "remaining_seconds": remaining,
                        "remaining_formatted": self._format_remaining(remaining),
                    }
                    if timer.get("media_player"):
                        timer_info["media_player"] = timer["media_player"]
                    timer_list.append(timer_info)

            if not timer_list:
                return self.wrap_response(
                    {"timers": [], "message": "No timers are currently running"}
                )

            return self.wrap_response(
                {
                    "timers": timer_list,
                    "count": len(timer_list),
                    "message": f"You have {len(timer_list)} timer{'s' if len(timer_list) != 1 else ''} running",
                }
            )

        except Exception as e:
            _LOGGER.error("Error listing timers: %s", e)
            return {"error": f"Failed to list timers: {e!s}"}


class CancelTimerTool(AlarmAssistantTool):
    """Tool for cancelling timers."""

    name = "cancel_timer"
    description = "Cancel one or more timers. Use this when the user wants to stop, cancel, or delete a timer. Can cancel by timer ID, by name, or all timers."
    response_instruction = """
    Confirm to the user which timer(s) were cancelled.
    Keep your response concise and friendly, in plain text without formatting.
    """

    parameters = vol.Schema(
        {
            vol.Optional(
                "timer_id",
                description="The specific ID of the timer to cancel. Use this if you know the exact timer ID from a previous list_timers call.",
            ): int,
            vol.Optional(
                "name",
                description="Cancel timer(s) by name or partial name match. Example: 'pizza' will cancel timers with 'pizza' in the name.",
            ): str,
            vol.Optional(
                "cancel_all",
                description="Set to true to cancel all timers. Use when user says 'cancel all timers' or 'stop all timers'.",
            ): bool,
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
        """Call the tool to cancel timer(s)."""
        timer_id = tool_input.tool_args.get("timer_id")
        name = tool_input.tool_args.get("name")
        cancel_all = tool_input.tool_args.get("cancel_all", False)

        _LOGGER.info(
            "Cancelling timer: ID=%s, name=%s, cancel_all=%s",
            timer_id,
            name,
            cancel_all,
        )

        timer_manager = hass.data.get(DOMAIN, {}).get("timer_manager")
        if timer_manager is None:
            return {"error": "The Voice Alarm Assistant integration is not loaded"}

        try:
            # "Stop the timer" while a finished timer rings means silence it
            if timer_manager.ringing_timers() and timer_id is None:
                count = await timer_manager.async_stop_ringing()
                return {
                    "success": True,
                    "stopped_ringing": count,
                    "message": f"Stopped {count} ringing timer{'s' if count != 1 else ''}",
                }
            timers = timer_manager.timers()
            if cancel_all:
                ids = [t["id"] for t in timers]
            elif timer_id is not None:
                ids = [t["id"] for t in timers if t["id"] == timer_id]
                if not ids:
                    return {"error": f"Timer with ID {timer_id} not found"}
            elif name:
                ids = [t["id"] for t in timers if name.lower() in t["name"].lower()]
                if not ids:
                    return {"error": f"No timers found matching '{name}'"}
            else:
                return {
                    "error": "Please specify timer_id, name, or cancel_all to cancel timers"
                }

            count = await timer_manager.async_cancel_timers(ids)
            if cancel_all:
                message = f"Cancelled all {count} timer{'s' if count != 1 else ''}"
            elif timer_id is not None:
                message = f"Cancelled timer with ID {timer_id}"
            else:
                message = f"Cancelled {count} timer{'s' if count != 1 else ''} matching '{name}'"
            return self.wrap_response(
                {"success": True, "cancelled_count": count, "message": message}
            )

        except Exception as e:
            _LOGGER.error("Error cancelling timer: %s", e)
            return {"error": f"Failed to cancel timer: {e!s}"}
