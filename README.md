# Hoxter HOS A Home Assistant Integration

Version: `0.1.0-alpha.5`

Read-only BLE/GATT Alpha for Hoxter HOS A Modul A (Abbrandsteuerung).

## Safety scope

This integration is intentionally read-only.

It reads only these GATT characteristics:

- `34FEB341-C87B-11E8-B568-0800200C9A70`
- `34FEB343-C87B-11E8-B568-0800200C9A70`
- `34FEB344-C87B-11E8-B568-0800200C9A70`
- `34FEB345-C87B-11E8-B568-0800200C9A70`

It never writes to:

- `34FEB342-C87B-11E8-B568-0800200C9A70`
- `34FEB346-C87B-11E8-B568-0800200C9A70`
- `34FEB347-C87B-11E8-B568-0800200C9A70`
- `34FEB348-C87B-11E8-B568-0800200C9A70`

## Changes in alpha.5

- Integration renamed to `Hoxter HOS A`.
- Modul W/Kesselkreis entities removed from the intended scope.
- Default polling remains 10 seconds.
- `34FEB341` parser updated with current reverse-engineering results:
  - bytes `0..1`: `T-START`, observed `180 °C`
  - byte `2`: firebox/interior temperature candidate
  - byte `3`: door open
  - byte `4`: air/burn operating status
  - byte `5`: draught lever / air-flap normal-position candidate
  - byte `6`: flap position / phase candidate
  - bytes `11..12`: burn-time/status seconds counter candidate, big-endian
- Uses `bleak_retry_connector` when available for more robust Home Assistant Bluetooth / ESPHome Bluetooth Proxy connections.
- Removed the RSSI / Signal strength entity because it remains unavailable through ESPHome Bluetooth Proxy in this setup.
- Raw sensors remain disabled by default.

## Entities

Main entities:

- `sensor.hoxter_t_start`
- `sensor.hoxter_feuerraumtemperatur`
- `binary_sensor.hoxter_tuer_offen`
- `sensor.hoxter_luftstatus`
- `binary_sensor.hoxter_zuglufthebel_normalstellung_kandidat`
- `sensor.hoxter_klappenposition_kandidat`
- `sensor.hoxter_brennzeit_kandidat`

Diagnostic / disabled by default:

- Software revision
- raw characteristic dumps
- `34FEB345` text candidate

## Requirements

The Hoxter HOS A controller must be reachable through either:

- a local Bluetooth adapter on the Home Assistant host, or
- an ESPHome Bluetooth Proxy with `bluetooth_proxy.active: true`.

Shelly BLU Gateway is not sufficient for this integration because values are read through active BLE GATT reads.

## Installation

Copy `custom_components/hoxter_hos` to:

```text
/config/custom_components/hoxter_hos
```

Restart Home Assistant, then add the integration via:

```text
Settings → Devices & services → Add integration → Hoxter HOS A
```

## Debug logging

```yaml
logger:
  default: warning
  logs:
    custom_components.hoxter_hos: debug
    homeassistant.components.bluetooth: debug
    homeassistant.components.esphome.bluetooth: debug
    bleak_retry_connector: debug
```
