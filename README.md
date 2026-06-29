# Hoxter HOS / ABRA Home Assistant Integration

Alpha-Version für die Hoxter HOS / ABRA Control Unit, die per Bluetooth als `ABRACU` sichtbar ist.

## Stand dieser Alpha

Diese Integration ist bewusst **read-only**. Sie liest nur die bekannten GATT-Read-Characteristics:

- `34FEB341-C87B-11E8-B568-0800200C9A70`
- `34FEB343-C87B-11E8-B568-0800200C9A70`
- `34FEB344-C87B-11E8-B568-0800200C9A70`
- `34FEB345-C87B-11E8-B568-0800200C9A70`

Die Write-Characteristics werden nicht verwendet:

- `34FEB342-C87B-11E8-B568-0800200C9A70`
- `34FEB346-C87B-11E8-B568-0800200C9A70`
- `34FEB347-C87B-11E8-B568-0800200C9A70`
- `34FEB348-C87B-11E8-B568-0800200C9A70`

## Aktuelle Dekodierung

Aus den ersten Messungen wurde `34FEB341` so beobachtet:

Tür geschlossen:

```text
B4 00 1C 00 00 01 06 00 00 00 00 00 00
```

Tür offen:

```text
B4 00 1C 01 01 01 06 00 00 00 00 00 00
```

Vorläufige Interpretation:

- Byte 0-1 Little Endian: unbekannter Wert, beobachtet `180`
- Byte 2: Umgebungstemperatur-Kandidat, beobachtet `28`
- Byte 3: Tür-offen-Kandidat
- Byte 4: Tür-/Luftstatus-Kandidat
- Byte 5: Status Byte 5
- Byte 6: Status Byte 6

## Installation manuell

1. Ordner `custom_components/hoxter_hos` nach Home Assistant kopieren.
2. Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → `Hoxter HOS / ABRA`.
4. Wenn `ABRACU` per Bluetooth gefunden wird, das Gerät bestätigen.

## Hinweise

- Diese Alpha steuert den Ofen nicht.
- Sie sendet keine BLE-Write-Befehle.
- Die Rohdatensensoren sind standardmäßig deaktiviert, damit die Home-Assistant-Datenbank nicht unnötig wächst. Zum Reverse Engineering können sie gezielt in den Entitätseinstellungen aktiviert werden.
- Standard-Abfrageintervall: 30 Sekunden. Über die Integrationsoptionen einstellbar von 10 bis 300 Sekunden.
