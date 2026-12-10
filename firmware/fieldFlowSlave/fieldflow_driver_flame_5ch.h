
#ifndef FIELDFLOW_DRIVER_FLAME_5CH_H
#define FIELDFLOW_DRIVER_FLAME_5CH_H

#include "fieldflow_driver_base.h"

class Flame5CHDriver : public FieldFlowDriverBase
{
public:
    Flame5CHDriver();

    bool begin(uint8_t pin) override;
    bool begin(JsonObject config) override;

    bool read(JsonObject out) override;

    const char* type() override;

private:
    uint8_t pins_[5];

    bool initialized_;
    bool activeLow_;

    bool readChannel(uint8_t channel);
};

#endif
