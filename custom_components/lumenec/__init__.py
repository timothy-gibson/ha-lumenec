"""The Lumenec integration: local push control of Lumenec Native ESP8266 lights."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY, CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import LumenecAuthError, LumenecClient, LumenecError
from .const import DEFAULT_PORT, DOMAIN
from .coordinator import LumenecCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.LIGHT,
    Platform.SENSOR,
    Platform.SWITCH,
]


@dataclass
class LumenecData:
    """Runtime data for a config entry."""

    client: LumenecClient
    coordinator: LumenecCoordinator
    info: dict[str, Any]


type LumenecConfigEntry = ConfigEntry[LumenecData]


async def async_setup_entry(hass: HomeAssistant, entry: LumenecConfigEntry) -> bool:
    """Set up a Lumenec device."""
    client = LumenecClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data.get(CONF_PORT, DEFAULT_PORT),
        entry.data.get(CONF_API_KEY),
    )
    try:
        info = await client.get_info()
    except LumenecAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except LumenecError as err:
        raise ConfigEntryNotReady(str(err)) from err

    coordinator = LumenecCoordinator(hass, entry, client, info)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = LumenecData(client=client, coordinator=coordinator, info=info)

    _remove_stale_entities(hass, entry, info)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.start_push()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: LumenecConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _remove_stale_entities(hass: HomeAssistant, entry: LumenecConfigEntry, info: dict[str, Any]) -> None:
    """Drop entities for sensors/outputs that were removed on the device."""
    device_id = info["id"]
    valid = {f"{device_id}_{e['id']}" for e in info.get("entities", [])}
    valid |= {f"{device_id}_restart", f"{device_id}_identify"}
    registry = er.async_get(hass)
    for ent in er.async_entries_for_config_entry(registry, entry.entry_id):
        if ent.unique_id not in valid:
            _LOGGER.debug("Removing stale entity %s", ent.entity_id)
            registry.async_remove(ent.entity_id)
