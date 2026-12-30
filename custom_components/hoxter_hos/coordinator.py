"""Data coordinator for the Hoxter HOS A BLE integration."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from bleak import BleakClient
from bleak.exc import BleakError

try:
    from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
except ImportError:  # pragma: no cover - fallback for non-HA test environments
    BleakClientWithServiceCache = None  # type: ignore[assignment]
    establish_connection = None  # type: ignore[assignment]

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DEBUG_CHARACTERISTICS,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DEVICE_INFO_CHARACTERISTICS,
    DOMAIN,
    MANUFACTURER,
    MODEL,
    NAME,
    READ_CHARACTERISTICS,
)
from .ignition import IgnitionMonitor
from .parser import HoxterData, decode_text, parse_hoxter_data

_LOGGER = logging.getLogger(__name__)


class HoxterHosCoordinator(DataUpdateCoordinator[HoxterData]):
    """Coordinator that performs read-only GATT reads from the Hoxter HOS A device."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        *,
        update_interval: timedelta = DEFAULT_UPDATE_INTERVAL,
    ) -> None:
        """Initialize coordinator."""
        self.address: str = config_entry.data[CONF_ADDRESS]
        self.device_name: str = config_entry.data.get(CONF_NAME, NAME)
        self._lock = asyncio.Lock()
        self._ignition_monitor = IgnitionMonitor()

        interval_seconds = config_entry.options.get("scan_interval", DEFAULT_SCAN_INTERVAL)
        update_interval = timedelta(seconds=interval_seconds)

        super().__init__(
            hass,
            _LOGGER,
            name=f"{NAME} {self.address}",
            update_interval=update_interval,
        )

    async def _async_update_data(self) -> HoxterData:
        """Fetch data from the Hoxter HOS A BLE device."""
        async with self._lock:
            data = await self._async_read_device()
            data.ignition_remaining = self._ignition_monitor.update(data.status_341)
            return data

    async def _async_read_device(self) -> HoxterData:
        """Read known GATT characteristics.

        Safety note: this method only uses read_gatt_char on read characteristics.
        It never writes to 34FEB342, 34FEB346, 34FEB347, or 34FEB348.
        """
        ble_device = bluetooth.async_ble_device_from_address(
            self.hass,
            self.address,
            connectable=True,
        )

        if ble_device is None:
            raise UpdateFailed(
                "Hoxter HOS A Bluetooth-Gerät wurde aktuell nicht gefunden. "
                "Prüfe Bluetooth-Reichweite oder aktiven ESPHome Bluetooth Proxy."
            )

        raw_values: dict[str, bytes] = {}
        device_info_values: dict[str, str | None] = {}
        client: BleakClient | Any | None = None

        try:
            if establish_connection is not None and BleakClientWithServiceCache is not None:
                client = await establish_connection(
                    BleakClientWithServiceCache,
                    ble_device,
                    name=self.device_name,
                    timeout=20.0,
                    max_attempts=4,
                )
            else:
                client = BleakClient(ble_device, timeout=20.0)
                await client.connect()

            if not client.is_connected:
                raise UpdateFailed("Bluetooth-Verbindung zu Hoxter HOS A konnte nicht hergestellt werden")

            for key, uuid in DEVICE_INFO_CHARACTERISTICS.items():
                try:
                    value = await client.read_gatt_char(uuid)
                    device_info_values[key] = decode_text(value)
                except (BleakError, asyncio.TimeoutError, OSError) as err:
                    _LOGGER.debug("Device Information %s could not be read: %s", key, err)
                    device_info_values[key] = None

            debug = _LOGGER.isEnabledFor(logging.DEBUG)
            characteristics = READ_CHARACTERISTICS
            if debug:
                characteristics += DEBUG_CHARACTERISTICS
            for uuid in characteristics:
                try:
                    raw = bytes(await client.read_gatt_char(uuid))
                    raw_values[uuid] = raw
                    if debug:
                        _LOGGER.debug("Read %s: %s", uuid, raw.hex(" ").upper())
                except (BleakError, asyncio.TimeoutError, OSError) as err:
                    _LOGGER.debug("Characteristic %s could not be read: %s", uuid, err)

        except (BleakError, asyncio.TimeoutError, OSError) as err:
            raise UpdateFailed(f"Fehler beim Lesen des Hoxter HOS A BLE-Geräts: {err}") from err
        finally:
            if client is not None:
                try:
                    if client.is_connected:
                        await client.disconnect()
                except (BleakError, asyncio.TimeoutError, OSError) as err:
                    _LOGGER.debug("Error while disconnecting from Hoxter HOS A: %s", err)

        data = parse_hoxter_data(
            address=self.address,
            name=self.device_name,
            raw_values=raw_values,
            device_info_values=device_info_values,
        )
        _LOGGER.debug(
            "Decoded 34FEB341: t_start=%s, firebox_temperature=%s, door_open=%s, "
            "air_status=%s, burn_time_candidate=%s",
            data.status_341.t_start,
            data.status_341.firebox_temperature,
            data.status_341.door_open,
            data.status_341.air_status,
            data.status_341.burn_time_candidate,
        )
        return data

    @property
    def device_info_dict(self) -> dict[str, Any]:
        """Return basic HA DeviceInfo fields as a plain dict."""
        data = self.data
        if data is None:
            return {
                "identifiers": {(DOMAIN, self.address)},
                "name": self.device_name,
                "manufacturer": MANUFACTURER,
                "model": MODEL,
            }

        device_info = data.device_info
        serial = device_info.serial_number or self.address

        return {
            "identifiers": {(DOMAIN, serial)},
            "connections": {("bluetooth", self.address)},
            "name": self.device_name,
            "manufacturer": MANUFACTURER,
            "model": MODEL,
            "sw_version": device_info.software_revision or device_info.firmware_revision,
            "hw_version": device_info.hardware_revision,
        }
