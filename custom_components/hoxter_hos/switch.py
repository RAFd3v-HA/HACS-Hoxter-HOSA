"""Expose the heating session to viewers that accept only lights and switches."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import HoxterHosCoordinator
from .entity import HoxterHosEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Expose one display switch per fireplace using the existing BLE coordinator."""
    coordinator: HoxterHosCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([HoxterHosFireplaceDisplay(coordinator)])


class HoxterHosFireplaceDisplay(HoxterHosEntity, SwitchEntity):
    """Mirror the heating status for NeonPlan3D without any device controls."""

    _attr_translation_key = "fireplace_active"
    _attr_icon = "mdi:fireplace"

    def __init__(self, coordinator: HoxterHosCoordinator) -> None:
        """Set a stable per-device identity."""
        super().__init__(coordinator, "fireplace_active")

    @property
    def is_on(self) -> bool | None:
        """Derive the display exclusively from the latest successful reading."""
        data = self.coordinator.data
        if data is None or not self.coordinator.last_update_success:
            return None
        return data.status_341.heating_active

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Ignore on requests, including those from the default toggle handler."""

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Ignore off requests and leave the measured state unchanged."""
