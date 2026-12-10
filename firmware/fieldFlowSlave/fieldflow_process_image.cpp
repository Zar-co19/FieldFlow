#include "fieldflow_process_image.h"
#include <string.h>

static FieldFlowInputValue inputImage[FIELD_FLOW_PROCESS_IMAGE_MAX];

void fieldflowProcessImageBegin()
{
    memset(inputImage, 0, sizeof(inputImage));
}

bool fieldflowProcessImageUpdate(
    const String& instanceId,
    const String& sensorType,
    const char* payloadJson,
    uint32_t timestampMs
)
{
    if (instanceId.isEmpty() || payloadJson == nullptr)
        return false;

    FieldFlowInputValue* target = nullptr;
    for (uint8_t i = 0; i < FIELD_FLOW_PROCESS_IMAGE_MAX; ++i)
    {
        if (inputImage[i].active &&
            instanceId.equals(inputImage[i].instanceId))
        {
            target = &inputImage[i];
            break;
        }
        if (!inputImage[i].active && target == nullptr)
            target = &inputImage[i];
    }

    if (target == nullptr)
        return false;

    if (!target->active)
    {
        memset(target, 0, sizeof(*target));
        target->active = true;
        strncpy(target->instanceId, instanceId.c_str(),
                sizeof(target->instanceId) - 1);
        strncpy(target->sensorType, sensorType.c_str(),
                sizeof(target->sensorType) - 1);
    }

    const size_t length = strlen(payloadJson);
    if (length >= sizeof(target->payload))
        return false;

    memcpy(target->payload, payloadJson, length + 1);
    target->timestampMs = timestampMs;
    target->sequence++;
    target->quality = FIELD_FLOW_QUALITY_GOOD;
    return true;
}

const FieldFlowInputValue* fieldflowProcessImageGet(uint8_t index)
{
    if (index >= FIELD_FLOW_PROCESS_IMAGE_MAX ||
        !inputImage[index].active)
        return nullptr;
    return &inputImage[index];
}

const FieldFlowInputValue* fieldflowProcessImageFind(const String& instanceId)
{
    for (uint8_t i = 0; i < FIELD_FLOW_PROCESS_IMAGE_MAX; ++i)
        if (inputImage[i].active && instanceId.equals(inputImage[i].instanceId))
            return &inputImage[i];
    return nullptr;
}

uint8_t fieldflowProcessImageCount()
{
    uint8_t count = 0;
    for (uint8_t i = 0; i < FIELD_FLOW_PROCESS_IMAGE_MAX; ++i)
        if (inputImage[i].active) ++count;
    return count;
}
