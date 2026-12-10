#include "fieldflow_relay_adapter.h"

#include "fieldflow_logger.h"
#include "fieldflow_driver_factory.h"
#include "fieldflow_port_map.h"
#include "fieldflow_pcf8574.h"
#include "fieldflow_buttons.h"  // reserves PCF8574 address 0x20 for OLED buttons

#include <stdlib.h>
#include <strings.h>

RelayRuntime relayRegistry[MAX_RUNTIME_RELAYS];
uint8_t relayCount = 0;

// -------------------------------------------------
// JSON helpers
// -------------------------------------------------

static bool isPcfBackend(JsonObject item)
{
    const char *backend = item["backend"] | "";
    const char *outputType = item["output_type"] | "";
    const char *driver = item["driver"] | "";

    return strcasecmp(backend, "PCF8574") == 0 ||
           strcasecmp(backend, "I2C") == 0 ||
           strcasecmp(outputType, "PCF8574") == 0 ||
           strcasecmp(driver, "PCF8574") == 0;
}

static bool parseI2cAddress(JsonVariantConst value, uint8_t &address)
{
    if (value.is<uint8_t>() || value.is<int>() || value.is<unsigned int>())
    {
        const long parsed = value.as<long>();
        if (parsed < PCF8574_MIN_ADDRESS || parsed > PCF8574_MAX_ADDRESS)
            return false;
        address = static_cast<uint8_t>(parsed);
        return true;
    }

    if (value.is<const char *>())
    {
        const char *raw = value.as<const char *>();
        if (raw == nullptr || raw[0] == '\0')
            return false;

        char *end = nullptr;
        const unsigned long parsed = strtoul(raw, &end, 0);
        if (end == raw || *end != '\0' ||
            parsed < PCF8574_MIN_ADDRESS ||
            parsed > PCF8574_MAX_ADDRESS)
            return false;

        address = static_cast<uint8_t>(parsed);
        return true;
    }

    return false;
}

static bool writeRelayHardware(RelayRuntime &relay, bool logicalState)
{
    const bool physicalLevel = relay.activeHigh ? logicalState : !logicalState;
    bool success = false;

    if (relay.backend == RELAY_BACKEND_PCF8574)
    {
        success = fieldflowPcf8574Write(
            relay.i2cAddress,
            relay.pcfPin,
            physicalLevel
        );
    }
    else
    {
        if (relay.gpio == 255)
            return false;

        digitalWrite(relay.gpio, physicalLevel ? HIGH : LOW);
        success = true;
    }

    if (success)
        relay.state = logicalState;

    return success;
}

// -------------------------------------------------
// CLEAR REGISTRY
// -------------------------------------------------

void relayRuntimeClear()
{
    // Drive every configured output to its logical OFF state before
    // discarding the registry. Failed I2C writes are reported.
    for (uint8_t i = 0; i < relayCount; ++i)
    {
        RelayRuntime &relay = relayRegistry[i];
        if (!writeRelayHardware(relay, false))
        {
            Serial.printf(
                "[RELAY] Failed to switch OFF while clearing: %s\n",
                relay.instanceId.c_str()
            );
        }
    }

    relayCount = 0;
    fieldflowLogInfo("Relay registry cleared");
}

// -------------------------------------------------
// LOAD MANIFEST
//
// GPIO legacy format:
// {
//   "instance_id":"relay_gpio_1", "channel":0,
//   "port":"NIO1", "active_level":1
// }
//
// PCF8574 format:
// {
//   "instance_id":"relay_i2c_1", "channel":1,
//   "backend":"PCF8574", "i2c_address":"0x21",
//   "pcf_pin":0, "active_level":0, "initial_state":false
// }
//
// active_level: 1 = active HIGH, 0 = active LOW.
// For I2C relay modules the safe default is active LOW.
// -------------------------------------------------

