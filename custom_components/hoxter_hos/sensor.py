"""Sensors for Hoxter HOS A."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from math import ceil, isfinite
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
from homeassistant.const import (
    CONF_UNIT_OF_MEASUREMENT,
    PERCENTAGE,
    EntityCategory,
    Platform,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DEFAULT_UPDATE_INTERVAL, DOMAIN
from .coordinator import HoxterHosCoordinator
from .entity import HoxterHosEntity
from .ignition import t_start_remaining
from .parser import HoxterData


@dataclass(frozen=True, kw_only=True)
class HoxterHosSensorEntityDescription(SensorEntityDescription):
    """Description for a Hoxter sensor."""

    value_fn: Callable[[HoxterData], Any]


@dataclass(frozen=True)
class BurnStage:
    """Three views of one controller status, shared by the display sensors."""

    code: str
    phase: str
    air_percent: int


# The intermediate air-control stages are evenly spaced on this display scale.
BURN_STAGES: dict[int | None, BurnStage] = {
    0: BurnStage("Po0", "inactive", 0),
    2: BurnStage("Po1", "heating_up", 100),
    3: BurnStage("Po2", "combustion", 75),
    4: BurnStage("Po3", "active_combustion", 50),
    5: BurnStage("Po4", "burnout", 25),
    6: BurnStage("Po5", "embers", 0),
}


def _minutes_left(seconds: int | None) -> int | None:
    """Keep the last minute visible until the deadline actually expires."""
    return None if seconds is None else ceil(seconds / 60)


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
        value_fn=lambda data: (
            stage.air_percent if (stage := BURN_STAGES.get(data.status_341.air_status)) else None
        ),
    ),
    HoxterHosSensorEntityDescription(
        key="po_stage",
        translation_key="po_stage",
        device_class=SensorDeviceClass.ENUM,
        options=[stage.code for stage in BURN_STAGES.values()],
        value_fn=lambda data: (
            stage.code if (stage := BURN_STAGES.get(data.status_341.air_status)) else None
        ),
    ),
    HoxterHosSensorEntityDescription(
        key="burn_phase",
        translation_key="burn_phase",
        device_class=SensorDeviceClass.ENUM,
        options=[stage.phase for stage in BURN_STAGES.values()],
        value_fn=lambda data: (
            stage.phase if (stage := BURN_STAGES.get(data.status_341.air_status)) else None
        ),
    ),
    HoxterHosSensorEntityDescription(
        key="draught_lever_status",
        translation_key="draught_lever_status",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.status_341.draught_lever_status,
    ),
    HoxterHosSensorEntityDescription(
        key="t_start_timer",
        translation_key="t_start_timer",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        value_fn=lambda data: _minutes_left(t_start_remaining(data.status_341)),
    ),
    HoxterHosSensorEntityDescription(
        key="ignition_remaining",
        translation_key="ignition_remaining",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        value_fn=lambda data: _minutes_left(data.ignition_remaining),
    ),
    HoxterHosSensorEntityDescription(
        key="burn_time_candidate",
        translation_key="burn_time_candidate",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: (
            seconds // 60
            if (seconds := data.status_341.burn_time_candidate) is not None
            else None
        ),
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

    # Retire only this fireplace's old byte 6 sensor, even if it was renamed.
    registry = er.async_get(hass)
    old_id = registry.async_get_entity_id(
        Platform.SENSOR, DOMAIN, f"{coordinator.address}_flap_position_candidate"
    )
    if old_id is not None:
        old_entry = registry.async_get(old_id)
        if old_entry is not None and old_entry.config_entry_id == entry.entry_id:
            registry.async_remove(old_id)

    # Home Assistant retains the previous unit when the native unit changes.
    # Migrate the old seconds default without overriding a user's chosen unit.
    for key in ("burn_time_candidate", "heating_duration", "ignition_remaining"):
        entity_id = registry.async_get_entity_id(
            Platform.SENSOR, DOMAIN, f"{coordinator.address}_{key}"
        )
        if entity_id is None:
            continue
        registered = registry.async_get(entity_id)
        if (
            registered is None
            or registered.config_entry_id != entry.entry_id
            or registered.unit_of_measurement != UnitOfTime.SECONDS
        ):
            continue
        options = registered.options.get(Platform.SENSOR, {})
        if CONF_UNIT_OF_MEASUREMENT not in options:
            registry.async_update_entity_options(
                entity_id,
                Platform.SENSOR,
                {**options, CONF_UNIT_OF_MEASUREMENT: UnitOfTime.MINUTES},
            )

    sensors = [HoxterHosSensor(coordinator, description) for description in SENSOR_DESCRIPTIONS]
    async_add_entities(
        [*sensors, HoxterHosHeatingDuration(coordinator), HoxterHosOperatingHours(coordinator)]
    )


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


class HoxterHosHeatingDuration(HoxterHosEntity, RestoreSensor):
    """Measure a heating session across reloads and opening the door to refuel."""

    _attr_translation_key = "heating_duration"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_suggested_unit_of_measurement = UnitOfTime.MINUTES
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: HoxterHosCoordinator) -> None:
        """Keep an independent start time for this fireplace."""
        super().__init__(coordinator, "heating_duration")
        self._started_at: datetime | None = None

    async def async_added_to_hass(self) -> None:
        """Recover the start of a session that was active before restart."""
        await super().async_added_to_hass()
        previous = await self.async_get_last_state()
        if previous is not None:
            started_at = previous.attributes.get("started_at")
            if isinstance(started_at, str):
                self._started_at = dt_util.parse_datetime(started_at)
        self._record_sample()

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        """Save the start time with the sensor for Home Assistant to restore."""
        if self._started_at is None:
            return {}
        return {"started_at": self._started_at.isoformat()}

    @callback
    def _handle_coordinator_update(self) -> None:
        """Publish the elapsed time on each device poll."""
        self._record_sample()
        super()._handle_coordinator_update()

    @callback
    def _record_sample(self) -> None:
        """A valid reading at or below 50 °C ends the session."""
        data = self.coordinator.data
        if data is None or not self.coordinator.last_update_success:
            self._attr_native_value = None
            return
        active = data.status_341.heating_active
        if active is None:
            self._attr_native_value = None
            return
        if not active:
            self._started_at = None
            self._attr_native_value = 0
            return
        now = dt_util.utcnow()
        if self._started_at is None or self._started_at.tzinfo is None or self._started_at > now:
            self._started_at = now
        self._attr_native_value = int((now - self._started_at).total_seconds()) // 60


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
