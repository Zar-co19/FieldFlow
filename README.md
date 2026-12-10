# FieldFlow Desktop v0.1

Modular Python/PySide6 desktop starter based on the supplied FieldFlow dashboard mockup. Includes a newline-delimited JSON TCP listener and initial message handling compatible with the inspected `fieldFlowSlave-08102026(1).zip` source.

## Requirements
- Python 3.10+
- PySide6 6.7+

## Run on Windows
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

## First hardware test
1. Put the PC and slave on the same Ethernet network.
2. Set the PC Ethernet IPv4 address to `192.168.88.254/24` (or update the slave's `EDGE_SERVER_IP` in `fieldflow_tcp_bus.cpp` to match the PC).
3. Allow inbound TCP port `5000` through Windows Firewall on the trusted/private network.
4. Run this app and click **Start TCP**.
5. Boot the slave. Its source currently connects to `192.168.88.254:5000`, sends newline-delimited JSON `hello`, then `heartbeat` every 5 seconds. Sensor samples arrive as `etl_data`.
6. Confirm a device appears in Devices and data appears in Variables.
7. To test manifest, open Deployment, choose the connected slave, edit/add the manifest rows, then click **Send Sensor Manifest**. The firmware replies with `runtime_manifest_ack`.

## Protocol verified in firmware source
- TCP client on slave -> PC TCP listener, port 5000
- One JSON object per line; the slave reads until LF and ignores CR
- Slave -> PC: `hello`, `heartbeat`, `etl_data`
- PC -> slave: `runtime_manifest` with `version` and `instances` (`instance_id`, `sensor_type`, `port`, `sample_ms`); `command` with `actuators`; `hardware_command` for `RELAY_8CH`
- Slave -> PC after manifest/command: `runtime_manifest_ack`; after supported relay channel command: `relay_ack`

Important firmware constraints found in this source:
- `slave_id` is currently hardcoded to 1 in several outgoing messages/ACKs.
- Sensor ports must use the names in `fieldflow_port_map.cpp`, such as `AI1`, `AI2`, `NIO1`, `NIO2`, `I2C_SCL`, `I2C_SDA`, `UART_RX`, `UART_TX`. The port resolver does not accept arbitrary labels like `A34` or `D4` in this ZIP.
- Supported sensor drivers in this source include DHT11 and MQ_ANALOG; check `fieldflow_driver_factory.cpp` for exact names.
- `command` manifest schema and `hardware_command` are separate firmware paths. This app sends only user-entered payloads; it does not assume every actuator type is supported.
- This is an initial integration test, not a safety-rated industrial controller. Do not connect real hazardous machinery without independent safeguards.

## Structure
- `app/ui/`: main window, reusable components, and pages
- `app/communication/`: TCP server and protocol message handling
- `app/runtime/`: device registry and variable registry
- `app/manifest/`: manifest model and sender
- `app/config/`: local defaults
- `tests/`: protocol tests


## PLC / I/O Engineering (initial implementation)
- New **PLC / I/O** page provides PCF8574 absolute output mapping and a Structured Text editor.
- FieldFlow address form: `%Q.0x21.0` through `%Q.0x21.7`; input syntax `%I.0x20.0` is parsed for future/input process-image integration.
- Deploy I/O Map sends a `command` actuator manifest to the selected logical Slave ID.
- ST subset supports BOOL declarations, direct `%Q` assignments, `IF/THEN/ELSE/END_IF`, `AND`, `OR`, `NOT`, and comparisons. Runtime scan target is 50 ms; this is a soft-real-time desktop runtime, not a safety PLC.
- This is a deliberately scoped IEC 61131-3 subset, not yet a complete IEC compiler or PLCopen implementation.


### ST variable binding and input events
ETL variable `temp_1.temperature` is exposed to ST as `temp_1_temperature`. The PLC page also accepts incoming `io_data` messages containing `address` and `value`, e.g. `%I.0x20.2`; the current Slave firmware does not yet publish the OLED button state in this format, so button-trigger execution requires the next firmware integration step.

## Architecture baseline (December 2026)

The selected FieldFlow architecture is:

1. **Profile-based hardware discovery** on each Slave.
2. **Desktop/Edge central PLC runtime**; Slaves execute I/O drivers and process-image transport.
3. **ST + LD** as the planned PLC languages, organized by POU.

### Automatic hardware discovery — Phase 1 implementation

- Slave scans the I2C profile range and reserves `0x20` for the OLED/button controller.
- `0x21` is the initial FieldFlow convention for `FF-RELAY-8CH-ACTIVE-LOW`.
- When `0x21` responds, firmware automatically initializes eight relay channels locally; no Desktop actuator manifest is required.
- After TCP HELLO, Slave sends `hardware_inventory` containing the detected module and its channels.
- Desktop stores the inventory and builds a Slave → I2C Bus → PCF8574 → DO0..DO7 tree.
- PLC output commands are permitted only when the selected Slave's latest inventory contains the addressed PCF8574.

**Important identification limit:** PCF8574 does not expose a readable product ID. I2C ACK alone is not proof of device type. Address `0x21` is a FieldFlow installation profile convention. Do not connect an unrelated I2C device at this address and assume it is a relay board.

### PLC project structure foundation

`PLC_Project.json` and `app/plc/project_model.py` establish POU, GVL, DUT and Task metadata. `LDNetwork` currently translates a simple series-contact rung into a Boolean ST assignment. This is a project-model foundation, not yet a graphical Ladder editor or full IEC 61131-3 runtime. The current ST runtime remains a limited subset; timer FBs, multi-POU execution, GVL linking and LD parallel branches are subsequent implementation work.

### Runtime semantics

The target cyclic order is: acquire all Slave input images → snapshot variables → execute scheduled POU instances → commit output image → send output changes to owning Slaves. TCP on a desktop OS is soft real-time; scan interval is a requested cycle, not a hard real-time guarantee. Use 20–50 ms for initial functional commissioning and measure end-to-end latency.
