"""Hoxter HOS A BLE integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_UNIT_OF_MEASUREMENT, Platform, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .coordinator import HoxterHosCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SWITCH]


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Upgrade the registry once, keeping the IDs and history of retained sensors."""
    if entry.version != 1:
        return False
    if entry.minor_version >= 2:
        return True

    retired = (
        "flap_position_candidate",
        "draught_lever_status",
        "raw_341",
        "raw_343",
        "raw_344",
        "raw_345",
    )
    units = {
        "heating_duration": UnitOfTime.HOURS,
        "burn_time_candidate": UnitOfTime.MINUTES,
        "ignition_remaining": UnitOfTime.MINUTES,
    }
    registry = er.async_get(hass)
    address = entry.data[CONF_ADDRESS]
    for key in (*retired, *units):
        entity_id = registry.async_get_entity_id(Platform.SENSOR, DOMAIN, f"{address}_{key}")
        if entity_id is None:
            continue
        registered = registry.async_get(entity_id)
        if registered is None or registered.config_entry_id != entry.entry_id:
            continue
        if key in retired:
            registry.async_remove(entity_id)
            continue

        options = registered.options.get(Platform.SENSOR, {})
        selected = options.get(CONF_UNIT_OF_MEASUREMENT)
        if key == "heating_duration":
            # Alpha.21 could persist minutes as a sensor option during upgrade.
            if (selected or registered.unit_of_measurement) not in (
                UnitOfTime.SECONDS, UnitOfTime.MINUTES
            ):
                continue
        elif selected is not None or registered.unit_of_measurement != UnitOfTime.SECONDS:
            continue
        registry.async_update_entity_options(
            entity_id, Platform.SENSOR, {**options, CONF_UNIT_OF_MEASUREMENT: units[key]}
        )

    hass.config_entries.async_update_entry(entry, minor_version=2)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Hoxter HOS A from a config entry."""
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    coordinator = HoxterHosCoordinator(hass, entry)

    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)
