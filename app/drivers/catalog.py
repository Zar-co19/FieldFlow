"""FieldFlow driver catalog.

Metadata for Deployment Builder. Firmware remains the authority for whether a
sensor_type is executable. Custom definitions in data/sensor_drivers.json are
preserved and override built-in metadata with the same sensor_type.
"""

import json
import sys
from copy import deepcopy
from pathlib import Path


INTERFACE_PORTS = {
    "DIGITAL": [f"NIO{i}" for i in range(1, 9)],
    "ANALOG": [f"AI{i}" for i in range(1, 5)],
    "I2C": [],
    "UART": [],
    "RS485": [],
}


def ports_for_interface(interface):
    return list(INTERFACE_PORTS.get(str(interface or "").strip().upper(), []))


def _resource(name, label=None, interface="DIGITAL", required=True):
    interface = str(interface).upper()
    return {
        "name": name,
        "label": label or name.upper(),
        "interface": interface,
        "required": bool(required),
        "port_options": ports_for_interface(interface),
    }


def _parameter(name, label, data_type="integer", default=None,
               minimum=None, maximum=None, unit="", description=""):
    result = {
        "name": name, "label": label, "type": data_type,
        "default": default, "unit": unit, "description": description,
    }
    if minimum is not None:
        result["min"] = minimum
    if maximum is not None:
        result["max"] = maximum
    return result


def _output(name, data_type, unit="", description=""):
    return {
        "name": name, "data_type": data_type,
        "unit": unit, "description": description,
    }


