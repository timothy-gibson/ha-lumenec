"""Switches: relay outputs."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LumenecConfigEntry
from .api import LumenecError
from .entity import LumenecEntity, entities_for

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LumenecConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up switches."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(LumenecSwitch(coordinator, d) for d in entities_for(coordinator, "switch"))


class LumenecSwitch(LumenecEntity, SwitchEntity):
    """A relay output."""

    @property
    def is_on(self) -> bool | None:
        """Whether the relay is on."""
        v = self._value
        return bool(v) if v is not None else None

    async def _set(self, on: bool) -> None:
        try:
            await self.coordinator.client.control(self._key, on=on)
        except LumenecError as err:
            raise HomeAssistantError(f"Could not switch {self.entity_id}: {err}") from err
        self.coordinator.apply_optimistic(self._key, on)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the relay on."""
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the relay off."""
        await self._set(False)
