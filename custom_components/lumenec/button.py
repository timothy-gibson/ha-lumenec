"""Buttons: restart and identify."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import LumenecConfigEntry
from .api import LumenecClient, LumenecError
from .coordinator import LumenecCoordinator
from .entity import device_info

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class LumenecButtonDescription(ButtonEntityDescription):
    """Describes a Lumenec button."""

    press_fn: Callable[[LumenecClient], Awaitable[None]]


BUTTONS = (
    LumenecButtonDescription(
        key="restart",
        translation_key="restart",
        device_class=ButtonDeviceClass.RESTART,
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda c: c.restart(),
    ),
    LumenecButtonDescription(
        key="identify",
        translation_key="identify",
        device_class=ButtonDeviceClass.IDENTIFY,
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda c: c.identify(),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LumenecConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up buttons."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(LumenecButton(coordinator, d) for d in BUTTONS)


class LumenecButton(CoordinatorEntity[LumenecCoordinator], ButtonEntity):
    """Device action button."""

    _attr_has_entity_name = True
    entity_description: LumenecButtonDescription

    def __init__(self, coordinator: LumenecCoordinator, description: LumenecButtonDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.info['id']}_{description.key}"
        self._attr_device_info = device_info(coordinator)

    async def async_press(self) -> None:
        """Run the action on the device."""
        try:
            await self.entity_description.press_fn(self.coordinator.client)
        except LumenecError as err:
            raise HomeAssistantError(f"{self.entity_description.key} failed: {err}") from err
