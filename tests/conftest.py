"""Fixtures for Lumenec tests."""

from __future__ import annotations

import asyncio
from collections.abc import Generator
import copy
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.lumenec.const import DOMAIN

pytest_plugins = "pytest_homeassistant_custom_component"

DEVICE_ID = "a1b2c3"
HOST = "192.168.1.50"

INFO: dict[str, Any] = {
    "id": DEVICE_ID,
    "name": "Kitchen LEDs",
    "model": "Freenove ESP8266",
    "manufacturer": "Lumenec",
    "fw": "1.0.0",
    "mode": "native",
    "mac": "AA:BB:CC:DD:EE:FF",
    "host": "kitchen-leds",
    "entities": [
        {"id": "light", "platform": "light", "name": "Light", "main": True},
        {"id": "o1", "platform": "switch", "name": "Relay 1"},
        {"id": "o2", "platform": "light", "name": "Dimmer 1"},
        {"id": "s1_t", "platform": "sensor", "name": "Climate Temperature", "device_class": "temperature", "unit": "°C"},
        {"id": "s1_h", "platform": "sensor", "name": "Climate Humidity", "device_class": "humidity", "unit": "%"},
        {"id": "s2", "platform": "binary_sensor", "name": "Motion", "device_class": "motion"},
        {"id": "s3", "platform": "sensor", "name": "Analog", "unit": "%"},
        {"id": "rssi", "platform": "sensor", "name": "Wi-Fi signal", "device_class": "signal_strength",
         "unit": "dBm", "diagnostic": True},
        {"id": "uptime", "platform": "sensor", "name": "Uptime", "device_class": "duration", "unit": "s",
         "diagnostic": True},
    ],
}

STATE: dict[str, Any] = {
    "light": {"on": True, "brightness": 128},
    "o1": False,
    "o2": {"on": False, "brightness": 255},
    "s1_t": 21.5,
    "s1_h": 40.0,
    "s2": False,
    "s3": 12.5,
    "rssi": -60,
    "uptime": 100,
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom_components/ in every test."""


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """A configured device."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Kitchen LEDs",
        unique_id=DEVICE_ID,
        data={"host": HOST, "port": 80},
    )


class FakeClient:
    """Stands in for LumenecClient; push messages with .push()."""

    def __init__(self) -> None:
        self.host = HOST
        self.port = 80
        self.base_url = f"http://{HOST}:80"
        self.web_url = f"http://{HOST}/"
        self.get_info = AsyncMock(return_value=copy.deepcopy(INFO))
        self.get_state = AsyncMock(return_value=copy.deepcopy(STATE))
        self.control = AsyncMock()
        self.identify = AsyncMock()
        self.restart = AsyncMock()
        self._on_message = None
        self._stop = asyncio.Event()

    async def listen(self, on_message, on_connected=None) -> None:
        self._on_message = on_message
        if on_connected:
            await on_connected()
        await self._stop.wait()

    def push(self, msg: dict[str, Any]) -> None:
        assert self._on_message is not None, "push channel not connected"
        self._on_message(msg)


@pytest.fixture
def mock_client() -> Generator[FakeClient]:
    """Patch the client everywhere it is constructed."""
    client = FakeClient()
    factory = MagicMock(return_value=client)
    with (
        patch("custom_components.lumenec.LumenecClient", factory),
        patch("custom_components.lumenec.config_flow.LumenecClient", factory),
    ):
        yield client
