"""Base class for the LLM tools of this integration."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import llm

from .const import DOMAIN

# Home Assistant 2026.x expects tools to return a ToolResult. Older versions
# do not have it and take the plain dict.
_TOOL_RESULT = getattr(llm, "ToolResult", None)


class AlarmAssistantTool(llm.Tool):
    """Tool that says which integration provides it and wraps its result."""

    integration = DOMAIN

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> Any:
        """Run the tool."""
        result = await self._async_call(hass, tool_input, llm_context)
        if _TOOL_RESULT is None:
            return result
        return _TOOL_RESULT(data=result, error="error" in result)

    async def _async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> dict[str, Any]:
        raise NotImplementedError
