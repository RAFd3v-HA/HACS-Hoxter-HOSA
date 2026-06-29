"""Data coordinator for the Hoxter HOS A / ABRA BLE integration."""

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
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DEVICE_INFO_CHARACTERISTICS,
    DOMAIN,
    MANUFACTURER,
    MODEL,
    NAME,
    READ_CHARACTERISTICS,
)
from .parser import HoxterData, bytes_to_hex, decode_text, parse_hoxter_data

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
                    raw = bytes(await client.read_gatt_char(uuid))
                    raw_values[uuid] = raw
                    _LOGGER.debug("Read %s: %s", uuid, bytes_to_hex(raw))
                except (BleakError, asyncio.TimeoutError, OSError) as err:
                    _LOGGER.debug("Characteristic %s could not be read: %s", uuid, err)

        except (BleakError, asyncio.TimeoutError, OSError) as err:
            raise UpdateFailed(f"Fehler beim Lesen des ABRACU BLE-Geräts: {err}") from err
        finally:
            if client is not None:
                try:
                    if client.is_connected:
                        await client.disconnect()
                except (BleakError, asyncio.TimeoutError, OSError) as err:
                    _LOGGER.debug("Error while disconnecting from ABRACU: %s", err)

        rssi: int | None = getattr(ble_device, "rssi", None)
        name = getattr(ble_device, "name", None) or self.device_name

        data = parse_hoxter_data(
            address=self.address,
            name=name,
            rssi=rssi,
            raw_values=raw_values,
            device_info_values=device_info_values,
        )
        _LOGGER.debug(
            "Decoded 34FEB341: t_start=%s, firebox_temperature=%s, door_open=%s, "
            "air_status=%s, draught_lever_status=%s, flap_position_candidate=%s, "
            "burn_time_candidate=%s",
            data.status_341.t_start,
            data.status_341.firebox_temperature,
            data.status_341.door_open,
            data.status_341.air_status,
            data.status_341.draught_lever_status,
            data.status_341.flap_position_candidate,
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
            "name": data.name or self.device_name,
            "manufacturer": device_info.manufacturer or MANUFACTURER,
            "model": device_info.model or MODEL,
            "sw_version": device_info.software_revision or device_info.firmware_revision,
            "hw_version": device_info.hardware_revision,
        }
