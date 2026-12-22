"""Diagnostics for Lumenec."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY, CONF_HOST
from homeassistant.core import HomeAssistant

from . import LumenecConfigEntry

# Diagnostics get pasted into public issues: leave out the key and anything that identifies the network.
TO_REDACT = {CONF_API_KEY, CONF_HOST, "host", "mac", "ip"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: LumenecConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    data = entry.runtime_data
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "info": async_redact_data(data.info, TO_REDACT),
        "state": data.coordinator.data,
        "push_connected": data.coordinator.push_connected,
    }
