"""Data coordinator for the Hoxter HOS / ABRA BLE integration."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from bleak import BleakClient
from bleak.exc import BleakError

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DEVICE_INFO_CHARACTERISTICS,
    DOMAIN,
    NAME,
    READ_CHARACTERISTICS,
)
from .parser import HoxterData, decode_text, parse_hoxter_data

_LOGGER = logging.getLogger(__name__)


class HoxterHosCoordinator(DataUpdateCoordinator[HoxterData]):
    """Coordinator that performs read-only GATT reads from ABRACU."""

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

        interval_seconds = config_entry.options.get("scan_interval", DEFAULT_SCAN_INTERVAL)
        update_interval = timedelta(seconds=interval_seconds)

        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=f"{NAME} {self.address}",
            update_interval=update_interval,
        )

    async def _async_update_data(self) -> HoxterData:
        """Fetch data from the ABRACU BLE device."""
        async with self._lock:
            return await self._async_read_device()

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
                "ABRACU Bluetooth-Gerät wurde aktuell nicht gefunden. "
                "Prüfe Bluetooth-Reichweite oder ESPHome Bluetooth Proxy."
            )

        raw_values: dict[str, bytes] = {}
        device_info_values: dict[str, str | None] = {}

        try:
            async with BleakClient(ble_device, timeout=20.0) as client:
                if not client.is_connected:
                    raise UpdateFailed("Bluetooth-Verbindung zu ABRACU konnte nicht hergestellt werden")

                for key, uuid in DEVICE_INFO_CHARACTERISTICS.items():
                    try:
                        value = await client.read_gatt_char(uuid)
                        device_info_values[key] = decode_text(value)
                    except (BleakError, asyncio.TimeoutError, OSError) as err:
                        _LOGGER.debug("Device Information %s could not be read: %s", key, err)
                        device_info_values[key] = None

                for uuid in READ_CHARACTERISTICS:
                    try:
                        raw_values[uuid] = bytes(await client.read_gatt_char(uuid))
                    except (BleakError, asyncio.TimeoutError, OSError) as err:
                        _LOGGER.debug("Characteristic %s could not be read: %s", uuid, err)

        except (BleakError, asyncio.TimeoutError, OSError) as err:
            raise UpdateFailed(f"Fehler beim Lesen des ABRACU BLE-Geräts: {err}") from err

        rssi: int | None = getattr(ble_device, "rssi", None)
        name = getattr(ble_device, "name", None) or self.device_name

        return parse_hoxter_data(
            address=self.address,
            name=name,
            rssi=rssi,
            raw_values=raw_values,
            device_info_values=device_info_values,
        )

    @property
    def device_info_dict(self) -> dict[str, Any]:
        """Return basic HA DeviceInfo fields as a plain dict."""
        data = self.data
        if data is None:
            return {
                "identifiers": {(DOMAIN, self.address)},
                "name": self.device_name,
            }

        device_info = data.device_info
        serial = device_info.serial_number or self.address

        return {
            "identifiers": {(DOMAIN, serial)},
            "connections": {("bluetooth", self.address)},
            "name": data.name or self.device_name,
            "manufacturer": device_info.manufacturer or "Hoxter",
            "model": device_info.model or "ABRACU",
            "sw_version": device_info.software_revision or device_info.firmware_revision,
            "hw_version": device_info.hardware_revision,
        }
