"""Base entity for Lumenec."""

from __future__ import annotations

from typing import Any

from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo, format_mac
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import LumenecCoordinator


def device_info(coordinator: LumenecCoordinator) -> DeviceInfo:
    """Device registry info from /api/info."""
    info = coordinator.info
    connections = set()
    if mac := info.get("mac"):
        connections.add((CONNECTION_NETWORK_MAC, format_mac(mac)))
    return DeviceInfo(
        identifiers={(DOMAIN, info["id"])},
        connections=connections,
        name=info.get("name"),
        manufacturer=info.get("manufacturer", MANUFACTURER),
        model=info.get("model"),
        sw_version=info.get("fw"),
        configuration_url=coordinator.client.base_url,
    )


class LumenecEntity(CoordinatorEntity[LumenecCoordinator]):
    """An entity described by one item of the device's entity list."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: LumenecCoordinator, desc: dict[str, Any]) -> None:
        super().__init__(coordinator)
        self._key: str = desc["id"]
        self._desc = desc
        self._attr_unique_id = f"{coordinator.info['id']}_{self._key}"
        self._attr_device_info = device_info(coordinator)
        # The main light takes the device's name (e.g. "Kitchen LEDs" rather than "Kitchen LEDs Light").
        self._attr_name = None if desc.get("main") else desc.get("name")
        if desc.get("diagnostic"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def _value(self) -> Any:
        data = self.coordinator.data or {}
        return data.get(self._key)

    @property
    def available(self) -> bool:
        """Available while the device answers and reports this entity."""
        return super().available and self._key in (self.coordinator.data or {})


def entities_for(coordinator: LumenecCoordinator, platform: str) -> list[dict[str, Any]]:
    """Entity descriptions for one platform."""
    return [e for e in coordinator.info.get("entities", []) if e.get("platform") == platform]
