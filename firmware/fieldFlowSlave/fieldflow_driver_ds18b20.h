#ifndef FIELDFLOW_DRIVER_DS18B20_H
#define FIELDFLOW_DRIVER_DS18B20_H
#include "fieldflow_driver_base.h"
#include <OneWire.h>
#include <DallasTemperature.h>
class DS18B20Driver : public FieldFlowDriverBase {
public:
    DS18B20Driver(); ~DS18B20Driver() override;
    bool begin(uint8_t pin) override; bool read(JsonObject out) override; const char* type() override;
private:
    OneWire* oneWire_; DallasTemperature* sensor_; uint8_t pin_; uint32_t lastReadMs_; bool initialized_;
};
#endif
