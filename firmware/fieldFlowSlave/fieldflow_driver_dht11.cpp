
#include "fieldflow_driver_dht11.h"
#include <math.h>

FieldFlowDriverDHT11::FieldFlowDriverDHT11()
    : dht(nullptr),
      pinNumber(255),
      lastReadMs(0),
      initialized(false)
{
}

FieldFlowDriverDHT11::~FieldFlowDriverDHT11()
{
    delete dht;
    dht = nullptr;
}

bool FieldFlowDriverDHT11::begin(uint8_t pin)
{
    // Hindari kebocoran objek jika begin dipanggil ulang.
    delete dht;
    dht = nullptr;

    pinNumber = pin;
    initialized = false;
    lastReadMs = millis() - 1000;

    dht = new DHT(pinNumber, DHT11);

    if (dht == nullptr)
    {
        Serial.println("[DHT11] ERROR: allocation failed");
        return false;
    }

    dht->begin();

    initialized = true;

    Serial.printf(
        "[DHT11] Initialized | GPIO=%u\n",
        pinNumber
    );

    return true;
}

bool FieldFlowDriverDHT11::read(JsonObject out)
{
    if (!initialized || dht == nullptr)
    {
        Serial.println("[DHT11] Read failed: not initialized");
        return false;
    }

    // DHT11 tidak ideal dibaca terlalu sering.
    const uint32_t now = millis();

    if (now - lastReadMs < 1000)
    {
        Serial.println("[DHT11] Internal guard: acquisition called before minimum interval");
        return false;
    }

    lastReadMs = now;

    const float h = dht->readHumidity();
    const float t = dht->readTemperature();

    if (isnan(t) || isnan(h))
    {
        Serial.printf(
            "[DHT11] Invalid reading | GPIO=%u | T=%.2f | H=%.2f\n",
            pinNumber,
            t,
            h
        );

        return false;
    }

    out["temperature"] = t;
    out["humidity"] = h;

    Serial.printf(
        "[DHT11] OK | GPIO=%u | T=%.1f C | H=%.1f %%\n",
        pinNumber,
        t,
        h
    );

    return true;
}

const char* FieldFlowDriverDHT11::type()
{
    return "DHT11";
}
