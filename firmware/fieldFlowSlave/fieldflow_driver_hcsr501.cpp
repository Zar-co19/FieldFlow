
#include "fieldflow_driver_hcsr501.h"

HCSR501Driver::HCSR501Driver()
{
    pinNumber = 255;
    initialized = false;
}

bool HCSR501Driver::begin(uint8_t pin)
{
    // Pin berasal dari resolver port runtime,
    // bukan dari GPIO yang ditentukan di driver.
    if (pin == 255)
    {
        initialized = false;
        return false;
    }

    pinNumber = pin;

    pinMode(pinNumber, INPUT);

    initialized = true;
    return true;
}

bool HCSR501Driver::read(JsonObject out)
{
    if (!initialized)
    {
        return false;
    }

    const bool motionDetected = (digitalRead(pinNumber) == HIGH);

    // Harus sama dengan output metadata Desktop.
    out["state"] = motionDetected;

    return true;
}

const char* HCSR501Driver::type()
{
    return "HCSR501DRIVER";
}

