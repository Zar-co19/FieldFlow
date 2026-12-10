#ifndef FIELDFLOW_DRIVER_DHT22_H
#define FIELDFLOW_DRIVER_DHT22_H
#include "fieldflow_driver_base.h"
#include <DHT.h>
class FieldFlowDriverDHT22 : public FieldFlowDriverBase {
public:
    FieldFlowDriverDHT22();
    ~FieldFlowDriverDHT22() override;
    bool begin(uint8_t pin) override;
    bool read(JsonObject out) override;
    const char* type() override;
private:
    DHT* dht_;
    uint8_t pin_;
    uint32_t lastReadMs_;
    bool initialized_;
};
#endif
