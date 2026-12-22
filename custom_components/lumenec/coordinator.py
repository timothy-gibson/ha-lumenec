"""Coordinator: WebSocket push with REST polling as a fallback."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import LumenecAuthError, LumenecClient, LumenecError
from .const import (
    CONFIG_CHANGED_RELOAD_DELAY,
    DOMAIN,
    FALLBACK_POLL_INTERVAL,
    WS_RECONNECT_MAX,
    WS_RECONNECT_MIN,
)

if TYPE_CHECKING:
    from . import LumenecConfigEntry

_LOGGER = logging.getLogger(__name__)


class LumenecCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Keeps the state of one device up to date."""

    config_entry: LumenecConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: LumenecConfigEntry,
        client: LumenecClient,
        info: dict[str, Any],
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {info.get('name', client.host)}",
            update_interval=FALLBACK_POLL_INTERVAL,
        )
        self.client = client
        self.info = info
        self.push_connected = False
        self._ws_task: asyncio.Task | None = None
        self._reload_scheduled = False

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.client.get_state()
        except LumenecAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except LumenecError as err:
            raise UpdateFailed(str(err)) from err

    @callback
    def start_push(self) -> None:
        """Start the WebSocket listener."""
        self._ws_task = self.config_entry.async_create_background_task(
            self.hass, self._ws_loop(), f"{DOMAIN}_ws_{self.client.host}"
        )

    async def _ws_loop(self) -> None:
        delay = WS_RECONNECT_MIN
        while True:
            try:
                await self.client.listen(self._handle_message, self._on_connected)
            except LumenecAuthError:
                _LOGGER.warning("Lumenec %s rejected the API key", self.client.host)
                self._set_push(False)
                self.config_entry.async_start_reauth(self.hass)
                return
            except LumenecError as err:
                _LOGGER.debug("Push channel to %s lost: %s", self.client.host, err)
            if self.push_connected:  # had a working connection: retry quickly
                delay = WS_RECONNECT_MIN
            self._set_push(False)
            await asyncio.sleep(delay)
            delay = min(delay * 2, WS_RECONNECT_MAX)

    async def _on_connected(self) -> None:
        self._set_push(True)

    @callback
    def _set_push(self, connected: bool) -> None:
        if connected == self.push_connected:
            return
        self.push_connected = connected
        # Poll only while push is unavailable.
        self.update_interval = None if connected else FALLBACK_POLL_INTERVAL
        if connected:
            _LOGGER.debug("Push channel to %s connected", self.client.host)
        else:
            self._schedule_refresh()

    @callback
    def _handle_message(self, msg: dict[str, Any]) -> None:
        kind = msg.get("type")
        if kind == "state":
            state = msg.get("state")
            if not isinstance(state, dict):
                return
            if msg.get("full") or self.data is None:
                self.async_set_updated_data(dict(state))
            else:
                self.async_set_updated_data({**self.data, **state})
        elif kind == "config_changed":
            self._schedule_reload()

    @callback
    def _schedule_reload(self) -> None:
        """The device's entities changed: reload once it has restarted."""
        if self._reload_scheduled:
            return
        self._reload_scheduled = True
        _LOGGER.info("Lumenec %s changed its configuration, reloading", self.client.host)

        @callback
        def _reload(_now: Any) -> None:
            self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)

        self.config_entry.async_on_unload(
            async_call_later(self.hass, CONFIG_CHANGED_RELOAD_DELAY, _reload)
        )

    @callback
    def apply_optimistic(self, key: str, value: Any) -> None:
        """Update local state right after a command (the device confirms via push)."""
        if self.data is not None:
            self.async_set_updated_data({**self.data, key: value})
