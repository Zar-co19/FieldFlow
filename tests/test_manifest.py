from app.manifest.manifest_model import make_sensor_manifest,validate_sensor_manifest

def test_manifest_valid():
    m=make_sensor_manifest(1,1,[{"instance_id":"gas_1","sensor_type":"MQ_ANALOG","port":"AI1","sample_ms":1000}])
    assert validate_sensor_manifest(m)==[]

def test_invalid_port():
    m=make_sensor_manifest(1,1,[{"instance_id":"gas_1","sensor_type":"MQ_ANALOG","port":"A34","sample_ms":1000}])
    assert any("port tidak dikenal" in e for e in validate_sensor_manifest(m))

def test_device_registry_stores_hardware_inventory():
    from app.runtime.device_registry import DeviceRegistry
    registry = DeviceRegistry()
    peer = "192.168.1.20:50001"
    registry.connected(peer)
    registry.update(peer, {"type":"hello", "slave_id":2, "slave_uid":"SLV-2"})
    inventory = {"type":"hardware_inventory", "slave_id":2, "devices":[{"device_type":"PCF8574", "address":"0x21"}]}
    registry.update(peer, inventory)
    device = registry.get_by_slave_id(2)
    assert device is not None
    assert device.hardware_inventory["devices"][0]["address"] == "0x21"
