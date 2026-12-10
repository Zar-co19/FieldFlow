
#include "fieldflow_driver_jsnsr04t.h"

// ==================================================
// INITIALIZATION
// ==================================================

bool JSNSR04TDriver::begin(uint8_t pin)
{
    (void)pin;

    initialized_ = false;

    Serial.println(
        "[JSNSR04T] Multi-resource configuration required"
    );

    return false;
}


// ==================================================
// MULTI-RESOURCE INITIALIZATION
// ==================================================

bool JSNSR04TDriver::begin(JsonObject config)
{
    initialized_ = false;

    JsonObject resources =
        config["resources"].as<JsonObject>();

    if (resources.isNull())
    {
        Serial.println("[JSNSR04T] ERROR: Resources missing");
        return false;
    }

    JsonObject trigger =
        resources["trigger"].as<JsonObject>();

    JsonObject echo =
        resources["echo"].as<JsonObject>();

    if (trigger.isNull() || echo.isNull())
    {
        Serial.println("[JSNSR04T] ERROR: Trigger/Echo missing");
        return false;
    }

    trigPin_ = trigger["gpio"] | 255;
    echoPin_ = echo["gpio"] | 255;

    if (trigPin_ == 255 || echoPin_ == 255)
    {
        Serial.println("[JSNSR04T] ERROR: Invalid GPIO");
        return false;
    }

    if (trigPin_ == echoPin_)
    {
        Serial.println("[JSNSR04T] ERROR: Duplicate GPIO");
        return false;
    }

    pinMode(trigPin_, OUTPUT);
    digitalWrite(trigPin_, LOW);

    pinMode(echoPin_, INPUT);

    initialized_ = true;

    Serial.println("[JSNSR04T] Initialized successfully");

    Serial.printf(
        "[JSNSR04T] TRIGGER=%u ECHO=%u\n",
        trigPin_,
        echoPin_
    );

    return true;
}


// ==================================================
// DISTANCE READING
// ==================================================

bool JSNSR04TDriver::read(JsonObject out)
{
    if (!initialized_)
    {
        out["distance_cm"] = nullptr;
        return true;
    }

    // Trigger ultrasonic pulse
    digitalWrite(trigPin_, LOW);
    delayMicroseconds(3);

    digitalWrite(trigPin_, HIGH);
    delayMicroseconds(10);

    digitalWrite(trigPin_, LOW);

    // Read echo duration
    unsigned long echoUs =
        pulseIn(echoPin_, HIGH, TIMEOUT_US);

    // No echo received
    if (echoUs == 0)
    {
        out["distance_cm"] = nullptr;
        return true;
    }

    // Convert echo duration to centimeters
    float distanceCm =
        static_cast<float>(echoUs) / 58.0f;

    // Single output variable
    out["distance_cm"] = distanceCm;

    return true;
}


// ==================================================
// DRIVER TYPE
// ==================================================

const char* JSNSR04TDriver::type()
{
    return "JSNSR04T";
}
