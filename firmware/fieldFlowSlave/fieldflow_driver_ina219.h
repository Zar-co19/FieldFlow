#ifndef FIELDFLOW_DRIVER_INA219_H
#define FIELDFLOW_DRIVER_INA219_H
#include "fieldflow_driver_base.h"
#include <Adafruit_INA219.h>
class INA219Driver : public FieldFlowDriverBase {
public: INA219Driver(); bool begin(uint8_t pin) override; bool read(JsonObject out) override; const char* type() override;
private: Adafruit_INA219 sensor_; bool initialized_; uint32_t lastReadMs_;
};
#endif
