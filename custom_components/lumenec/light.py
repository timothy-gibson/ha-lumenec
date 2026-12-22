"""Lights: the main LED channel and extra dimmable PWM outputs."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_TRANSITION,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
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
    """Set up lights."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(LumenecLight(coordinator, d) for d in entities_for(coordinator, "light"))


class LumenecLight(LumenecEntity, LightEntity):
    """A dimmable PWM channel."""

    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_supported_features = LightEntityFeature.TRANSITION

    @property
    def is_on(self) -> bool | None:
        """Whether the light is on."""
        v = self._value
        return bool(v.get("on")) if isinstance(v, dict) else None

    @property
    def brightness(self) -> int | None:
        """Brightness 0-255."""
        v = self._value
        b = v.get("brightness") if isinstance(v, dict) else None
        return max(0, min(255, int(b))) if isinstance(b, (int, float)) and not isinstance(b, bool) else None

    async def _send(self, on: bool, **kwargs: Any) -> None:
        brightness = kwargs.get(ATTR_BRIGHTNESS)
        transition = kwargs.get(ATTR_TRANSITION)
        transition_ms = round(transition * 1000) if transition is not None else None
        try:
            await self.coordinator.client.control(
                self._key, on=on, brightness=brightness if on else None, transition_ms=transition_ms
            )
        except LumenecError as err:
            raise HomeAssistantError(f"Could not control {self.entity_id}: {err}") from err
        current = dict(self._value or {})
        current["on"] = on
        if on and brightness:
            current["brightness"] = brightness
        self.coordinator.apply_optimistic(self._key, current)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on, optionally with brightness and transition."""
        await self._send(True, **kwargs)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off, optionally with a transition."""
        await self._send(False, **kwargs)
