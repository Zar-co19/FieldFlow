
#include "fieldflow_driver_tcs3200.h"

TCS3200Driver::TCS3200Driver()
{
    s0Pin_ = 255;
    s1Pin_ = 255;
    s2Pin_ = 255;
    s3Pin_ = 255;
    outPin_ = 255;

    initialized_ = false;

    timeoutUs_ = 30000UL;
    blackThreshold_ = 5;
}

bool TCS3200Driver::begin(uint8_t pin)
{
    (void)pin;

    initialized_ = false;

    Serial.println(
        "[TCS3200] Multi-resource configuration required"
    );

    return false;
}

bool TCS3200Driver::begin(JsonObject config)
{
    initialized_ = false;

    s0Pin_ = fieldflowGetResourceGPIO(config, "s0");
    s1Pin_ = fieldflowGetResourceGPIO(config, "s1");
    s2Pin_ = fieldflowGetResourceGPIO(config, "s2");
    s3Pin_ = fieldflowGetResourceGPIO(config, "s3");
    outPin_ = fieldflowGetResourceGPIO(config, "out");

    if (
        s0Pin_ == 255 ||
        s1Pin_ == 255 ||
        s2Pin_ == 255 ||
        s3Pin_ == 255 ||
        outPin_ == 255
    )
    {
        Serial.println("[TCS3200] ERROR: GPIO resource missing");
        return false;
    }

    uint8_t pins[] = {
        s0Pin_,
        s1Pin_,
        s2Pin_,
        s3Pin_,
        outPin_
    };

    for (uint8_t i = 0; i < 5; i++)
    {
        for (uint8_t j = i + 1; j < 5; j++)
        {
            if (pins[i] == pins[j])
            {
                Serial.println("[TCS3200] ERROR: Duplicate GPIO");
                return false;
            }
        }
    }

    timeoutUs_ =
        config["parameters"]["timeout_us"] | 30000UL;

    blackThreshold_ =
        config["parameters"]["black_threshold"] | 5;

    if (timeoutUs_ < 1000UL)
        timeoutUs_ = 1000UL;

    pinMode(s0Pin_, OUTPUT);
    pinMode(s1Pin_, OUTPUT);
    pinMode(s2Pin_, OUTPUT);
    pinMode(s3Pin_, OUTPUT);
    pinMode(outPin_, INPUT);

    // Frequency scaling 20%
    digitalWrite(s0Pin_, HIGH);
    digitalWrite(s1Pin_, LOW);

    // Default filter: RED
    digitalWrite(s2Pin_, LOW);
    digitalWrite(s3Pin_, LOW);

    delay(100);

    initialized_ = true;

    Serial.println("[TCS3200] Initialized");
    Serial.printf(
        "[TCS3200] S0=%u S1=%u S2=%u S3=%u OUT=%u\n",
        s0Pin_,
        s1Pin_,
        s2Pin_,
        s3Pin_,
        outPin_
    );

    return true;
}

bool TCS3200Driver::readFrequency(
    bool s2,
    bool s3,
    uint32_t &frequency
)
{
    digitalWrite(s2Pin_, s2 ? HIGH : LOW);
    digitalWrite(s3Pin_, s3 ? HIGH : LOW);

    // Allow optical filter to settle
    delayMicroseconds(300);

    unsigned long highTime =
        pulseIn(outPin_, HIGH, timeoutUs_);

    if (highTime == 0)
        return false;

    unsigned long lowTime =
        pulseIn(outPin_, LOW, timeoutUs_);

    if (lowTime == 0)
        return false;

    unsigned long period = highTime + lowTime;

    if (period == 0)
        return false;

    frequency = 1000000UL / period;

    return true;
}

const char* TCS3200Driver::classifyColor(
    uint32_t red,
    uint32_t green,
    uint32_t blue,
    uint32_t clear
)
{
    if (clear == 0)
        return "UNKNOWN";

    // Normalize RGB against total RGB response
    uint64_t total =
        (uint64_t)red +
        (uint64_t)green +
        (uint64_t)blue;

    if (total == 0)
        return "UNKNOWN";

    float r = (float)red / total;
    float g = (float)green / total;
    float b = (float)blue / total;

    // Low light / black object
    if (clear < blackThreshold_)
        return "BLACK";

    // White: RGB components are relatively balanced
    float maxValue = max(r, max(g, b));
    float minValue = min(r, min(g, b));

    if ((maxValue - minValue) < 0.10f)
        return "WHITE";

    // Yellow: red and green dominate, blue is low
    if (
        r > 0.38f &&
        g > 0.30f &&
        b < 0.20f
    )
        return "YELLOW";

    // Red
    if (r > g && r > b)
        return "RED";

    // Green
    if (g > r && g > b)
        return "GREEN";

    // Blue
    if (b > r && b > g)
        return "BLUE";

    return "UNKNOWN";
}

bool TCS3200Driver::read(JsonObject out)
{
    if (!initialized_)
    {
        out["color"] = "UNKNOWN";
        return true;
    }

    uint32_t red = 0;
    uint32_t green = 0;
    uint32_t blue = 0;
    uint32_t clear = 0;

    // RED filter: S2 LOW, S3 LOW
    bool redOK = readFrequency(
        LOW, LOW, red
    );

    // GREEN filter: S2 HIGH, S3 HIGH
    bool greenOK = readFrequency(
        HIGH, HIGH, green
    );

    // BLUE filter: S2 LOW, S3 HIGH
    bool blueOK = readFrequency(
        LOW, HIGH, blue
    );

    // CLEAR filter: S2 HIGH, S3 LOW
    bool clearOK = readFrequency(
        HIGH, LOW, clear
    );

    if (!redOK || !greenOK || !blueOK || !clearOK)
    {
        out["color"] = "UNKNOWN";
        return true;
    }

    const char* detectedColor = classifyColor(
        red,
        green,
        blue,
        clear
    );

    out["color"] = detectedColor;

    return true;
}

const char* TCS3200Driver::type()
{
    return "TCS3200";
}
