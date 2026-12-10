#ifndef FIELDFLOW_DRIVER_SOIL_MOISTURE_H
#define FIELDFLOW_DRIVER_SOIL_MOISTURE_H
#include "fieldflow_driver_base.h"
class SoilMoistureDriver : public FieldFlowDriverBase {
public:
    bool begin(uint8_t pin) override;
    bool read(JsonObject out) override;
    const char* type() override;
private:
    uint8_t pin_ = 255;
};
#endif
