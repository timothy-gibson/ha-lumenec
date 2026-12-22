"""Setup, entities, push updates and control."""

from __future__ import annotations

from homeassistant.components.light import ATTR_BRIGHTNESS, ATTR_TRANSITION
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.lumenec.api import LumenecAuthError, LumenecConnectionError
from custom_components.lumenec.const import DOMAIN

from .conftest import DEVICE_ID, FakeClient


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_setup_creates_entities(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_client: FakeClient
) -> None:
    await _setup(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED

    light = hass.states.get("light.kitchen_leds")
    assert light.state == STATE_ON
    assert light.attributes[ATTR_BRIGHTNESS] == 128
    assert hass.states.get("light.kitchen_leds_dimmer_1").state == STATE_OFF
    assert hass.states.get("switch.kitchen_leds_relay_1").state == STATE_OFF
    temp = hass.states.get("sensor.kitchen_leds_climate_temperature")
    assert temp.state == "21.5"
    assert temp.attributes["device_class"] == "temperature"
    assert hass.states.get("sensor.kitchen_leds_climate_humidity").state == "40.0"
    assert hass.states.get("sensor.kitchen_leds_analog").state == "12.5"
    motion = hass.states.get("binary_sensor.kitchen_leds_motion")
    assert motion.state == STATE_OFF
    assert motion.attributes["device_class"] == "motion"
    assert hass.states.get("button.kitchen_leds_identify") is not None

    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, DEVICE_ID)})
    assert device.configuration_url == "http://192.168.1.50/"

    registry = er.async_get(hass)
    rssi = registry.async_get("sensor.kitchen_leds_wi_fi_signal")
    assert rssi.entity_category == er.EntityCategory.DIAGNOSTIC
    assert rssi.disabled_by is er.RegistryEntryDisabler.INTEGRATION


async def test_push_updates(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_client: FakeClient
) -> None:
    await _setup(hass, mock_config_entry)

    mock_client.push({"type": "state", "state": {"s2": True, "s1_t": 22.0}})
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.kitchen_leds_motion").state == STATE_ON
    assert hass.states.get("sensor.kitchen_leds_climate_temperature").state == "22.0"
    # untouched entities keep their state
    assert hass.states.get("light.kitchen_leds").state == STATE_ON

    mock_client.push({"type": "state", "state": {"light": {"on": False, "brightness": 128}}})
    await hass.async_block_till_done()
    assert hass.states.get("light.kitchen_leds").state == STATE_OFF


async def test_light_control(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_client: FakeClient
) -> None:
    await _setup(hass, mock_config_entry)

    await hass.services.async_call(
        "light",
        "turn_on",
        {ATTR_ENTITY_ID: "light.kitchen_leds", ATTR_BRIGHTNESS: 200, ATTR_TRANSITION: 2},
        blocking=True,
    )
    mock_client.control.assert_awaited_with("light", on=True, brightness=200, transition_ms=2000)
    assert hass.states.get("light.kitchen_leds").attributes[ATTR_BRIGHTNESS] == 200

    await hass.services.async_call("light", "turn_off", {ATTR_ENTITY_ID: "light.kitchen_leds"}, blocking=True)
    mock_client.control.assert_awaited_with("light", on=False, brightness=None, transition_ms=None)
    assert hass.states.get("light.kitchen_leds").state == STATE_OFF


async def test_switch_and_buttons(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_client: FakeClient
) -> None:
    await _setup(hass, mock_config_entry)

    await hass.services.async_call(
        "switch", "turn_on", {ATTR_ENTITY_ID: "switch.kitchen_leds_relay_1"}, blocking=True
    )
    mock_client.control.assert_awaited_with("o1", on=True)
    assert hass.states.get("switch.kitchen_leds_relay_1").state == STATE_ON

    await hass.services.async_call("button", "press", {ATTR_ENTITY_ID: "button.kitchen_leds_identify"}, blocking=True)
    mock_client.identify.assert_awaited_once()


async def test_setup_not_ready(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_client: FakeClient
) -> None:
    mock_client.get_info.side_effect = LumenecConnectionError("offline")
    await _setup(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_auth_failed_starts_reauth(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_client: FakeClient
) -> None:
    mock_client.get_info.side_effect = LumenecAuthError("nope")
    await _setup(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert any(f["context"]["source"] == "reauth" for f in flows)


async def test_stale_entities_removed(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_client: FakeClient
) -> None:
    mock_config_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    stale = registry.async_get_or_create(
        "sensor", DOMAIN, f"{DEVICE_ID}_s9_t", config_entry=mock_config_entry
    )
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(stale.entity_id) is None


async def test_unload(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_client: FakeClient
) -> None:
    await _setup(hass, mock_config_entry)
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED


async def test_malformed_push_ignored(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_client: FakeClient
) -> None:
    await _setup(hass, mock_config_entry)
    mock_client.push({"type": "state", "state": ["not", "a", "dict"]})
    mock_client.push({"type": "state"})
    await hass.async_block_till_done()
    assert hass.states.get("light.kitchen_leds").state == STATE_ON


async def test_diagnostics_redacts_secrets(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_client: FakeClient
) -> None:
    from custom_components.lumenec.diagnostics import async_get_config_entry_diagnostics

    entry = MockConfigEntry(
        domain=DOMAIN, title="Kitchen LEDs", unique_id=DEVICE_ID, data={**mock_config_entry.data, "api_key": "s3cret"}
    )
    await _setup(hass, entry)
    mock_config_entry = entry
    diag = await async_get_config_entry_diagnostics(hass, mock_config_entry)
    text = repr(diag)
    assert "s3cret" not in text
    assert "192.168.1.50" not in text
    assert "AA:BB:CC:DD:EE:FF" not in text


async def test_wrong_value_types_read_as_unknown(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_client: FakeClient
) -> None:
    await _setup(hass, mock_config_entry)
    mock_client.push({"type": "state", "state": {"s1_t": "hot", "light": {"on": True, "brightness": "max"}}})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.kitchen_leds_climate_temperature").state == "unknown"
    light = hass.states.get("light.kitchen_leds")
    assert light.state == STATE_ON
    assert light.attributes[ATTR_BRIGHTNESS] is None
