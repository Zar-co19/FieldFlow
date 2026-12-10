
#include "fieldflow_manifest.h"

#include "fieldflow_logger.h"
#include "fieldflow_registry.h"
#include "fieldflow_driver_factory.h"
#include "fieldflow_relay_adapter.h"
#include "fieldflow_tcp_bus.h"
#include "fieldflow_port_map.h"
#include "fieldflow_system_status.h"
#include "fieldflow_process_image.h"
#include "fieldflow_settings.h"

#include <ArduinoJson.h>
#include <string.h>

void fieldflowManifestBegin()
{
    fieldflowLogInfo("Manifest module ready");
}

void fieldflowManifestHandle(const String &json)
{
    DynamicJsonDocument doc(8192);

    DeserializationError error = deserializeJson(doc, json);

    if (error)
    {
        fieldflowLogWarn("Manifest JSON invalid");
        return;
    }

    const char *type = doc["type"] | "";

    // A deployment message may carry the logical target Slave ID.
    // Reject it when it is addressed to a different controller.
    FieldFlowSettings &settings = fieldflowSettingsGet();
    if (!doc["slave_id"].isNull() &&
        doc["slave_id"].as<uint8_t>() != settings.slaveId)
    {
        Serial.printf(
            "[MANIFEST] Ignored message for Slave ID %u (this Slave ID is %u)\n",
            doc["slave_id"].as<unsigned int>(),
            settings.slaveId
        );
        return;
    }

    // ==================================================
    // SENSOR MANIFEST
    // ==================================================

    if (strcmp(type, "runtime_manifest") == 0)
    {
        systemStatus.manifestVersion = doc["version"] | 1;

        fieldflowRegistryClear();
        fieldflowProcessImageBegin();

        JsonArray arr = doc["instances"].as<JsonArray>();

        if (arr.isNull())
        {
            fieldflowLogWarn("Manifest instances missing");
        }
        else
        {
            for (JsonObject obj : arr)
            {
                String instanceId = obj["instance_id"] | "";
                String sensorType = obj["sensor_type"] | "";
                String port = obj["port"] | "";


                if (instanceId.isEmpty() || sensorType.isEmpty())
                {
                    fieldflowLogWarn("Missing instance_id or sensor_type");
                    continue;
                }

                // Salin konfigurasi instance agar dapat ditambahkan
                // hasil resolusi port menjadi GPIO fisik.
                DynamicJsonDocument configDoc(2048);
                JsonObject config = configDoc.to<JsonObject>();
                config.set(obj);

                uint8_t primaryPin = 255;

                // ------------------------------------------
                // FORMAT RESOURCE MULTI-PIN
                // ------------------------------------------

                JsonObject resources =
                    config["resources"].as<JsonObject>();

                if (!resources.isNull())
                {
                    for (JsonPair pair : resources)
                    {
                        const char* resourceName = pair.key().c_str();

                        JsonObject resource =
                            pair.value().as<JsonObject>();

                        String resourcePort =
                            resource["port"] | "";

                        if (resourcePort.isEmpty())
                        {
                            Serial.printf(
                                "[MANIFEST] Resource %s has no port\n",
                                resourceName
                            );
                            continue;
                        }

                        uint8_t gpio =
                            fieldflowResolvePort(resourcePort);

                        if (gpio == 255)
                        {
                            Serial.printf(
                                "[MANIFEST] Invalid port: %s\n",
                                resourcePort.c_str()
                            );
                            continue;
                        }

                        resource["gpio"] = gpio;

                        // Resource pertama menjadi GPIO utama
                        // untuk kebutuhan kompatibilitas registry.
                        if (primaryPin == 255)
                        {
                            primaryPin = gpio;

                            if (port.isEmpty())
                                port = resourcePort;
                        }
                    }
                }

                // ------------------------------------------
                // FORMAT LAMA: SATU PORT
                // ------------------------------------------

                if (primaryPin == 255 && !port.isEmpty())
                {
                    primaryPin = fieldflowResolvePort(port);
                }

                // Driver memerlukan setidaknya satu GPIO utama.
                if (primaryPin == 255)
                {
                    Serial.printf(
                        "[MANIFEST] No valid GPIO: %s\n",
                        instanceId.c_str()
                    );
                    continue;
                }

                config["gpio"] = primaryPin;
                config["pin"] = primaryPin;

                // ------------------------------------------
                // CREATE DRIVER
                // ------------------------------------------

                FieldFlowDriverBase *drv =
                    fieldflowCreateDriver(sensorType, primaryPin);

                if (drv == nullptr)
                {
                    Serial.printf(
                        "[MANIFEST] Unsupported driver: %s\n",
                        sensorType.c_str()
                    );
                    continue;
                }

                // Panggil interface konfigurasi baru.
                // Driver lama akan memakai implementasi default
                // yang meneruskan ke begin(uint8_t pin).
                if (!drv->begin(config))
                {
                    Serial.printf(
                        "[MANIFEST] Driver begin failed: %s\n",
                        instanceId.c_str()
                    );

                    delete drv;
                    continue;
                }

                // ------------------------------------------
                // REGISTER INSTANCE
                // ------------------------------------------

                if (!fieldflowRegistryAdd(
                        instanceId,
                        sensorType,
                        port))
                {
                    fieldflowLogWarn("Registry full");

                    delete drv;
                    continue;
                }

                uint8_t idx = fieldflowRegistryCount() - 1;

                if (!fieldflowRegistryAttachDriver(
                        idx,
                        drv,
                        primaryPin))
                {
                    Serial.println("[MANIFEST] Driver attach failed");

                    delete drv;
                    fieldflowRegistryClear();
                    break;
                }

                Serial.printf(
                    "[MANIFEST] %s | %s | Primary GPIO=%u | Acquisition=driver-owned\n",
                    instanceId.c_str(),
                    sensorType.c_str(),
                    primaryPin
                );
            }
        }

        fieldflowRegistryPrint();

        DynamicJsonDocument ack(256);

        ack["type"] = "runtime_manifest_ack";
        ack["slave_id"] = settings.slaveId;
        ack["sensor_count"] = fieldflowRegistryCount();
        ack["relay_count"] = relayCount;

        String out;
        serializeJson(ack, out);
        fieldflowTcpPublish(out);

        return;
    }

    // ==================================================
    // ACTUATOR MANIFEST
    // ==================================================

    if (strcmp(type, "command") == 0)
    {
        JsonArray actuators = doc["actuators"].as<JsonArray>();

        relayRuntimeLoad(actuators);

        DynamicJsonDocument ack(256);

        ack["type"] = "runtime_manifest_ack";
        ack["slave_id"] = settings.slaveId;
        ack["sensor_count"] = fieldflowRegistryCount();
        ack["relay_count"] = relayCount;

        String out;
        serializeJson(ack, out);
        fieldflowTcpPublish(out);

        return;
    }

    // ==================================================
    // HARDWARE COMMAND
    // ==================================================

    if (strcmp(type, "hardware_command") == 0)
    {
        JsonObject payload = doc["payload"];

        String module = payload["module_type"] | "";

        if (module == "RELAY_8CH")
        {
            uint8_t channel = payload["channel"] | 255;
            bool state = payload["state"] | false;

            if (relayRuntimeSetChannel(channel, state))
            {
                DynamicJsonDocument ack(256);

                ack["type"] = "relay_ack";
                ack["slave_id"] = settings.slaveId;
                ack["channel"] = channel;
                ack["state"] = state;

                String out;
                serializeJson(ack, out);
                fieldflowTcpPublish(out);
            }
        }

        return;
    }

    if (fieldflowDebugEnabled())
    {
        fieldflowLogDebug(
            "Unknown Manifest Type : " + String(type)
        );
    }
}
