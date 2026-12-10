
#include "fieldflow_registry.h"
#include "fieldflow_logger.h"

static SensorInstance registry[FIELD_FLOW_MAX_INSTANCE];

//======================================================
// REGISTRY INITIALIZATION
//======================================================

void fieldflowRegistryBegin()
{
    fieldflowRegistryClear();
    fieldflowLogInfo("Registry ready");
}

//======================================================
// CLEAR REGISTRY
// Destroy each driver before releasing its registry slot.
//======================================================

void fieldflowRegistryClear()
{
    for (uint8_t i = 0; i < FIELD_FLOW_MAX_INSTANCE; i++)
    {
        // Destroy the driver while its instance data is
        // still available. Its destructor can detach ISR.
        if (registry[i].driver != nullptr)
        {
            delete registry[i].driver;
            registry[i].driver = nullptr;
        }

        registry[i].active = false;
        registry[i].instanceId = "";
        registry[i].sensorType = "";
        registry[i].port = "";
        registry[i].acquisitionIntervalMs = 0;
        registry[i].lastAcquisitionMs = 0;
        registry[i].pin = 255;
    }
}

//======================================================
// ADD INSTANCE
//======================================================

bool fieldflowRegistryAdd(
    const String& instanceId,
    const String& sensorType,
    const String& port
)
{
    if (instanceId.isEmpty() ||
        sensorType.isEmpty() ||
        port.isEmpty())
    {
        fieldflowLogError("Registry rejected: empty field");
        return false;
    }

    for (uint8_t i = 0; i < FIELD_FLOW_MAX_INSTANCE; i++)
    {
        if (!registry[i].active)
        {
            registry[i].active = true;

            registry[i].instanceId = instanceId;
            registry[i].sensorType = sensorType;
            registry[i].port = port;

            registry[i].acquisitionIntervalMs = 1000;
            registry[i].lastAcquisitionMs = 0;
            registry[i].pin = 255;
            registry[i].driver = nullptr;

            return true;
        }
    }

    fieldflowLogError("Registry full");
    return false;
}

//======================================================
// COUNT ACTIVE INSTANCES
//======================================================

uint8_t fieldflowRegistryCount()
{
    uint8_t count = 0;

    for (uint8_t i = 0; i < FIELD_FLOW_MAX_INSTANCE; i++)
    {
        if (registry[i].active)
        {
            count++;
        }
    }

    return count;
}

//======================================================
// GET INSTANCE
//======================================================

const SensorInstance* fieldflowRegistryGet(uint8_t index)
{
    if (index >= FIELD_FLOW_MAX_INSTANCE)
    {
        return nullptr;
    }

    if (!registry[index].active)
    {
        return nullptr;
    }

    return &registry[index];
}

SensorInstance* fieldflowRegistryGetMutable(uint8_t index)
{
    if (index >= FIELD_FLOW_MAX_INSTANCE)
    {
        return nullptr;
    }

    if (!registry[index].active)
    {
        return nullptr;
    }

    return &registry[index];
}

//======================================================
// ATTACH DRIVER
//======================================================

bool fieldflowRegistryAttachDriver(
    uint8_t index,
    FieldFlowDriverBase* driver,
    uint8_t pin
)
{
    if (index >= FIELD_FLOW_MAX_INSTANCE)
    {
        return false;
    }

    if (!registry[index].active || driver == nullptr)
    {
        return false;
    }

    // Prevent replacing an existing driver without cleanup.
    if (registry[index].driver != nullptr)
    {
        return false;
    }

    registry[index].driver = driver;
    registry[index].pin = pin;

    return true;
}

//======================================================
// PRINT REGISTRY
//======================================================

void fieldflowRegistryPrint()
{
    Serial.println();
    Serial.println("====== ACTIVE INSTANCE ======");

    Serial.print("Count : ");
    Serial.println(fieldflowRegistryCount());

    for (uint8_t i = 0; i < FIELD_FLOW_MAX_INSTANCE; i++)
    {
        if (!registry[i].active)
        {
            continue;
        }

        Serial.print(registry[i].instanceId);
        Serial.print(" -> ");

        Serial.print(registry[i].sensorType);
        Serial.print(" @ ");

        Serial.print(registry[i].port);
        Serial.print(" pin=");

        Serial.print(registry[i].pin);
        Serial.println();

        Serial.print("  Acquisition interval: ");
        Serial.print(registry[i].acquisitionIntervalMs);
        Serial.println(" ms (driver-owned)");

        Serial.print("  Driver: ");
        Serial.println(
            registry[i].driver != nullptr
                ? "attached"
                : "missing"
        );
    }

    Serial.println("=============================");
}
