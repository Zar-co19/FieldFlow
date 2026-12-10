
#ifndef FIELDFLOW_DRIVER_DHT11_H
#define FIELDFLOW_DRIVER_DHT11_H

#include "fieldflow_driver_base.h"
#include <DHT.h>

class FieldFlowDriverDHT11 : public FieldFlowDriverBase
{
public:
    FieldFlowDriverDHT11();
    ~FieldFlowDriverDHT11() override;

    bool begin(uint8_t pin) override;
    bool read(JsonObject out) override;
    uint32_t recommendedIntervalMs() const override { return 1000; }
    const char* type() override;

private:
    DHT* dht;
    uint8_t pinNumber;
    uint32_t lastReadMs;
    bool initialized;
};

#endif
