"""Sensors for Hoxter HOS A."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite
from time import monotonic
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DEFAULT_UPDATE_INTERVAL, DOMAIN
from .coordinator import HoxterHosCoordinator
from .entity import HoxterHosEntity
from .parser import HoxterData


@dataclass(frozen=True, kw_only=True)
class HoxterHosSensorEntityDescription(SensorEntityDescription):
    """Description for a Hoxter sensor."""

    value_fn: Callable[[HoxterData], Any]


BURN_PHASE_BY_AIR_STATUS: dict[int | None, str] = {
    0: "inactive",
    2: "heating_up",
    3: "combustion",
    4: "active_combustion",
    5: "burnout",
    6: "embers",
}

# The intermediate air-control stages are evenly spaced on this display scale.
AIR_STAGE_PERCENT_BY_STATUS: dict[int | None, int] = {
    0: 0,
    2: 100,
    3: 75,
    4: 50,
    5: 25,
    6: 0,
}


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
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda data: AIR_STAGE_PERCENT_BY_STATUS.get(data.status_341.air_status),
    ),
    HoxterHosSensorEntityDescription(
        key="burn_phase",
        translation_key="burn_phase",
        device_class=SensorDeviceClass.ENUM,
        options=list(BURN_PHASE_BY_AIR_STATUS.values()),
        value_fn=lambda data: BURN_PHASE_BY_AIR_STATUS.get(data.status_341.air_status),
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
    """Set up Hoxter HOS A sensors."""
    coordinator: HoxterHosCoordinator = hass.data[DOMAIN][entry.entry_id]
    sensors = [HoxterHosSensor(coordinator, description) for description in SENSOR_DESCRIPTIONS]
    async_add_entities([*sensors, HoxterHosOperatingHours(coordinator)])


class HoxterHosSensor(HoxterHosEntity, SensorEntity):
    """Representation of a Hoxter HOS A sensor."""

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


class HoxterHosOperatingHours(HoxterHosEntity, RestoreSensor):
    """Accumulate the observed duration at or above the HOS A start temperature."""

    _attr_translation_key = "operating_hours"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator: HoxterHosCoordinator) -> None:
        """Initialize an independent counter for this HOS A device."""
        super().__init__(coordinator, "operating_hours")
        self._attr_native_value = 0.0
        self._previous_hot_sample: float | None = None
        update_interval = coordinator.update_interval or DEFAULT_UPDATE_INTERVAL
        self._max_sample_gap = 2 * update_interval.total_seconds()

    @property
    def available(self) -> bool:
        """Keep the accumulated total visible during a Bluetooth outage."""
        return True

    async def async_added_to_hass(self) -> None:
        """Restore the total and start counting from the first observed hot sample."""
        await super().async_added_to_hass()
        restored = await self.async_get_last_sensor_data()
        if restored is not None and restored.native_unit_of_measurement == UnitOfTime.HOURS:
            value = restored.native_value
            if isinstance(value, (int, float)) and isfinite(value) and value >= 0:
                self._attr_native_value = float(value)
        self._record_sample()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Record each valid polling interval and publish the accumulated time."""
        self._record_sample()
        super()._handle_coordinator_update()

    @callback
    def _record_sample(self) -> None:
        """Only include intervals bounded by two valid hot samples."""
        previous = self._previous_hot_sample
        self._previous_hot_sample = None
        if self.hass.is_stopping or not self.coordinator.last_update_success:
            return
        if (data := self.coordinator.data) is None:
            return

        status = data.status_341
        if (
            status.t_start is None
            or not 80 <= status.t_start <= 250
            or status.firebox_temperature is None
            or status.firebox_temperature < status.t_start
        ):
            return

        now = monotonic()
        self._previous_hot_sample = now
        if previous is not None and 0 < (elapsed := now - previous) <= self._max_sample_gap:
            self._attr_native_value += elapsed / 3600
