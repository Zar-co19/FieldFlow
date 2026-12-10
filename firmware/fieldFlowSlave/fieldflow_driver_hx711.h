
#ifndef FIELDFLOW_DRIVER_HX711_H
#define FIELDFLOW_DRIVER_HX711_H

#include <Arduino.h>
#include <ArduinoJson.h>

#include "fieldflow_driver_base.h"

class HX711Driver : public FieldFlowDriverBase
{
public:
    bool begin(uint8_t pin) override;
    bool begin(JsonObject config) override;

    bool read(JsonObject out) override;
    const char* type() override;

    bool tare(uint8_t samples = 10);

private:
    uint8_t doutPin_;
    uint8_t sckPin_;

    bool initialized_;
    long offset_;

    static const unsigned long READ_TIMEOUT_MS = 500;

    bool waitReady();
    long readRaw();
};

#endif
