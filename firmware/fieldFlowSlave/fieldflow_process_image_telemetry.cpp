#include "fieldflow_process_image_telemetry.h"
#include "fieldflow_process_image.h"
#include "fieldflow_etl.h"
#include "fieldflow_system_status.h"
#include <ArduinoJson.h>
#include <string.h>

static uint32_t publishedSequence[FIELD_FLOW_PROCESS_IMAGE_MAX] = {0};

// Transitional JSON telemetry bridge. Acquisition never performs TCP/ETL.
// This bridge will be replaced by the selected custom cyclic binary transport.
void fieldflowProcessImageTelemetryLoop()
{
    for (uint8_t i = 0; i < FIELD_FLOW_PROCESS_IMAGE_MAX; ++i)
    {
        const FieldFlowInputValue* item = fieldflowProcessImageGet(i);
        if (item == nullptr || item->sequence == publishedSequence[i])
            continue;

        StaticJsonDocument<256> payloadDoc;
        DeserializationError error = deserializeJson(payloadDoc, item->payload);
        if (error)
            continue;

        const uint32_t startUs = micros();
        const bool sent = fieldflowPublishETL(
            String(item->instanceId),
            String(item->sensorType),
            payloadDoc.as<JsonObject>()
        );
        (void)startUs;

        if (sent)
        {
            publishedSequence[i] = item->sequence;
            systemStatus.etlCounter++;
            systemStatus.lastETLMillis = millis();
        }
    }
}
