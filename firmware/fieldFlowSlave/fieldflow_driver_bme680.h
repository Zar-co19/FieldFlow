#ifndef FIELDFLOW_DRIVER_BME680_H
#define FIELDFLOW_DRIVER_BME680_H
#include "fieldflow_driver_base.h"
#include <Adafruit_BME680.h>
class BME680Driver : public FieldFlowDriverBase {
public: BME680Driver(); bool begin(uint8_t pin) override; bool read(JsonObject out) override; const char* type() override;
private: Adafruit_BME680 sensor_; bool initialized_; uint32_t lastReadMs_;
};
#endif
