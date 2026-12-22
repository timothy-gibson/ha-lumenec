"""Binary sensors: PIR, buttons, door/window contacts."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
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
    """Set up binary sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        LumenecBinarySensor(coordinator, d) for d in entities_for(coordinator, "binary_sensor")
    )


class LumenecBinarySensor(LumenecEntity, BinarySensorEntity):
    """A digital input."""

    def __init__(self, coordinator, desc) -> None:
        super().__init__(coordinator, desc)
        dc = desc.get("device_class")
        try:
            self._attr_device_class = BinarySensorDeviceClass(dc) if dc else None
        except ValueError:
            self._attr_device_class = None

    @property
    def is_on(self) -> bool | None:
        """Input state."""
        v = self._value
        return bool(v) if v is not None else None