void relayRuntimeLoad(JsonArray actuatorArray)
{
    Serial.printf(
        "[RELAY] Loading actuator manifest: %u entries\n",
        static_cast<unsigned>(actuatorArray.size())
    );

    relayRuntimeClear();

    for (JsonObject item : actuatorArray)
    {
        if (relayCount >= MAX_RUNTIME_RELAYS)
        {
            fieldflowLogWarn("Maximum runtime relay count reached");
            break;
        }

        RelayRuntime candidate = {};
        candidate.instanceId = item["instance_id"] | "";
        candidate.title = item["title"] | "";
        if (candidate.title.isEmpty())
            candidate.title = candidate.instanceId;
        candidate.channel = item["channel"] | relayCount;
        candidate.gpio = 255;
        candidate.i2cAddress = FIELDFLOW_RELAY_PCF_ADDRESS;
        candidate.pcfPin = 255;
        candidate.backend = RELAY_BACKEND_GPIO;
        candidate.state = false;
        candidate.enabled = true;

        if (candidate.instanceId.isEmpty())
        {
            fieldflowLogWarn("Relay manifest entry missing instance_id");
            continue;
        }

        const bool pcfBackend = isPcfBackend(item);
        const int activeLevel = item["active_level"] | (pcfBackend ? 0 : 1);
        if (activeLevel != 0 && activeLevel != 1)
        {
            Serial.printf(
                "[RELAY] Invalid active_level for %s (must be 0 or 1)\n",
                candidate.instanceId.c_str()
            );
            continue;
        }
        candidate.activeHigh = (activeLevel == 1);

        bool duplicateChannel = false;
        for (uint8_t i = 0; i < relayCount; ++i)
        {
            if (relayRegistry[i].channel == candidate.channel)
            {
                duplicateChannel = true;
                break;
            }
        }
        if (duplicateChannel)
        {
            Serial.printf(
                "[RELAY] Duplicate logical channel %u; skipping %s\n",
                candidate.channel,
                candidate.instanceId.c_str()
            );
            continue;
        }

        if (pcfBackend)
        {
            candidate.backend = RELAY_BACKEND_PCF8574;

            // Omitted address means the dedicated FieldFlow relay default (0x21).
            bool addressValid = true;
            if (!item["i2c_address"].isNull())
                addressValid = parseI2cAddress(
                    item["i2c_address"], candidate.i2cAddress
                );
            else if (!item["address"].isNull())
                addressValid = parseI2cAddress(
                    item["address"], candidate.i2cAddress
                );

            if (!addressValid)
            {
                Serial.printf(
                    "[RELAY] Invalid I2C address for %s. Use 0x21-0x27; 0x20 is reserved for buttons.\n",
                    candidate.instanceId.c_str()
                );
                continue;
            }

            if (candidate.i2cAddress == FIELDFLOW_BUTTON_PCF_ADDRESS)
            {
                Serial.println("[RELAY] Refusing address 0x20: reserved for OLED buttons");
                continue;
            }

            if (!item["pcf_pin"].is<uint8_t>() &&
                !item["pcf_pin"].is<int>())
            {
                Serial.printf(
                    "[RELAY] Missing pcf_pin (0-7) for %s\n",
                    candidate.instanceId.c_str()
                );
                continue;
            }

            const int pcfPin = item["pcf_pin"].as<int>();
            if (pcfPin < 0 || pcfPin > 7)
            {
                Serial.printf(
                    "[RELAY] Invalid pcf_pin for %s\n",
                    candidate.instanceId.c_str()
                );
                continue;
            }
            candidate.pcfPin = static_cast<uint8_t>(pcfPin);

            // Prevent two logical relays from controlling the same PCF bit.
            bool duplicatePin = false;
            for (uint8_t i = 0; i < relayCount; ++i)
            {
                if (relayRegistry[i].backend == RELAY_BACKEND_PCF8574 &&
                    relayRegistry[i].i2cAddress == candidate.i2cAddress &&
                    relayRegistry[i].pcfPin == candidate.pcfPin)
                {
                    duplicatePin = true;
                    break;
                }
            }
            if (duplicatePin)
            {
                Serial.printf(
                    "[RELAY] Duplicate PCF mapping 0x%02X P%u\n",
                    candidate.i2cAddress,
                    candidate.pcfPin
                );
                continue;
            }

            if (!fieldflowPcf8574Available(candidate.i2cAddress))
            {
                Serial.printf(
                    "[RELAY] PCF8574 not detected at 0x%02X; skipping %s\n",
                    candidate.i2cAddress,
                    candidate.instanceId.c_str()
                );
                continue;
            }

            // Seed the per-address output cache to all HIGH (safe default
            // for common active-LOW relay boards), then apply configured OFF.
            if (fieldflowPcf8574GetOutput(candidate.i2cAddress) == 0xFF)
            {
                // The PCF driver already initializes a new address cache to 0xFF.
                // Write it explicitly so the physical device starts known.
                if (!fieldflowPcf8574WriteByte(candidate.i2cAddress, 0xFF))
                {
                    Serial.printf(
                        "[RELAY] Cannot initialize PCF8574 0x%02X\n",
                        candidate.i2cAddress
                    );
                    continue;
                }
            }
        }
        else
        {
            const String port = item["port"] | "";
            candidate.gpio = fieldflowResolvePort(port);

            if (candidate.gpio == 255)
            {
                Serial.printf(
                    "[RELAY] Invalid GPIO port '%s' for %s\n",
                    port.c_str(),
                    candidate.instanceId.c_str()
                );
                continue;
            }

            pinMode(candidate.gpio, OUTPUT);
        }

        candidate.state = item["initial_state"] | false;

        // Commit the candidate only after validating the complete mapping.
        relayRegistry[relayCount] = candidate;
        RelayRuntime &registered = relayRegistry[relayCount];

        if (!writeRelayHardware(registered, registered.state))
        {
            Serial.printf(
                "[RELAY] Initial output write failed for %s\n",
                registered.instanceId.c_str()
            );
            registered.enabled = false;
            continue;
        }

        Serial.printf(
            "[RELAY] %s | backend=%s | channel=%u | state=%s | active=%s",
            registered.instanceId.c_str(),
            registered.backend == RELAY_BACKEND_PCF8574 ? "PCF8574" : "GPIO",
            registered.channel,
            registered.state ? "ON" : "OFF",
            registered.activeHigh ? "HIGH" : "LOW"
        );

        if (registered.backend == RELAY_BACKEND_PCF8574)
        {
            Serial.printf(
                " | addr=0x%02X | P%u\n",
                registered.i2cAddress,
                registered.pcfPin
            );
        }
        else
        {
            Serial.printf(" | GPIO=%u\n", registered.gpio);
        }

        ++relayCount;
    }

    Serial.printf("[RELAY] Runtime relay count: %u\n", relayCount);
    fieldflowLogInfo("Runtime Relay Loaded");
}

