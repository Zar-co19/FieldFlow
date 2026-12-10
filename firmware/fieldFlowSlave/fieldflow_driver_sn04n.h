
#ifndef FIELDFLOW_DRIVER_SN04N_H
#define FIELDFLOW_DRIVER_SN04N_H

#include "fieldflow_driver_base.h"

class SN04NDriver : public FieldFlowDriverBase
{
public:
    SN04NDriver();

    bool begin(uint8_t pin) override;
    bool read(JsonObject out) override;
    const char* type() override;

private:
    uint8_t pinNumber_;
    bool initialized_;
};

#endif
