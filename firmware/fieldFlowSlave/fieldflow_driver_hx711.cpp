
#include "fieldflow_driver_hx711.h"

bool HX711Driver::begin(uint8_t pin)
{
    (void)pin;

    initialized_ = false;
    return false;
}

bool HX711Driver::begin(JsonObject config)
{
    JsonObject resources =
        config["resources"].as<JsonObject>();

    if (resources.isNull())
        return false;

    JsonObject dout =
        resources["dout"].as<JsonObject>();

    JsonObject sck =
        resources["sck"].as<JsonObject>();

    if (dout.isNull() || sck.isNull())
        return false;

    doutPin_ = dout["gpio"] | 255;
    sckPin_ = sck["gpio"] | 255;

    if (doutPin_ == 255 || sckPin_ == 255)
        return false;

    if (doutPin_ == sckPin_)
        return false;

    pinMode(doutPin_, INPUT);
    pinMode(sckPin_, OUTPUT);

    digitalWrite(sckPin_, LOW);

    offset_ = 0;
    initialized_ = true;

    return waitReady();
}

bool HX711Driver::waitReady()
{
    if (!initialized_)
        return false;

    unsigned long start = millis();

    while (digitalRead(doutPin_) == HIGH)
    {
        if (millis() - start >= READ_TIMEOUT_MS)
            return false;

        delay(1);
    }

    return true;
}

long HX711Driver::readRaw()
{
    if (!waitReady())
        return 0;

    uint32_t value = 0;

    noInterrupts();

    for (uint8_t i = 0; i < 24; i++)
    {
        digitalWrite(sckPin_, HIGH);
        delayMicroseconds(1);

        value = value << 1;

        if (digitalRead(doutPin_))
            value++;

        digitalWrite(sckPin_, LOW);
        delayMicroseconds(1);
    }

    // 25 pulsa clock:
    // Channel A, gain 128 untuk konversi berikutnya.
    digitalWrite(sckPin_, HIGH);
    delayMicroseconds(1);

    digitalWrite(sckPin_, LOW);
    delayMicroseconds(1);

    interrupts();

    // Sign extension 24-bit menjadi signed 32-bit.
    if (value & 0x800000UL)
        value |= 0xFF000000UL;

    return static_cast<int32_t>(value);
}

bool HX711Driver::tare(uint8_t samples)
{
    if (!initialized_ || samples == 0)
        return false;

    int64_t sum = 0;

    for (uint8_t i = 0; i < samples; i++)
    {
        if (!waitReady())
            return false;

        sum += readRaw();
    }

    offset_ =
        static_cast<long>(sum / samples);

    return true;
}

bool HX711Driver::read(JsonObject out)
{
    if (!initialized_)
    {
        out["valid"] = false;
        out["status"] = "driver_not_ready";
        return false;
    }

    if (!waitReady())
    {
        out["valid"] = false;
        out["status"] = "data_timeout";
        return false;
    }

    long raw = readRaw();

    out["valid"] = true;
    out["status"] = "ok";

    out["raw"] = raw;
    out["offset"] = offset_;
    out["net_raw"] = raw - offset_;

    return true;
}

const char* HX711Driver::type()
{
    return "HX711";
}
