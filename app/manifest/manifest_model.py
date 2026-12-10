"""FieldFlow runtime manifest model.

The catalog is the source of truth for sensor metadata. This module converts
Deployment Builder rows into the JSON contract consumed by the Slave firmware.\nSensor acquisition intervals are owned by individual firmware drivers, not Deployment.

Canonical resource shape:
    "resources": {
        "trigger": {"port": "NIO1"},
        "echo": {"port": "NIO2"}
    }

For backward compatibility, the first configured resource is also copied to
instance-level ``port`` and ``gpio`` is resolved by the firmware parser.
Sensor parameters are kept under ``parameters`` and mirrored to the instance
root for compatibility with existing firmware drivers that still read
config["address"], config["timeout_us"], etc. New drivers should prefer the
``parameters`` object.
"""

from copy import deepcopy

from app.drivers.catalog import (
    INTERFACE_PORTS,
    get_driver,
    get_parameters,
    get_resources,
    supported_sensor_types,
)


INTERFACES = ["ANALOG", "DIGITAL", "I2C", "UART", "RS485"]
ANALOG_PORTS = list(INTERFACE_PORTS.get("ANALOG", []))
DIGITAL_PORTS = list(INTERFACE_PORTS.get("DIGITAL", []))

# Logical bus aliases accepted by the current Slave port resolver.
BUS_PORTS = {
    "I2C": "I2C_SDA",
    "UART": "UART",
    "RS485": "RS485",
}

FIRMWARE_PORT = {
    "I2C": "I2C_SDA",
    "UART": "UART",
    "RS485": "RS485",
}

SUPPORTED_SENSOR_TYPES = supported_sensor_types()
SUPPORTED_PORTS = sorted(set(
    ANALOG_PORTS + DIGITAL_PORTS +
    ["I2C", "I2C_SDA", "I2C_SCL", "UART", "UART_RX", "UART_TX", "RS485"]
))


def default_interface(sensor_type):
    """Return the interface declared by the driver catalog."""
    definition = get_driver(sensor_type)
    if definition:
        return str(definition.get("interface", "DIGITAL")).upper()
    return "DIGITAL"


def resolve_port(interface, selected_port=""):
    """Resolve a logical interface to the port token expected by firmware."""
    interface = str(interface or "DIGITAL").strip().upper()
    selected = str(selected_port or "").strip().upper()
    if interface in BUS_PORTS:
        return BUS_PORTS[interface]
    return selected


def _normalize_parameter_value(value, parameter):
    """Convert a UI value according to catalog parameter metadata."""
    data_type = str(parameter.get("type", "string")).lower()
    if data_type in ("integer", "int"):
        if isinstance(value, str):
            value = int(value, 0) if value.strip().lower().startswith("0x") else int(value)
        else:
            value = int(value)
    elif data_type in ("float", "number"):
        value = float(value)
    elif data_type in ("boolean", "bool"):
        if isinstance(value, str):
            value = value.strip().lower() in ("1", "true", "yes", "on")
        else:
            value = bool(value)
    else:
        value = str(value)
    return value


def _normalize_resource(resource_value):
    """Accept a port string or a resource dictionary from Deployment UI."""
    if isinstance(resource_value, str):
        return {"port": resource_value.strip().upper()}
    if isinstance(resource_value, dict):
        result = deepcopy(resource_value)
        if "port" in result:
            result["port"] = str(result["port"]).strip().upper()
        return result
    raise ValueError("Setiap resource harus berupa nama port atau object resource.")


