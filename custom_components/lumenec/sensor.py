"""Sensors: DHT temperature/humidity, analog input, Wi-Fi signal and uptime."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LumenecConfigEntry
from .entity import LumenecEntity, entities_for

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LumenecConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(LumenecSensor(coordinator, d) for d in entities_for(coordinator, "sensor"))


class LumenecSensor(LumenecEntity, SensorEntity):
    """A numeric sensor."""

    def __init__(self, coordinator, desc) -> None:
        super().__init__(coordinator, desc)
        dc = desc.get("device_class")
        try:
            self._attr_device_class = SensorDeviceClass(dc) if dc else None
        except ValueError:
            self._attr_device_class = None
        self._attr_native_unit_of_measurement = desc.get("unit")
        if self._key == "uptime":
            self._attr_state_class = None
            self._attr_entity_registry_enabled_default = False
        else:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        if self._key == "rssi":
            self._attr_entity_registry_enabled_default = False

    @property
    def native_value(self) -> float | int | None:
        """Current reading (anything non-numeric from the device reads as unknown)."""
        v = self._value
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
