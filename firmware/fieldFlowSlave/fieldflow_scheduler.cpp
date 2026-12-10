#include <Arduino.h>
#include <ArduinoJson.h>

#include "fieldflow_scheduler.h"
#include "fieldflow_registry.h"
#include "fieldflow_process_image.h"
#include "fieldflow_logger.h"
#include "fieldflow_timing.h"

void fieldflowSchedulerBegin()
{
    Serial.println("[INFO ] Acquisition scheduler ready (driver-owned intervals)");
}

void fieldflowSchedulerLoop()
{
    fieldflowTimingSchedulerBegin();
    const uint32_t now = millis();

    for (uint8_t i = 0; i < FIELD_FLOW_MAX_INSTANCE; ++i)
    {
        SensorInstance* inst = fieldflowRegistryGetMutable(i);
        if (inst == nullptr || inst->driver == nullptr)
            continue;

        const uint32_t driverInterval = inst->driver->recommendedIntervalMs();
        inst->acquisitionIntervalMs = driverInterval > 0 ? driverInterval : 1000;

        if ((uint32_t)(now - inst->lastAcquisitionMs) < inst->acquisitionIntervalMs)
            continue;

        // Schedule based on the driver capability, not Deployment configuration.
        inst->lastAcquisitionMs = now;

        StaticJsonDocument<256> payloadDoc;
        JsonObject payload = payloadDoc.to<JsonObject>();

        const uint32_t driverStartUs = micros();
        const bool readOK = inst->driver->read(payload);
        fieldflowTimingDriverRecord(micros() - driverStartUs);

        if (!readOK)
        {
            // A failed acquisition does not overwrite the last valid Process Image.
            if (fieldflowDebugEnabled())
            {
                Serial.print("[ACQ ] No new valid sample: ");
                Serial.println(inst->instanceId);
            }
            continue;
        }

        char serialized[FIELD_FLOW_PROCESS_PAYLOAD_SIZE];
        const size_t written = serializeJson(payload, serialized, sizeof(serialized));
        if (written == 0 || written >= sizeof(serialized))
        {
            Serial.print("[ACQ ] Payload too large: ");
            Serial.println(inst->instanceId);
            continue;
        }

        if (!fieldflowProcessImageUpdate(
                inst->instanceId,
                inst->sensorType,
                serialized,
                millis()))
        {
            Serial.print("[ACQ ] Process Image update failed: ");
            Serial.println(inst->instanceId);
            continue;
        }

        if (fieldflowDebugEnabled())
        {
            Serial.print("[ACQ ] Process Image updated: ");
            Serial.print(inst->instanceId);
            Serial.print(" | interval=");
            Serial.print(inst->acquisitionIntervalMs);
            Serial.println(" ms");
        }
    }

    fieldflowTimingSchedulerEnd();
}