def make_sensor_manifest(slave_id, version, instances):
    """Build canonical runtime_manifest JSON from Deployment instance rows."""
    clean = []
    for index, item in enumerate(instances):
        sensor_type = str(item.get("sensor_type", "")).strip().upper()
        definition = get_driver(sensor_type)
        if definition is None:
            raise ValueError(f"Sensor type tidak ditemukan di catalog: {sensor_type}")

        interface = str(
            item.get("interface") or definition.get("interface") or "DIGITAL"
        ).strip().upper()
        if interface not in INTERFACES:
            raise ValueError(f"Interface tidak dikenal untuk {sensor_type}: {interface}")

        instance_id = str(item.get("instance_id", "")).strip()

        output = {
            "instance_id": instance_id,
            "sensor_type": sensor_type,
            "interface": interface,
        }

        # Build resources from catalog metadata, preserving catalog role names.
        resource_definitions = get_resources(sensor_type)
        incoming_resources = item.get("resources") or {}
        if not isinstance(incoming_resources, dict):
            raise ValueError(f"instances[{index}].resources harus berupa object")
        selected_port = str(item.get("port", "")).strip().upper()
        # Backward compatibility: old Deployment rows supplied one port only.
        # Map that port automatically when the catalog defines exactly one
        # required resource (e.g. DHT11, DHT22, MQ_ANALOG, PIR, YFS201).
        if not incoming_resources and len(resource_definitions) == 1 and selected_port:
            only_resource = resource_definitions[0]
            if only_resource.get("required", True):
                incoming_resources = {
                    str(only_resource.get("name", "")): selected_port
                }

        normalized_resources = {}
        for resource_definition in resource_definitions:
            role = str(resource_definition.get("name", "")).strip()
            if not role:
                continue
            value = incoming_resources.get(role)
            if value in (None, ""):
                if resource_definition.get("required", True):
                    # Keep the missing role absent; validator will explain it.
                    continue
                else:
                    continue
            normalized_resources[role] = _normalize_resource(value)

        # Preserve explicitly supplied extra resource entries so validation can
        # report unknown roles instead of silently discarding user configuration.
        known_roles = {str(r.get("name", "")).strip() for r in resource_definitions}
        for role, value in incoming_resources.items():
            if role not in known_roles:
                normalized_resources[str(role)] = _normalize_resource(value)

        if normalized_resources:
            output["resources"] = normalized_resources

        if normalized_resources:
            first_resource = next(iter(normalized_resources.values()))
            selected_port = str(first_resource.get("port", selected_port)).strip().upper()

        # I2C/UART/RS485 are represented by logical bus tokens. Firmware may
        # resolve a representative GPIO while the driver uses the shared bus.
        port = resolve_port(interface, selected_port)
        if not port:
            # For resource-based sensors, the first configured resource is the
            # primary compatibility port. For bus sensors use the bus alias.
            raise ValueError(f"Port utama belum dipilih untuk instance {instance_id or index}")
        output["port"] = port

        # Apply catalog defaults, then override them with Deployment values.
        supplied_parameters = item.get("parameters") or {}
        if not isinstance(supplied_parameters, dict):
            raise ValueError(f"instances[{index}].parameters harus berupa object")
        parameters = {}
        for parameter in get_parameters(sensor_type):
            name = str(parameter.get("name", "")).strip()
            if not name:
                continue
            if name in supplied_parameters:
                raw_value = supplied_parameters[name]
            elif "default" in parameter:
                raw_value = parameter.get("default")
            else:
                continue
            if raw_value is None:
                continue
            parameters[name] = _normalize_parameter_value(raw_value, parameter)

        # Retain explicitly supplied parameters not yet described by catalog;
        # validator can flag unsupported keys if desired by future policy.
        for name, value in supplied_parameters.items():
            if name not in parameters:
                parameters[str(name)] = value

        # Address is also accepted from the older Deployment table API.
        if "address" in item and "address" not in parameters:
            parameters["address"] = int(item["address"])

        if parameters:
            output["parameters"] = parameters
            # Compatibility bridge for current firmware drivers that read
            # configuration fields directly from the instance root.
            for name, value in parameters.items():
                output[name] = value

        clean.append(output)

    return {
        "type": "runtime_manifest",
        "slave_id": int(slave_id),
        "version": int(version),
        "instances": clean,
    }


