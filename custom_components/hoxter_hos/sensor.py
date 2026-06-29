"""Sensors for Hoxter HOS A / ABRA."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import HoxterHosCoordinator
from .entity import HoxterHosEntity
from .parser import HoxterData


@dataclass(frozen=True, kw_only=True)
class HoxterHosSensorEntityDescription(SensorEntityDescription):
    """Description for a Hoxter sensor."""

    value_fn: Callable[[HoxterData], Any]


SENSOR_DESCRIPTIONS: tuple[HoxterHosSensorEntityDescription, ...] = (
    HoxterHosSensorEntityDescription(
        key="t_start",
        translation_key="t_start",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.status_341.t_start,
    ),
    HoxterHosSensorEntityDescription(
        key="firebox_temperature",
        translation_key="firebox_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.status_341.firebox_temperature,
    ),
    HoxterHosSensorEntityDescription(
        key="air_status",
        translation_key="air_status",
        value_fn=lambda data: data.status_341.air_status,
    ),
    HoxterHosSensorEntityDescription(
        key="draught_lever_status",
        translation_key="draught_lever_status",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.status_341.draught_lever_status,
    ),
    HoxterHosSensorEntityDescription(
        key="flap_position_candidate",
        translation_key="flap_position_candidate",
        value_fn=lambda data: data.status_341.flap_position_candidate,
    ),
    HoxterHosSensorEntityDescription(
        key="burn_time_candidate",
        translation_key="burn_time_candidate",
        native_unit_of_measurement="s",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.status_341.burn_time_candidate,
    ),
    HoxterHosSensorEntityDescription(
        key="rssi",
        translation_key="rssi",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        native_unit_of_measurement="dBm",
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.rssi,
    ),
    HoxterHosSensorEntityDescription(
        key="firmware_revision",
        translation_key="firmware_revision",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.device_info.firmware_revision,
    ),
    HoxterHosSensorEntityDescription(
        key="hardware_revision",
        translation_key="hardware_revision",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.device_info.hardware_revision,
    ),
    HoxterHosSensorEntityDescription(
        key="software_revision",
        translation_key="software_revision",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.device_info.software_revision,
    ),
    HoxterHosSensorEntityDescription(
        key="raw_341",
        translation_key="raw_341",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.status_341.raw_hex,
    ),
    HoxterHosSensorEntityDescription(
        key="raw_343",
        translation_key="raw_343",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.raw_343_hex,
    ),
    HoxterHosSensorEntityDescription(
        key="raw_344",
        translation_key="raw_344",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.raw_344_hex,
    ),
    HoxterHosSensorEntityDescription(
        key="raw_345",
        translation_key="raw_345",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.raw_345_hex,
    ),
    HoxterHosSensorEntityDescription(
        key="info_345_text_candidate",
        translation_key="info_345_text_candidate",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.info_345_text_candidate,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Hoxter HOS A / ABRA sensors."""
    coordinator: HoxterHosCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        HoxterHosSensor(coordinator, description) for description in SENSOR_DESCRIPTIONS
    )


class HoxterHosSensor(HoxterHosEntity, SensorEntity):
    """Representation of a Hoxter HOS A / ABRA sensor."""

    entity_description: HoxterHosSensorEntityDescription

    def __init__(
        self,
        coordinator: HoxterHosCoordinator,
        description: HoxterHosSensorEntityDescription,
    ) -> None:
        """Initialize sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return sensor value."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)
