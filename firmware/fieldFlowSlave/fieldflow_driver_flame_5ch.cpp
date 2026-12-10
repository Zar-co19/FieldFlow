
#include "fieldflow_driver_flame_5ch.h"

Flame5CHDriver::Flame5CHDriver()
{
    for (uint8_t i = 0; i < 5; i++)
        pins_[i] = 255;

    initialized_ = false;
    activeLow_ = true;
}

bool Flame5CHDriver::begin(uint8_t pin)
{
    (void)pin;

    initialized_ = false;

    Serial.println(
        "[FLAME_5CH] Five GPIO resources required"
    );

    return false;
}

bool Flame5CHDriver::begin(JsonObject config)
{
    initialized_ = false;

    const char* resourceNames[5] = {
        "channel1",
        "channel2",
        "channel3",
        "channel4",
        "channel5"
    };

    for (uint8_t i = 0; i < 5; i++)
    {
        pins_[i] = fieldflowGetResourceGPIO(
            config,
            resourceNames[i]
        );

        if (pins_[i] == 255)
        {
            Serial.printf(
                "[FLAME_5CH] ERROR: Resource %s missing\n",
                resourceNames[i]
            );

            return false;
        }
    }

    // Check duplicate GPIO
    for (uint8_t i = 0; i < 5; i++)
    {
        for (uint8_t j = i + 1; j < 5; j++)
        {
            if (pins_[i] == pins_[j])
            {
                Serial.println(
                    "[FLAME_5CH] ERROR: Duplicate GPIO"
                );

                return false;
            }
        }
    }

    // Manifest active_level:
    // 0 = LOW detects flame
    // 1 = HIGH detects flame
    uint8_t activeLevel =
        config["parameters"]["active_level"] |
        (config["active_level"] | 0);

    if (activeLevel > 1)
    {
        Serial.println(
            "[FLAME_5CH] ERROR: active_level must be 0 or 1"
        );

        return false;
    }

    activeLow_ = (activeLevel == 0);

    for (uint8_t i = 0; i < 5; i++)
    {
        pinMode(pins_[i], INPUT);
    }

    initialized_ = true;

    Serial.println(
        "[FLAME_5CH] Initialized successfully"
    );

    Serial.printf(
        "[FLAME_5CH] CH1=%u CH2=%u CH3=%u CH4=%u CH5=%u\n",
        pins_[0],
        pins_[1],
        pins_[2],
        pins_[3],
        pins_[4]
    );

    Serial.printf(
        "[FLAME_5CH] Active level: %s\n",
        activeLow_ ? "LOW" : "HIGH"
    );

    return true;
}

bool Flame5CHDriver::readChannel(uint8_t channel)
{
    if (channel >= 5)
        return false;

    bool level = digitalRead(pins_[channel]);

    return activeLow_ ? !level : level;
}

bool Flame5CHDriver::read(JsonObject out)
{
    if (!initialized_)
        return false;

    bool channelState[5] = {false};

    bool flameDetected = false;

    int8_t direction = -1;

    for (uint8_t i = 0; i < 5; i++)
    {
        channelState[i] = readChannel(i);

        if (channelState[i])
        {
            flameDetected = true;

            if (direction == -1)
                direction = i + 1;
        }
    }

    out["flame_detected"] = flameDetected;

    out["channel1"] = channelState[0];
    out["channel2"] = channelState[1];
    out["channel3"] = channelState[2];
    out["channel4"] = channelState[3];
    out["channel5"] = channelState[4];

    out["direction"] = direction;

    return true;
}

const char* Flame5CHDriver::type()
{
    return "FLAME_5CH";
}
