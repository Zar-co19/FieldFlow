
#ifndef FIELDFLOW_DRIVER_RAIN_3CH_H
#define FIELDFLOW_DRIVER_RAIN_3CH_H

#include <Arduino.h>
#include <ArduinoJson.h>
#include "fieldflow_driver_base.h"

class Rain3ChannelDriver : public FieldFlowDriverBase
{
public:
    bool begin(uint8_t pin) override;
    bool begin(JsonObject config) override;

    bool read(JsonObject out) override;
    const char* type() override;

private:
    uint8_t channelPins_[3];
    bool initialized_;

    static constexpr uint8_t SAMPLE_COUNT = 8;

    uint16_t readAverage(uint8_t pin);
};

#endif
