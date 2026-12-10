
#ifndef FIELDFLOW_DRIVER_HCSR501_H
#define FIELDFLOW_DRIVER_HCSR501_H

#include "fieldflow_driver_base.h"

class HCSR501Driver : public FieldFlowDriverBase
{
public:
    HCSR501Driver();

    bool begin(uint8_t pin) override;

    bool read(JsonObject out) override;

    const char* type() override;

private:
    uint8_t pinNumber;
    bool initialized;
};

#endif