DEFAULT_DRIVER_CATALOG = {
    "MQ_ANALOG": {
        "sensor_type": "MQ_ANALOG", "display_name": "MQ Analog Gas Sensor",
        "interface": "ANALOG", "resources": [_resource("signal", "Analog Signal", "ANALOG")],
        "parameters": [], "outputs": [_output("raw", "integer", "count")],
    },
    "DHT11": {
        "sensor_type": "DHT11", "display_name": "DHT11 Temperature & Humidity",
        "interface": "DIGITAL", "resources": [_resource("data", "DATA")],
        "parameters": [], "outputs": [
            _output("temperature", "float", "°C"), _output("humidity", "float", "%")],
    },
    "DHT22": {
        "sensor_type": "DHT22", "display_name": "DHT22 Temperature & Humidity",
        "interface": "DIGITAL", "resources": [_resource("data", "DATA")],
        "parameters": [], "outputs": [
            _output("temperature", "float", "°C"), _output("humidity", "float", "%")],
    },
    "HCSR501DRIVER": {
        "sensor_type": "HCSR501DRIVER", "display_name": "PIR Motion Sensor",
        "interface": "DIGITAL", "resources": [_resource("signal", "OUT")],
        "parameters": [_parameter("active_level", "Active Level", "integer", 1, 0, 1)],
        "outputs": [_output("state", "boolean")],
    },
    "YFS201": {
        "sensor_type": "YFS201", "display_name": "YF-S201 Water Flow",
        "interface": "DIGITAL", "resources": [_resource("pulse", "PULSE OUT")],
        "parameters": [], "outputs": [
            _output("flow_rate", "float", "L/min"),
            _output("total_volume", "float", "L"),
            _output("pulse_count", "integer", "pulse")],
    },
    "JSNSR04T": {
        "sensor_type": "JSNSR04T", "display_name": "JSN-SR04T Ultrasonic Distance",
        "interface": "DIGITAL", "resources": [
            _resource("trigger", "TRIGGER", "DIGITAL"),
            _resource("echo", "ECHO", "DIGITAL")],
        "parameters": [_parameter("timeout_us", "Echo Timeout", "integer", 30000, 1000, 100000, "µs")],
        "outputs": [_output("echo_us", "integer", "µs"),
                    _output("valid", "boolean"), _output("status", "string"),
                    _output("distance_cm", "float", "cm"),
                    _output("distance_mm", "float", "mm")],
    },
    "RAIN_3CH": {
        "sensor_type": "RAIN_3CH", "display_name": "Raindrops Sensor 3 Channel",
        "interface": "ANALOG", "resources": [
            _resource("channel1", "CHANNEL 1", "ANALOG"),
            _resource("channel2", "CHANNEL 2", "ANALOG"),
            _resource("channel3", "CHANNEL 3", "ANALOG")],
        "parameters": [], "outputs": [
            _output("channel1_raw", "integer", "count"), _output("channel1_voltage_v", "float", "V"),
            _output("channel2_raw", "integer", "count"), _output("channel2_voltage_v", "float", "V"),
            _output("channel3_raw", "integer", "count"), _output("channel3_voltage_v", "float", "V"),
            _output("valid", "boolean"), _output("status", "string")],
    },
    "PRESSURE_1_2MPA": {
        "sensor_type": "PRESSURE_1_2MPA", "display_name": "Pressure Transducer 1.2 MPa",
        "interface": "ANALOG", "resources": [_resource("signal", "SIGNAL", "ANALOG")],
        "parameters": [
            _parameter("voltage_divider_ratio", "Voltage Divider Ratio", "float", 1.0, 0.1, 10.0),
            _parameter("voltage_min", "Sensor Minimum Voltage", "float", 0.5, 0.0, 5.0, "V"),
            _parameter("voltage_max", "Sensor Maximum Voltage", "float", 4.5, 0.0, 5.0, "V")],
        "outputs": [_output("adc_voltage_v", "float", "V"),
                    _output("sensor_voltage_v", "float", "V"),
                    _output("pressure_mpa", "float", "MPa"),
                    _output("pressure_bar", "float", "bar"),
                    _output("valid", "boolean"), _output("status", "string")],
    },
    "BH1750": {
        "sensor_type": "BH1750", "display_name": "BH1750 Ambient Light",
        "interface": "I2C", "resources": [],
        "parameters": [_parameter("address", "I2C Address", "integer", 35, 0x03, 0x77, "decimal", "35=0x23; 92=0x5C")],
        "outputs": [_output("valid", "boolean"), _output("status", "string"),
                    _output("raw", "integer", "count"), _output("lux", "float", "lx")],
    },
    "HX711": {
        "sensor_type": "HX711", "display_name": "HX711 Load Cell Amplifier",
        "interface": "DIGITAL", "resources": [
            _resource("dout", "DOUT"), _resource("sck", "SCK")],
        "parameters": [_parameter("tare_samples", "Tare Samples", "integer", 10, 1, 100)],
        "outputs": [_output("valid", "boolean"), _output("status", "string"),
                    _output("raw", "integer", "count"), _output("offset", "integer", "count"),
                    _output("net_raw", "integer", "count")],
    },
    "BME280": {
        "sensor_type": "BME280", "display_name": "BME280 Temperature Humidity Pressure",
        "interface": "I2C", "resources": [],
        "parameters": [_parameter("address", "I2C Address", "integer", 118, 0x03, 0x77, "decimal", "118=0x76; 119=0x77")],
        "outputs": [_output("temperature_c", "float", "°C"),
                    _output("humidity_percent", "float", "%"),
                    _output("pressure_hpa", "float", "hPa")],
    },
    "SN04O_NPN": {
        "sensor_type": "SN04O_NPN", "display_name": "SN04O NPN Inductive Proximity",
        "interface": "DIGITAL", "resources": [_resource("signal", "NPN OUT")],
        "parameters": [_parameter("active_level", "Active Level", "integer", 0, 0, 1)],
        "outputs": [_output("detected", "boolean"), _output("state", "integer")],
    },
    "IR_FLAME": {
        "sensor_type": "IR_FLAME", "display_name": "Infrared Flame Sensor",
        "interface": "DIGITAL", "resources": [
            _resource("digital", "DO", "DIGITAL", False),
            _resource("analog", "AO", "ANALOG", False)],
        "parameters": [_parameter("active_level", "Active Level", "integer", 0, 0, 1)],
        "outputs": [_output("detected", "boolean"), _output("analog_raw", "integer", "count")],
    },
    "FLAME_5CH": {
        "sensor_type": "FLAME_5CH", "display_name": "5-Way Flame Sensor",
        "interface": "DIGITAL", "resources": [
            _resource("channel1", "CHANNEL 1"), _resource("channel2", "CHANNEL 2"),
            _resource("channel3", "CHANNEL 3"), _resource("channel4", "CHANNEL 4"),
            _resource("channel5", "CHANNEL 5")],
        "parameters": [_parameter("active_level", "Active Level", "integer", 0, 0, 1)],
        "outputs": [_output(f"channel{i}_detected", "boolean") for i in range(1, 6)],
    },
    "TCS3200": {
        "sensor_type": "TCS3200", "display_name": "TCS3200 Color Sensor",
        "interface": "DIGITAL", "resources": [
            _resource("s0", "S0"), _resource("s1", "S1"),
            _resource("s2", "S2"), _resource("s3", "S3"),
            _resource("out", "OUT")],
        "parameters": [_parameter("frequency_scaling", "Frequency Scaling", "string", "20%"),
                       _parameter("read_timeout_us", "Read Timeout", "integer", 100000, 1000, 1000000, "µs")],
        "outputs": [_output("red", "integer", "count"), _output("green", "integer", "count"),
                    _output("blue", "integer", "count"), _output("clear", "integer", "count"),
                    _output("color", "string")],
    },
}


