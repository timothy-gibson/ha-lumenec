"""Config flow tests."""

from __future__ import annotations

from ipaddress import ip_address
from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.const import CONF_API_KEY, CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.lumenec.api import LumenecAuthError, LumenecConnectionError
from custom_components.lumenec.const import DOMAIN

from .conftest import DEVICE_ID, HOST, INFO, FakeClient

DISCOVERY = ZeroconfServiceInfo(
    ip_address=ip_address(HOST),
    ip_addresses=[ip_address(HOST)],
    port=80,
    hostname="kitchen-leds.local.",
    type="_lumenec._tcp.local.",
    name="kitchen-leds._lumenec._tcp.local.",
    properties={"id": DEVICE_ID, "fw": "1.0.0", "name": "Kitchen LEDs"},
)


@pytest.fixture(autouse=True)
def no_setup():
    """Don't actually set up entries created by the flow."""
    with patch("custom_components.lumenec.async_setup_entry", return_value=True):
        yield


async def test_user_flow(hass: HomeAssistant, mock_client: FakeClient) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kitchen LEDs"
    assert result["data"] == {CONF_HOST: HOST, CONF_PORT: 80}
    assert result["result"].unique_id == DEVICE_ID


async def test_user_flow_api_key(hass: HomeAssistant, mock_client: FakeClient) -> None:
    mock_client.get_info.side_effect = LumenecAuthError("auth")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["errors"] == {"base": "api_key_required"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST, CONF_API_KEY: "wrong"}
    )
    assert result["errors"] == {"base": "invalid_auth"}

    mock_client.get_info.side_effect = None
    mock_client.get_info.return_value = INFO
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST, CONF_API_KEY: "secret"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_API_KEY] == "secret"


async def test_user_flow_cannot_connect(hass: HomeAssistant, mock_client: FakeClient) -> None:
    mock_client.get_info.side_effect = LumenecConnectionError("down")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_already_configured_updates_host(
    hass: HomeAssistant, mock_client: FakeClient, mock_config_entry: MockConfigEntry
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: "10.0.0.9"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert mock_config_entry.data[CONF_HOST] == "10.0.0.9"


async def test_zeroconf_flow(hass: HomeAssistant, mock_client: FakeClient) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=DISCOVERY
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "zeroconf_confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kitchen LEDs"
    assert result["data"] == {CONF_HOST: HOST, CONF_PORT: 80}


async def test_zeroconf_flow_with_api_key(hass: HomeAssistant, mock_client: FakeClient) -> None:
    mock_client.get_info.side_effect = LumenecAuthError("auth")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=DISCOVERY
    )
    assert result["step_id"] == "zeroconf_confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: "bad"})
    assert result["errors"] == {"base": "invalid_auth"}

    mock_client.get_info.side_effect = None
    mock_client.get_info.return_value = INFO
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: "secret"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_API_KEY] == "secret"


async def test_user_flow_accepts_pasted_url(hass: HomeAssistant, mock_client: FakeClient) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: " http://kitchen-leds.local/ ", CONF_API_KEY: "  "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_HOST: "kitchen-leds.local", CONF_PORT: 80}


async def test_zeroconf_already_configured_updates_host(
    hass: HomeAssistant, mock_client: FakeClient, mock_config_entry: MockConfigEntry
) -> None:
    mock_config_entry.add_to_hass(hass)
    moved = ZeroconfServiceInfo(
        ip_address=ip_address("192.168.1.77"),
        ip_addresses=[ip_address("192.168.1.77")],
        port=80,
        hostname=DISCOVERY.hostname,
        type=DISCOVERY.type,
        name=DISCOVERY.name,
        properties=DISCOVERY.properties,
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=moved
    )
    assert result["type"] is FlowResultType.ABORT
    assert mock_config_entry.data[CONF_HOST] == "192.168.1.77"


async def test_reauth(hass: HomeAssistant, mock_client: FakeClient, mock_config_entry: MockConfigEntry) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"

    mock_client.get_info.side_effect = LumenecAuthError("auth")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: "bad"})
    assert result["errors"] == {"base": "invalid_auth"}

    mock_client.get_info.side_effect = None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: "new"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert mock_config_entry.data[CONF_API_KEY] == "new"
