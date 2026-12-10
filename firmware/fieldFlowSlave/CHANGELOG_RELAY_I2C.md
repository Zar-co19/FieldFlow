# Change Log – Relay I2C backend

This patch adds a PCF8574 output backend to the existing FieldFlow Slave firmware.

- Existing OLED button PCF8574 remains at `0x20`.
- Relay PCF8574 defaults to `0x21`.
- GPIO relay entries remain supported for backward compatibility.
- PCF8574 relay entries use `backend: PCF8574`, `pcf_pin: 0..7`, and optional `i2c_address`.
- `active_level` supports active LOW (`0`) and active HIGH (`1`).
- PCF8574 writes preserve the other output bits using the existing per-address output cache.
- Duplicate logical channels and duplicate PCF address/pin mappings are rejected.
- Relay configuration rejects address `0x20`.
- Firmware ignores deployment messages addressed to a different `slave_id`.
- Manifest and relay ACKs report the configured Slave ID from persistent settings.

See `RELAY_I2C_INTEGRATION.md` for message examples and hardware bring-up instructions.
