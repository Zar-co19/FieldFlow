
#ifndef FIELDFLOW_DRIVER_BME280_H
#define FIELDFLOW_DRIVER_BME280_H

#include <Arduino.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_BME280.h>

#include "fieldflow_driver_base.h"

class BME280Driver : public FieldFlowDriverBase
{
public:
    BME280Driver();

    bool begin(uint8_t pin) override;
    bool begin(JsonObject config) override;

    bool read(JsonObject out) override;
    const char* type() override;

private:
    Adafruit_BME280 sensor_;

    bool initialized_;
    uint8_t address_;

    uint32_t lastReadMs_;
};

#endif
