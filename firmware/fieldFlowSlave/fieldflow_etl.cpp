#include "fieldflow_etl.h"
#include "fieldflow_tcp_bus.h"
#include "fieldflow_settings.h"

bool fieldflowPublishETL(const String& instanceId,
                         const String& sensorType,
                         JsonObject payload)
{
    StaticJsonDocument<512> doc;

    // Always publish the configured Slave ID. Do not hardcode an ID here:
    // HELLO, heartbeat, and ETL messages must identify the same device.
    FieldFlowSettings &settings = fieldflowSettingsGet();

    doc["type"]        = "etl_data";
    doc["slave_id"]    = settings.slaveId;
    doc["instance_id"] = instanceId;
    doc["sensor_type"] = sensorType;

    JsonObject outPayload = doc.createNestedObject("payload");

    for (JsonPair kv : payload)
    {
        outPayload[kv.key()] = kv.value();
    }

    String json;
    serializeJson(doc, json);

    return fieldflowTcpPublish(json);
}
