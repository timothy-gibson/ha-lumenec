"""Async client for the Lumenec Native device API (REST + WebSocket push)."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
import logging
from typing import Any

import aiohttp

from .const import DEFAULT_PORT, WS_RECEIVE_TIMEOUT

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=10)


class LumenecError(Exception):
    """Base error talking to a Lumenec device."""


class LumenecConnectionError(LumenecError):
    """The device could not be reached or replied with garbage."""


class LumenecAuthError(LumenecError):
    """The API key is missing or wrong."""


class LumenecClient:
    """Talks to one Lumenec device."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        port: int = DEFAULT_PORT,
        api_key: str | None = None,
    ) -> None:
        self._session = session
        self.host = host
        self.port = port
        self.api_key = api_key or None

    @property
    def base_url(self) -> str:
        """HTTP base URL of the device."""
        return f"http://{self.host}:{self.port}"

    @property
    def web_url(self) -> str:
        """The device's own settings page (shown as "Visit" on the device in Home Assistant)."""
        return f"http://{self.host}/" if self.port == DEFAULT_PORT else f"http://{self.host}:{self.port}/"

    def _headers(self) -> dict[str, str]:
        if self.api_key:
            return {"Authorization": f"Bearer {self.api_key}"}
        return {}

    async def _request(
        self, method: str, path: str, json: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        try:
            async with self._session.request(
                method,
                f"{self.base_url}{path}",
                json=json,
                headers=self._headers(),
                timeout=REQUEST_TIMEOUT,
            ) as resp:
                if resp.status == 401:
                    raise LumenecAuthError("Invalid or missing API key")
                data = await resp.json(content_type=None)
                if resp.status >= 400:
                    msg = data.get("error") if isinstance(data, dict) else None
                    raise LumenecError(msg or f"HTTP {resp.status}")
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise LumenecConnectionError(f"Error talking to {self.host}: {err}") from err
        if not isinstance(data, dict):
            raise LumenecConnectionError("Unexpected response")
        return data

    async def get_info(self) -> dict[str, Any]:
        """Device information and entity list."""
        return await self._request("GET", "/api/info")

    async def get_state(self) -> dict[str, Any]:
        """Current state of every entity."""
        return await self._request("GET", "/api/state")

    async def control(
        self,
        entity_id: str,
        *,
        on: bool | None = None,
        brightness: int | None = None,
        transition_ms: int | None = None,
    ) -> None:
        """Switch or dim a light/output."""
        body: dict[str, Any] = {"id": entity_id}
        if on is not None:
            body["on"] = on
        if brightness is not None:
            body["brightness"] = max(0, min(255, int(brightness)))
        if transition_ms is not None:
            body["transition"] = max(0, int(transition_ms))
        await self._request("POST", "/api/control", body)

    async def identify(self) -> None:
        """Blink the light."""
        await self._request("POST", "/api/identify", {})

    async def restart(self) -> None:
        """Restart the device."""
        await self._request("POST", "/api/restart", {})

    async def listen(
        self,
        on_message: Callable[[dict[str, Any]], None],
        on_connected: Callable[[], Awaitable[None] | None] | None = None,
    ) -> None:
        """Stay connected to /ws and hand every message to on_message.

        Returns when the connection closes; raises LumenecAuthError if the API key is
        rejected and LumenecConnectionError on network errors.
        """
        url = f"ws://{self.host}:{self.port}/ws"
        try:
            async with self._session.ws_connect(url, timeout=aiohttp.ClientWSTimeout(ws_close=10)) as ws:
                while True:
                    msg = await ws.receive(timeout=WS_RECEIVE_TIMEOUT)
                    if msg.type in (
                        aiohttp.WSMsgType.CLOSE,
                        aiohttp.WSMsgType.CLOSED,
                        aiohttp.WSMsgType.CLOSING,
                        aiohttp.WSMsgType.ERROR,
                    ):
                        return
                    if msg.type != aiohttp.WSMsgType.TEXT:
                        continue
                    try:
                        data = msg.json()
                    except ValueError:
                        data = None
                    if not isinstance(data, dict):
                        _LOGGER.debug("Ignoring malformed message from %s", self.host)
                        continue
                    kind = data.get("type")
                    if kind == "auth_required":
                        if not self.api_key:
                            raise LumenecAuthError("Device requires an API key")
                        await ws.send_json({"type": "auth", "token": self.api_key})
                        continue
                    if kind == "auth_failed":
                        raise LumenecAuthError("Device rejected the API key")
                    if kind == "state" and data.get("full") and on_connected:
                        result = on_connected()
                        if asyncio.iscoroutine(result):
                            await result
                    on_message(data)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise LumenecConnectionError(f"WebSocket to {self.host} failed: {err}") from err
