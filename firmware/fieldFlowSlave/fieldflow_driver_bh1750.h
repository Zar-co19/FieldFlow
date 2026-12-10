
#ifndef FIELDFLOW_DRIVER_BH1750_H
#define FIELDFLOW_DRIVER_BH1750_H

#include <Arduino.h>
#include <ArduinoJson.h>
#include <Wire.h>

#include "fieldflow_driver_base.h"

class BH1750Driver : public FieldFlowDriverBase
{
public:
    bool begin(uint8_t pin) override;
    bool begin(JsonObject config) override;

    bool read(JsonObject out) override;
    const char* type() override;

private:
    uint8_t address_;
    bool initialized_;

    bool writeCommand(uint8_t command);
};

#endif
