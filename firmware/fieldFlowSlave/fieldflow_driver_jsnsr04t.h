
#ifndef FIELDFLOW_DRIVER_JSNSR04T_H
#define FIELDFLOW_DRIVER_JSNSR04T_H

#include <Arduino.h>
#include <ArduinoJson.h>

#include "fieldflow_driver_base.h"

class JSNSR04TDriver : public FieldFlowDriverBase
{
public:
    bool begin(uint8_t pin) override;
    bool begin(JsonObject config) override;

    bool read(JsonObject out) override;
    const char* type() override;

private:
    uint8_t trigPin_;
    uint8_t echoPin_;

    bool initialized_;

    static const unsigned long TIMEOUT_US = 30000UL;
};

#endif
