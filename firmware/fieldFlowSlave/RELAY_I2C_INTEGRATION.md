# FieldFlow Slave – I2C Relay Integration

## I2C address allocation

| Device | Address | Purpose |
|---|---:|---|
| OLED settings buttons | `0x20` | P0=UP, P1=DOWN, P2=OK, P3=BACK |
| Relay expansion PCF8574 | `0x21` | P0–P7 = Relay 1–8 |

The relay address defaults to `0x21` when `i2c_address` is omitted. The address can be changed to `0x22`–`0x27` in the manifest if the hardware address selector is configured accordingly. Address `0x20` is explicitly rejected for relay outputs.

I2C bus pins remain SDA=GPIO8 and SCL=GPIO9 at 100 kHz.

## Actuator manifest

The `command` message keeps the existing outer protocol and `actuators` array. A PCF8574-backed actuator uses:

```json
{
  "type": "command",
  "slave_id": 1,
  "actuators": [
    {
      "instance_id": "relay_blower",
      "title": "Blower",
      "channel": 1,
      "backend": "PCF8574",
      "i2c_address": "0x21",
      "pcf_pin": 0,
      "active_level": 0,
      "initial_state": false
    }
  ]
}
```

- `backend`: `PCF8574` selects the I2C output backend. Existing entries without this field remain GPIO-backed.
- `i2c_address`: optional; defaults to `0x21`. Accepts a decimal JSON number (33) or hexadecimal string (`"0x21"`).
- `pcf_pin`: required, zero-based bit index `0`–`7`.
- `channel`: logical relay channel used by `hardware_command`. Keep it consistent between manifest and commands.
- `active_level`: `0` means active LOW; `1` means active HIGH. PCF8574-backed entries default to active LOW; GPIO-backed entries retain the previous default active HIGH.
- `initial_state`: logical initial state; default is OFF.

## Direct hardware command

```json
{
  "type": "hardware_command",
  "slave_id": 1,
  "payload": {
    "module_type": "RELAY_8CH",
    "channel": 1,
    "state": true
  }
}
```

The command channel is the logical `channel` from the actuator manifest, not the PCF pin number. The driver converts logical state to the physical PCF8574 bit using `active_level`.

## Safety and validation behavior

- A message carrying a different `slave_id` is ignored by the firmware.
- Relay output cannot be mapped to button address `0x20`.
- A PCF8574 address must be in `0x20`–`0x27`; relay use of `0x20` is rejected.
- An absent PCF8574, invalid pin, duplicate address/pin mapping, or failed I2C write prevents that relay from being registered.
- Relay commands return failure if the hardware write fails.
- PCF output cache is maintained per I2C address, so updating one relay bit preserves other bits.
- This is an integration driver, not a safety-rated output controller. Use independent interlocks and verify relay polarity with disconnected loads before connecting machinery.

## Bring-up checklist

1. Keep the button PCF8574 connected at `0x20`.
2. Set the relay PCF8574 address selector to `0x21`.
3. Confirm both devices appear in the I2C scan.
4. Send an actuator manifest with one relay and `initial_state: false`.
5. Confirm the relay remains physically OFF.
6. Send `hardware_command` with the same logical channel and `state: true`.
7. Confirm the relay turns ON, then send `state: false`.
8. Repeat for P1–P7 after P0 is verified.