// -------------------------------------------------
// FIND RELAY
// -------------------------------------------------

int relayRuntimeFind(const String &instanceId)
{
    for (uint8_t i = 0; i < relayCount; ++i)
    {
        if (relayRegistry[i].instanceId == instanceId)
            return i;
    }
    return -1;
}

// -------------------------------------------------
// EXECUTE RELAY
// -------------------------------------------------

bool relayRuntimeExecute(const String &instanceId, bool value)
{
    const int idx = relayRuntimeFind(instanceId);
    if (idx < 0)
        return false;

    RelayRuntime &relay = relayRegistry[idx];
    if (!relay.enabled || !writeRelayHardware(relay, value))
    {
        String logMessage = "Relay output write failed: ";
        logMessage += instanceId;
        fieldflowLogWarn(logMessage.c_str());
        return false;
    }

    if (fieldflowDebugEnabled())
    {
        fieldflowLogDebug(
            "Relay " + instanceId + " = " + String(value ? "ON" : "OFF")
        );
    }
    return true;
}

// -------------------------------------------------
// CREATE ACK JSON
// -------------------------------------------------

String relayRuntimeCreateAck(const String &instanceId)
{
    StaticJsonDocument<384> doc;
    const int idx = relayRuntimeFind(instanceId);
    if (idx < 0)
        return "";

    const RelayRuntime &relay = relayRegistry[idx];

    doc["type"] = "relay_ack";
    doc["instance_id"] = relay.instanceId;
    doc["channel"] = relay.channel;
    doc["state"] = relay.state;
    doc["backend"] = relay.backend == RELAY_BACKEND_PCF8574 ? "PCF8574" : "GPIO";

    if (relay.backend == RELAY_BACKEND_PCF8574)
    {
        doc["i2c_address"] = relay.i2cAddress;
        doc["pcf_pin"] = relay.pcfPin;
    }
    else
    {
        doc["gpio"] = relay.gpio;
    }

    String json;
    serializeJson(doc, json);
    return json;
}

// -------------------------------------------------
// SET CHANNEL
// -------------------------------------------------

bool relayRuntimeSetChannel(uint8_t channel, bool state)
{
    for (uint8_t i = 0; i < relayCount; ++i)
    {
        RelayRuntime &relay = relayRegistry[i];
        if (relay.channel != channel)
            continue;

        if (!relay.enabled || !writeRelayHardware(relay, state))
        {
            fieldflowLogWarn("Relay channel output write failed");
            return false;
        }

        Serial.printf(
            "[RELAY CH%u] %s -> %s\n",
            channel,
            relay.instanceId.c_str(),
            state ? "ON" : "OFF"
        );
        return true;
    }

    fieldflowLogWarn("Relay channel not found");
    return false;
}
