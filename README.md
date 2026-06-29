# Hoxter HOS / ABRA Home Assistant Integration

Version: 0.1.0-alpha.2

Read-only BLE/GATT Alpha for Hoxter ABRACU.

Changes in alpha.2:

- Default polling changed from 30 seconds to 10 seconds.
- 34FEB341 parser updated with current reverse-engineering results:
  - byte 2: ambient temperature candidate
  - byte 3: door open candidate
  - byte 4: air/operating status byte
  - byte 5: draught lever / air-flap normal-position candidate
  - byte 11..12: status seconds counter candidate, big-endian
- Raw sensors remain disabled by default.
- Integration remains read-only. No write characteristics are used.

Install:

Copy `custom_components/hoxter_hos` to `/config/custom_components/hoxter_hos` and restart Home Assistant.
