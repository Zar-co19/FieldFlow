# FieldFlow profile-based hardware discovery (Phase 1)

## Current profile
- I2C address `0x20`: reserved for the OLED/button controller; not exposed as general I/O.
- I2C address `0x21`: `FF-RELAY-8CH-ACTIVE-LOW`, channels P0..P7 mapped to DO0..DO7.
- Discovery runs on Slave boot after I2C initialization. Relay driver registration is local to the Slave; Desktop does not deploy an actuator manifest.
- After TCP HELLO, Slave publishes a `hardware_inventory` message. It republishes after reconnect.

## Safety and identification limitation
I2C ACK only proves that a device responds at an address. PCF8574 has no readable product identity. The profile is therefore an explicit FieldFlow convention, not generic silicon identification. A different device at 0x21 could be misclassified.

## Protocol
`hardware_inventory` contains `schema_version`, `slave_id`, `discovery_mode`, and `devices[]`. The Desktop uses it to populate the hardware tree and validate logical I/O references.
