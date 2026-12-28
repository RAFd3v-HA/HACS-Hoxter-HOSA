"""Parser for Hoxter HOS A BLE payloads.

This parser is intentionally conservative. It currently targets Hoxter HOS A /
Modul A (Abbrandsteuerung) only. Modul W/Kesselkreis values are not
implemented because this installation does not include Modul W.

No write commands are implemented.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .const import (
    CHAR_INFO_345,
    CHAR_STATUS_341,
    CHAR_STATUS_343,
    CHAR_STATUS_344,
    HEATING_THRESHOLD_C,
)


def bytes_to_hex(data: bytes | bytearray | None) -> str | None:
    """Return a stable HEX string for diagnostics."""
    if data is None:
        return None
    return " ".join(f"{byte:02X}" for byte in data)


def decode_text(data: bytes | bytearray | None) -> str | None:
    """Decode UTF-8-like fields used by Device Information."""
    if not data:
        return None
    text = bytes(data).decode("utf-8", errors="replace").strip("\x00\r\n\t ")
    return text or None


@dataclass(slots=True)
class HoxterStatus341:
    """Decoded candidate values from characteristic 34FEB341."""

    raw: bytes = b""
    raw_hex: str | None = None
    t_start: int | None = None
    firebox_temperature: int | None = None
    door_open: bool | None = None
    air_status: int | None = None
    door_air_state_candidate: bool | None = None
    draught_lever_status: int | None = None
    manual_control_active: bool | None = None
    burn_time_candidate: int | None = None
    payload_length: int = 0

    @property
    def heating_active(self) -> bool | None:
        """Use the same temperature threshold for the display and session timer."""
        if self.firebox_temperature is None or self.firebox_temperature == 0xFFFF:
            return None
        return self.firebox_temperature > HEATING_THRESHOLD_C


@dataclass(slots=True)
class HoxterDeviceInformation:
    """Device information read from the standard BLE DIS service."""

    manufacturer: str | None = None
    model: str | None = None
    serial_number: str | None = None
    hardware_revision: str | None = None
    firmware_revision: str | None = None
    software_revision: str | None = None


@dataclass(slots=True)
class HoxterData:
    """All currently known Hoxter HOS A Modul A data."""

    address: str
    name: str
    status_341: HoxterStatus341 = field(default_factory=HoxterStatus341)
    raw_343_hex: str | None = None
    raw_344_hex: str | None = None
    raw_345_hex: str | None = None
    info_345_text_candidate: str | None = None
    device_info: HoxterDeviceInformation = field(default_factory=HoxterDeviceInformation)
    ignition_remaining: int | None = None

    @property
    def incorrect_ignition(self) -> bool | None:
        """Derive the problem state from the same observation as the countdown."""
        if self.ignition_remaining is None:
            return None
        return self.ignition_remaining > 0


def parse_341(payload: bytes | bytearray | None) -> HoxterStatus341:
    """Parse characteristic 34FEB341.

    Observed examples:
      - closed, initial: B4 00 1C 00 00 01 06 00 00 00 00 00 00
      - door open:       B4 00 1C 01 01 01 06 00 00 00 00 00 00
      - closed later:    B4 00 1B 00 02 01 06 00 00 00 00 03 47
      - lever raw 0:     B4 00 1B 00 02 00 06 00 00 00 00 04 78
      - hot, at 326 °C:  B4 01 46 00 04 01 06 00 00 00 00 07 1B

    Current cautious HOS A mapping:
      - byte 0: T-START setpoint, observed 180 °C
      - bytes 1..2 big-endian: firebox temperature, cross-checked at 326 °C
      - byte 3: door open, observed 0/1
      - byte 4: air/burn operating status byte, observed 0 through 6
      - byte 5: raw status, also observed to change at the 15-minute ignition deadline
      - byte 6: unknown, retained in raw diagnostics
      - bytes 11..12 big-endian: burn-time/status seconds counter candidate
    """
    data = bytes(payload or b"")
    parsed = HoxterStatus341(raw=data, raw_hex=bytes_to_hex(data), payload_length=len(data))

    if data:
        parsed.t_start = data[0]
    if len(data) >= 3 and data[1:3] != b"\xff\xff":
        parsed.firebox_temperature = int.from_bytes(data[1:3], "big", signed=False)
    if len(data) >= 4 and data[3] in (0, 1):
        parsed.door_open = data[3] == 1
    if len(data) >= 5:
        parsed.air_status = data[4]
        parsed.door_air_state_candidate = data[4] != 0
    if len(data) >= 6:
        parsed.draught_lever_status = data[5]
        if parsed.draught_lever_status == 1:
            parsed.manual_control_active = False
    if len(data) >= 13:
        parsed.burn_time_candidate = int.from_bytes(data[11:13], "big", signed=False)

    return parsed


def parse_hoxter_data(
    *,
    address: str,
    name: str,
    raw_values: dict[str, bytes],
    device_info_values: dict[str, str | None],
) -> HoxterData:
    """Build a HoxterData object from raw BLE read values."""
    info_345 = raw_values.get(CHAR_INFO_345)

    return HoxterData(
        address=address,
        name=name,
        status_341=parse_341(raw_values.get(CHAR_STATUS_341)),
        raw_343_hex=bytes_to_hex(raw_values.get(CHAR_STATUS_343)),
        raw_344_hex=bytes_to_hex(raw_values.get(CHAR_STATUS_344)),
        raw_345_hex=bytes_to_hex(info_345),
        info_345_text_candidate=decode_text(info_345),
        device_info=HoxterDeviceInformation(
            manufacturer=device_info_values.get("manufacturer"),
            model=device_info_values.get("model"),
            serial_number=device_info_values.get("serial_number"),
            hardware_revision=device_info_values.get("hardware_revision"),
            firmware_revision=device_info_values.get("firmware_revision"),
            software_revision=device_info_values.get("software_revision"),
        ),
    )
