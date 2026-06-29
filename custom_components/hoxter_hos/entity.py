"""Shared entity helpers for Hoxter HOS A / ABRA."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import HoxterHosCoordinator


class HoxterHosEntity(CoordinatorEntity[HoxterHosCoordinator]):
    """Base entity for Hoxter HOS A / ABRA."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: HoxterHosCoordinator, key: str) -> None:
        """Initialize base entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_{key}"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        return DeviceInfo(**self.coordinator.device_info_dict)
