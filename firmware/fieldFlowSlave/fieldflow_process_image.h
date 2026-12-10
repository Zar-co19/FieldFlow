#ifndef FIELDFLOW_PROCESS_IMAGE_H
#define FIELDFLOW_PROCESS_IMAGE_H

#include <Arduino.h>

#define FIELD_FLOW_PROCESS_IMAGE_MAX 8
#define FIELD_FLOW_PROCESS_PAYLOAD_SIZE 256

enum FieldFlowDataQuality : uint8_t
{
    FIELD_FLOW_QUALITY_INVALID = 0,
    FIELD_FLOW_QUALITY_GOOD = 1,
    FIELD_FLOW_QUALITY_STALE = 2,
    FIELD_FLOW_QUALITY_ERROR = 3
};

struct FieldFlowInputValue
{
    bool active;
    char instanceId[40];
    char sensorType[24];
    char payload[FIELD_FLOW_PROCESS_PAYLOAD_SIZE];
    uint32_t timestampMs;
    uint32_t sequence;
    FieldFlowDataQuality quality;
};

void fieldflowProcessImageBegin();
bool fieldflowProcessImageUpdate(
    const String& instanceId,
    const String& sensorType,
    const char* payloadJson,
    uint32_t timestampMs
);
const FieldFlowInputValue* fieldflowProcessImageGet(uint8_t index);
const FieldFlowInputValue* fieldflowProcessImageFind(const String& instanceId);
uint8_t fieldflowProcessImageCount();

#endif
