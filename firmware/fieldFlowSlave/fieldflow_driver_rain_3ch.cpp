
#include "fieldflow_driver_rain_3ch.h"

bool Rain3ChannelDriver::begin(uint8_t pin)
{
    // Driver ini memerlukan tiga input analog.
    // Gunakan begin(JsonObject config) untuk konfigurasi lengkap.
    (void)pin;

    initialized_ = false;
    return false;
}

bool Rain3ChannelDriver::begin(JsonObject config)
{
    JsonObject resources =
        config["resources"].as<JsonObject>();

    if (resources.isNull())
        return false;

    const char* names[3] = {
        "channel1",
        "channel2",
        "channel3"
    };

    for (uint8_t i = 0; i < 3; i++)
    {
        JsonObject resource =
            resources[names[i]].as<JsonObject>();

        if (resource.isNull())
            return false;

        channelPins_[i] =
            resource["gpio"] | 255;

        if (channelPins_[i] == 255)
            return false;

        for (uint8_t j = 0; j < i; j++)
        {
            if (channelPins_[i] == channelPins_[j])
                return false;
        }

        pinMode(channelPins_[i], INPUT);
        analogSetPinAttenuation(
            channelPins_[i],
            ADC_11db
        );
    }

    initialized_ = true;
    return true;
}

uint16_t Rain3ChannelDriver::readAverage(uint8_t pin)
{
    uint32_t sum = 0;

    for (uint8_t i = 0; i < SAMPLE_COUNT; i++)
    {
        sum += analogRead(pin);
        delay(2);
    }

    return static_cast<uint16_t>(
        sum / SAMPLE_COUNT
    );
}

bool Rain3ChannelDriver::read(JsonObject out)
{
    if (!initialized_)
    {
        out["valid"] = false;
        out["status"] = "driver_not_ready";
        return false;
    }

    for (uint8_t i = 0; i < 3; i++)
    {
        uint16_t raw = readAverage(channelPins_[i]);

        uint32_t milliVolt =
            analogReadMilliVolts(channelPins_[i]);

        String rawKey =
            "channel" + String(i + 1) + "_raw";

        String voltageKey =
            "channel" + String(i + 1) + "_voltage_v";

        out[rawKey] = raw;
        out[voltageKey] =
            static_cast<float>(milliVolt) / 1000.0f;
    }

    out["valid"] = true;
    out["status"] = "ok";

    return true;
}

const char* Rain3ChannelDriver::type()
{
    return "RAIN_3CH";
}
