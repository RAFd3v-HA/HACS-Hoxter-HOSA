"""Track the HOS A door countdown and the incorrect-ignition warning."""

from __future__ import annotations

from .const import HEATING_THRESHOLD_C
from .parser import HoxterStatus341

T_START_SECONDS = 15 * 60
WARNING_END_SECONDS = T_START_SECONDS + 30 * 60


def t_start_remaining(status: HoxterStatus341) -> int | None:
    """Return seconds left after closing the door, including hot refuelling."""
    # The controller also reports a zero counter while idle or with the door open.
    if status.door_open or status.air_status in (0, 1):
        return 0
    elapsed = status.burn_time_candidate
    if (
        status.door_open is None
        or status.air_status not in (2, 3, 4, 5, 6)
        or elapsed is None
    ):
        return None
    return max(0, T_START_SECONDS - elapsed)


class IgnitionMonitor:
    """Track heating-up temperatures across polls for one controller."""

    def __init__(self) -> None:
        """Start with no observed heating cycle."""
        self._last_seconds = 0
        self._peak_temperature = 0

    def update(self, status: HoxterStatus341) -> int | None:
        """Return warning seconds remaining on the device clock, or zero when idle."""
        if status.door_open or status.air_status in (0, 1, 3, 4, 5, 6):
            self._last_seconds = 0
            self._peak_temperature = 0
            return 0

        elapsed = status.burn_time_candidate
        temperature = status.firebox_temperature
        target = status.t_start
        if (
            status.air_status != 2  # Po 1
            or status.door_open is None
            or elapsed is None
            or temperature is None
            or temperature == 0xFFFF
            or target is None
            or not 80 <= target <= 250
        ):
            return None

        # A door cycle can occur entirely between two Bluetooth polls.
        if elapsed < self._last_seconds:
            self._peak_temperature = 0
        self._last_seconds = elapsed
        self._peak_temperature = max(self._peak_temperature, temperature)
        if elapsed < T_START_SECONDS:
            return 0
        if not HEATING_THRESHOLD_C < self._peak_temperature < target:
            return 0
        return max(0, WARNING_END_SECONDS - elapsed)
