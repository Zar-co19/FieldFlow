
#ifndef FIELDFLOW_DRIVER_BASE_H
#define FIELDFLOW_DRIVER_BASE_H

#include <Arduino.h>
#include <ArduinoJson.h>

class FieldFlowDriverBase
{
public:
    virtual ~FieldFlowDriverBase() {}

    // Interface lama tetap dipertahankan agar driver lama
    // seperti DHT11, MQ Analog, HCSR501, dan YFS201 tidak rusak.
    virtual bool begin(uint8_t pin) = 0;

    // Interface baru untuk driver dengan banyak resource.
    // Driver lama otomatis menggunakan GPIO utama.
    virtual bool begin(JsonObject config)
    {
        uint8_t pin = config["gpio"] | config["pin"] | 255;

        if (pin == 255)
            return false;

        return begin(pin);
    }

    // Driver-owned acquisition policy. The Deployment manifest does not
    // configure sensor sampling. Drivers may override these capabilities.
    // Default is deliberately conservative for legacy drivers.
    virtual uint32_t recommendedIntervalMs() const { return 1000; }

    // True only when read() is known not to wait for a physical conversion.
    // Legacy synchronous drivers must keep the default false.
    virtual bool isNonBlocking() const { return false; }

    virtual bool read(JsonObject out) = 0;

    virtual const char* type() = 0;
};

// Mengambil GPIO dari resource berdasarkan nama.
// Contoh: fieldflowGetResourceGPIO(config, "trigger")
inline uint8_t fieldflowGetResourceGPIO(
    JsonObject config,
    const char* resourceName)
{
    JsonObject resources = config["resources"].as<JsonObject>();

    if (resources.isNull())
        return 255;

    JsonObject resource = resources[resourceName].as<JsonObject>();

    if (resource.isNull())
        return 255;

    return resource["gpio"] | 255;
}

#endif
