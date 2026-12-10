
#ifndef FIELDFLOW_DRIVER_TCS3200_H
#define FIELDFLOW_DRIVER_TCS3200_H

#include <Arduino.h>
#include <ArduinoJson.h>
#include "fieldflow_driver_base.h"

class TCS3200Driver : public FieldFlowDriverBase
{
public:
    TCS3200Driver();

    bool begin(uint8_t pin) override;
    bool begin(JsonObject config) override;
    bool read(JsonObject out) override;
    const char* type() override;

private:
    uint8_t s0Pin_;
    uint8_t s1Pin_;
    uint8_t s2Pin_;
    uint8_t s3Pin_;
    uint8_t outPin_;

    bool initialized_;

    unsigned long timeoutUs_;
    uint32_t blackThreshold_;

    bool readFrequency(
        bool s2,
        bool s3,
        uint32_t &frequency
    );

    const char* classifyColor(
        uint32_t red,
        uint32_t green,
        uint32_t blue,
        uint32_t clear
    );
};

#endif