def _get_data_directory():
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
    return base / "data"


DATA_DIRECTORY = _get_data_directory()
CATALOG_FILE = DATA_DIRECTORY / "sensor_drivers.json"


def _normalize_driver(definition):
    driver = deepcopy(definition)
    driver["sensor_type"] = str(driver.get("sensor_type", "")).strip().upper()
    driver["interface"] = str(driver.get("interface", "DIGITAL")).strip().upper()
    driver["port_options"] = ports_for_interface(driver["interface"])
    resources = driver.get("resources", [])
    if not isinstance(resources, list):
        resources = []
    normalized = []
    for resource in resources:
        if not isinstance(resource, dict):
            continue
        item = deepcopy(resource)
        item["name"] = str(item.get("name", "")).strip()
        item["label"] = str(item.get("label", item["name"])).strip()
        item["interface"] = str(item.get("interface", driver["interface"])).upper()
        item["required"] = bool(item.get("required", True))
        item["port_options"] = ports_for_interface(item["interface"])
        normalized.append(item)
    driver["resources"] = normalized
    if not isinstance(driver.get("parameters", []), list):
        driver["parameters"] = []
    if not isinstance(driver.get("outputs", []), list):
        driver["outputs"] = []
    driver.pop("firmware_supported", None)
    return driver


def _load_catalog():
    catalog = {key: _normalize_driver(value) for key, value in DEFAULT_DRIVER_CATALOG.items()}
    if not CATALOG_FILE.exists():
        return catalog
    try:
        with CATALOG_FILE.open("r", encoding="utf-8") as f:
            saved = json.load(f)
        if not isinstance(saved, list):
            raise ValueError("Isi katalog harus berupa array JSON.")
        for definition in saved:
            if isinstance(definition, dict):
                key = str(definition.get("sensor_type", "")).strip().upper()
                if key:
                    catalog[key] = _normalize_driver(definition)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"[Driver Catalog] Gagal membaca {CATALOG_FILE}: {exc}")
    return catalog


DRIVER_CATALOG = _load_catalog()


def _save_catalog():
    DATA_DIRECTORY.mkdir(parents=True, exist_ok=True)
    custom = [deepcopy(v) for k, v in DRIVER_CATALOG.items() if k not in DEFAULT_DRIVER_CATALOG]
    temp = CATALOG_FILE.with_suffix(".tmp")
    with temp.open("w", encoding="utf-8") as f:
        json.dump(custom, f, ensure_ascii=False, indent=4)
    temp.replace(CATALOG_FILE)


def list_drivers():
    return [deepcopy(v) for v in DRIVER_CATALOG.values()]


def get_driver(sensor_type):
    item = DRIVER_CATALOG.get(str(sensor_type).strip().upper())
    return deepcopy(item) if item is not None else None


def supported_sensor_types():
    return list(DRIVER_CATALOG.keys())


def supported_ports(sensor_type):
    item = get_driver(sensor_type)
    return ports_for_interface(item["interface"]) if item else []


def get_resources(sensor_type):
    item = get_driver(sensor_type)
    return deepcopy(item.get("resources", [])) if item else []


def get_parameters(sensor_type):
    item = get_driver(sensor_type)
    return deepcopy(item.get("parameters", [])) if item else []


def get_outputs(sensor_type):
    item = get_driver(sensor_type)
    return deepcopy(item.get("outputs", [])) if item else []


def get_driver_metadata(sensor_type):
    return get_driver(sensor_type)


def register_driver(definition):
    if not isinstance(definition, dict):
        raise ValueError("Definisi driver harus berupa object.")
    key = str(definition.get("sensor_type", "")).strip().upper()
    if not key or not all(c.isalnum() or c == "_" for c in key):
        raise ValueError("Driver ID wajib diisi dan hanya boleh berisi huruf, angka, underscore.")
    if key in DRIVER_CATALOG:
        raise ValueError(f"Driver {key} sudah terdaftar.")
    interface = str(definition.get("interface", "")).strip().upper()
    if interface not in INTERFACE_PORTS:
        raise ValueError(f"Interface tidak dikenal: {interface}")
    if not isinstance(definition.get("resources", []), list):
        raise ValueError("Resources harus berupa array JSON.")
    if not isinstance(definition.get("parameters", []), list):
        raise ValueError("Parameters harus berupa array JSON.")
    if not isinstance(definition.get("outputs", []), list) or not definition["outputs"]:
        raise ValueError("Driver harus memiliki minimal satu output.")
    DRIVER_CATALOG[key] = _normalize_driver(definition)
    try:
        _save_catalog()
    except OSError:
        DRIVER_CATALOG.pop(key, None)
        raise
    return get_driver(key)
