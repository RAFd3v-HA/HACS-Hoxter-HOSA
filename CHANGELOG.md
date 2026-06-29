# Changelog

## 0.1.0-alpha.6

- Renamed all user-facing labels to `Hoxter HOS A`.
- Device name and model shown in Home Assistant are now `Hoxter HOS A` / `HOS A`.
- Automatic Bluetooth discovery remains active.
- No BLE write operations added.


## 0.1.0-alpha.5

- Removed the RSSI / Signal strength sensor because it is unavailable through the ESPHome Bluetooth Proxy setup.
- Kept automatic Bluetooth discovery, 10s polling, and read-only BLE behavior.


## 0.1.0-alpha.4

- Fixed BLE connection setup error: `the first argument must be callable`.
- Kept automatic Bluetooth discovery while hiding technical controller names from the Home Assistant UI.
- Keeps 10s polling and read-only behavior.

## 0.1.0-alpha.3

- HOS A focused entity names, no Modul W entities.