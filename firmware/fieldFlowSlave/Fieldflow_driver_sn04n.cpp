
#include "fieldflow_driver_sn04n.h"

SN04NDriver::SN04NDriver()
{
    pinNumber_ = 255;
    initialized_ = false;
}

bool SN04NDriver::begin(uint8_t pin)
{
    if (pin == 255)
    {
        initialized_ = false;

        Serial.println("[SN04N] ERROR: Invalid GPIO");

        return false;
    }

    pinNumber_ = pin;

    // NPN NO:
    // Output LOW = metal detected
    // Output HIGH = no metal detected
    pinMode(pinNumber_, INPUT_PULLUP);

    initialized_ = true;

    Serial.println("[SN04N] Initialized");

    Serial.printf(
        "[SN04N] GPIO=%u | NPN NO | Active LOW\n",
        pinNumber_
    );

    return true;
}

bool SN04NDriver::read(JsonObject out)
{
    if (!initialized_)
    {
        return false;
    }

    bool detected =
        (digitalRead(pinNumber_) == LOW);

    // Main output for FieldFlow Runtime
    out["detected"] = detected;

    return true;
}

const char* SN04NDriver::type()
{
    return "SN04N";
}
