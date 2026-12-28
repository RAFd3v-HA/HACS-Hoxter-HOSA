"""Binary sensors for Hoxter HOS A."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import HoxterHosCoordinator
from .entity import HoxterHosEntity
from .parser import HoxterData


@dataclass(frozen=True, kw_only=True)
class HoxterHosBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Description for a Hoxter binary sensor."""

    value_fn: Callable[[HoxterData], bool | None]


BINARY_SENSOR_DESCRIPTIONS: tuple[HoxterHosBinarySensorEntityDescription, ...] = (
    HoxterHosBinarySensorEntityDescription(
        key="door_open",
        translation_key="door_open",
        device_class=BinarySensorDeviceClass.DOOR,
        value_fn=lambda data: data.status_341.door_open,
    ),
    HoxterHosBinarySensorEntityDescription(
        key="incorrect_ignition",
        translation_key="incorrect_ignition",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda data: data.incorrect_ignition,
    ),
    HoxterHosBinarySensorEntityDescription(
        key="door_air_state_candidate",
        translation_key="door_air_state_candidate",
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.status_341.door_air_state_candidate,
    ),
    HoxterHosBinarySensorEntityDescription(
        key="draught_lever_normal_candidate",
        translation_key="draught_lever_normal_candidate",
        value_fn=lambda data: data.status_341.manual_control_active,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Hoxter HOS A binary sensors."""
    coordinator: HoxterHosCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        HoxterHosBinarySensor(coordinator, description)
        for description in BINARY_SENSOR_DESCRIPTIONS
    )


class HoxterHosBinarySensor(HoxterHosEntity, BinarySensorEntity):
    """Representation of a Hoxter HOS A binary sensor."""

    entity_description: HoxterHosBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: HoxterHosCoordinator,
        description: HoxterHosBinarySensorEntityDescription,
    ) -> None:
        """Initialize binary sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return binary state."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)
