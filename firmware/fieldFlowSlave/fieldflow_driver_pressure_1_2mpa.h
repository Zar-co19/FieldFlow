
#ifndef FIELDFLOW_DRIVER_PRESSURE_1_2MPA_H
#define FIELDFLOW_DRIVER_PRESSURE_1_2MPA_H

#include <Arduino.h>
#include <ArduinoJson.h>

#include "fieldflow_driver_base.h"

class Pressure12MPaDriver : public FieldFlowDriverBase
{
public:
    bool begin(uint8_t pin) override;
    bool read(JsonObject out) override;
    const char* type() override;

private:
    uint8_t pin_;
    bool initialized_;

    static constexpr float R1_OHMS = 10000.0f;
    static constexpr float R2_OHMS = 20000.0f;

    static constexpr float SENSOR_V_MIN = 0.5f;
    static constexpr float SENSOR_V_MAX = 4.5f;

    static constexpr float PRESSURE_MAX_MPA = 1.2f;

    static constexpr uint8_t SAMPLE_COUNT = 12;
};

#endif