def validate_sensor_manifest(message):
    """Validate structure, catalog roles, port choices, and pin conflicts."""
    errors = []
    if not isinstance(message, dict):
        return ["Manifest harus berupa object JSON"]
    if message.get("type") != "runtime_manifest":
        errors.append("type harus runtime_manifest")

    try:
        slave_id = int(message.get("slave_id", 0))
        if not 1 <= slave_id <= 255:
            errors.append("slave_id harus berada pada rentang 1..255")
    except (TypeError, ValueError):
        errors.append("slave_id harus berupa integer")

    try:
        version = int(message.get("version", 0))
        if version < 1:
            errors.append("version minimal 1")
    except (TypeError, ValueError):
        errors.append("version harus berupa integer")

    instances = message.get("instances")
    if not isinstance(instances, list):
        errors.append("instances harus berupa array")
        return errors

    seen_ids = set()
    claimed_physical_ports = {}
    shared_bus_addresses = {}

    for index, item in enumerate(instances):
        prefix = f"instances[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} harus berupa object")
            continue

        for key in ("instance_id", "sensor_type", "port"):
            if key not in item:
                errors.append(f"{prefix} kurang field {key}")

        instance_id = str(item.get("instance_id", "")).strip()
        if not instance_id:
            errors.append(f"{prefix}.instance_id wajib diisi")
        elif instance_id in seen_ids:
            errors.append(f"instance_id duplikat: {instance_id}")
        seen_ids.add(instance_id)

        sensor_type = str(item.get("sensor_type", "")).strip().upper()
        definition = get_driver(sensor_type)
        if definition is None:
            errors.append(f"{prefix}.sensor_type tidak ditemukan di catalog: {sensor_type}")
            continue

        expected_interface = str(definition.get("interface", "DIGITAL")).upper()
        interface = str(item.get("interface") or expected_interface).upper()
        if interface not in INTERFACES:
            errors.append(f"{prefix}.interface tidak dikenal: {interface}")
        elif interface != expected_interface:
            errors.append(
                f"{prefix}.interface {interface} tidak sesuai catalog {sensor_type} ({expected_interface})"
            )

        resources = item.get("resources", {})
        if not isinstance(resources, dict):
            errors.append(f"{prefix}.resources harus berupa object")
            resources = {}

        resource_definitions = get_resources(sensor_type)
        expected_roles = {str(r.get("name", "")).strip(): r for r in resource_definitions}

        for role, resource_definition in expected_roles.items():
            value = resources.get(role)
            if value is None:
                if resource_definition.get("required", True):
                    errors.append(f"{prefix}.resources.{role} wajib dikonfigurasi")
                continue
            if not isinstance(value, dict):
                errors.append(f"{prefix}.resources.{role} harus berupa object")
                continue
            port = str(value.get("port", "")).strip().upper()
            resource_interface = str(resource_definition.get("interface", interface)).upper()
            allowed_ports = list(INTERFACE_PORTS.get(resource_interface, []))
            if not port:
                errors.append(f"{prefix}.resources.{role}.port wajib diisi")
                continue
            if allowed_ports and port not in allowed_ports:
                errors.append(
                    f"{prefix}.resources.{role}: port tidak dikenal '{port}' atau tidak valid untuk {resource_interface}"
                )
            if not allowed_ports and resource_interface in ("I2C", "UART", "RS485"):
                # Shared bus resources are not assigned per-pin in this model.
                pass
            elif port in claimed_physical_ports:
                previous = claimed_physical_ports[port]
                errors.append(
                    f"Konflik port {port}: {previous} dan {instance_id}.{role}"
                )
            else:
                claimed_physical_ports[port] = f"{instance_id}.{role}"

        unknown_roles = set(resources) - set(expected_roles)
        for role in sorted(unknown_roles):
            errors.append(f"{prefix}.resources memiliki role tidak dikenal: {role}")

        # For sensors without named resources, validate the primary interface port.
        port = str(item.get("port", "")).strip().upper()
        if not expected_roles:
            if interface == "ANALOG" and port not in ANALOG_PORTS:
                errors.append(f"{prefix}.port harus salah satu dari {ANALOG_PORTS}")
            elif interface == "DIGITAL" and port not in DIGITAL_PORTS:
                errors.append(f"{prefix}.port harus salah satu dari {DIGITAL_PORTS}")
            elif interface == "I2C" and port not in ("I2C", "I2C_SDA"):
                errors.append(f"{prefix}.port harus I2C atau I2C_SDA")
            elif interface == "UART" and port not in ("UART", "UART_RX"):
                errors.append(f"{prefix}.port harus UART atau UART_RX")
            elif interface == "RS485" and port not in ("RS485", "RS485_RX"):
                errors.append(f"{prefix}.port harus RS485 atau RS485_RX")
            if interface in ("ANALOG", "DIGITAL") and port:
                if port in claimed_physical_ports:
                    errors.append(f"Konflik port {port}: {claimed_physical_ports[port]} dan {instance_id}")
                else:
                    claimed_physical_ports[port] = instance_id

        parameters = item.get("parameters", {})
        if not isinstance(parameters, dict):
            errors.append(f"{prefix}.parameters harus berupa object")
            parameters = {}

        parameter_definitions = {
            str(p.get("name", "")).strip(): p
            for p in get_parameters(sensor_type)
            if str(p.get("name", "")).strip()
        }
        for name, parameter_definition in parameter_definitions.items():
            if name not in parameters:
                # Older manifests may carry root-level parameter fields.
                if name not in item:
                    continue
                value = item.get(name)
            else:
                value = parameters[name]
            try:
                normalized = _normalize_parameter_value(value, parameter_definition)
                if "min" in parameter_definition and normalized < parameter_definition["min"]:
                    errors.append(f"{prefix}.parameters.{name} di bawah batas minimum {parameter_definition['min']}")
                if "max" in parameter_definition and normalized > parameter_definition["max"]:
                    errors.append(f"{prefix}.parameters.{name} melebihi batas maksimum {parameter_definition['max']}")
            except (TypeError, ValueError):
                errors.append(f"{prefix}.parameters.{name} tidak valid")

        if interface == "I2C":
            address = parameters.get("address", item.get("address"))
            if address is not None:
                try:
                    address = int(address)
                    if not 0x03 <= address <= 0x77:
                        errors.append(f"{prefix}.parameters.address harus 3..119")
                    else:
                        address_key = ("I2C", address)
                        if address_key in shared_bus_addresses:
                            errors.append(
                                f"Konflik alamat I2C 0x{address:02X}: "
                                f"{shared_bus_addresses[address_key]} dan {instance_id}"
                            )
                        else:
                            shared_bus_addresses[address_key] = instance_id
                except (TypeError, ValueError):
                    errors.append(f"{prefix}.parameters.address tidak valid")

    return errors
