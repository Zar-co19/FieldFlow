#include "fieldflow_hardware_discovery.h"
#include "fieldflow_pcf8574.h"
#include "fieldflow_relay_adapter.h"
#include "fieldflow_settings.h"
#include <ArduinoJson.h>

static bool relayProfileDetected = false;

void fieldflowHardwareDiscoveryBegin()
{
    relayProfileDetected = false;

    // Profile 0x20 is reserved for the OLED/button controller.
    // Profile 0x21 is the FieldFlow 8-channel active-LOW relay expansion.
    if (!fieldflowPcf8574Available(FIELDFLOW_RELAY_PCF_ADDRESS))
    {
        Serial.println("[DISCOVERY] PCF8574 relay profile not found at 0x21");
        return;
    }

    DynamicJsonDocument config(4096);
    JsonArray actuators = config.createNestedArray("actuators");
    for (uint8_t pin = 0; pin < 8; ++pin)
    {
        JsonObject item = actuators.createNestedObject();
        char id[20];
        snprintf(id, sizeof(id), "Relay_%u", pin + 1);
        item["instance_id"] = id;
        item["title"] = id;
        item["channel"] = pin + 1;
        item["backend"] = "PCF8574";
        item["i2c_address"] = "0x21";
        item["pcf_pin"] = pin;
        item["active_level"] = 0;
        item["initial_state"] = false;
    }
    relayRuntimeLoad(actuators);
    relayProfileDetected = relayCount == 8;
    Serial.printf("[DISCOVERY] Profile FF-RELAY-8CH at 0x21: %s\n", relayProfileDetected ? "READY" : "PARTIAL/FAULT");
}

bool fieldflowHardwareDiscoveryBuildInventory(String &json)
{
    FieldFlowSettings &settings = fieldflowSettingsGet();
    DynamicJsonDocument doc(4096);
    doc["type"] = "hardware_inventory";
    doc["schema_version"] = 1;
    doc["slave_id"] = settings.slaveId;
    doc["discovery_mode"] = "profile";
    JsonArray devices = doc.createNestedArray("devices");

    if (fieldflowPcf8574Available(FIELDFLOW_RELAY_PCF_ADDRESS))
    {
        JsonObject module = devices.createNestedObject();
        module["device_id"] = "pcf8574_0x21";
        module["device_type"] = "PCF8574";
        module["profile"] = "FF-RELAY-8CH-ACTIVE-LOW";
        module["interface"] = "I2C";
        module["address"] = "0x21";
        module["status"] = relayProfileDetected ? "READY" : "DETECTED_DRIVER_FAULT";
        JsonArray channels = module.createNestedArray("channels");
        for (uint8_t pin = 0; pin < 8; ++pin)
        {
            JsonObject ch = channels.createNestedObject();
            ch["name"] = String("DO") + String(pin);
            ch["direction"] = "OUTPUT";
            ch["absolute_address"] = String("%Q.0x21.") + String(pin);
            ch["status"] = relayProfileDetected ? "Available" : "Fault";
        }
    }

    // Native I/O and additional module profiles can be appended here
    // when their pin capability table is finalized.
    serializeJson(doc, json);
    return true;
}
