#include "fieldflow_driver_bme680.h"
#include <Wire.h>
BME680Driver::BME680Driver() : initialized_(false), lastReadMs_(0) {}
bool BME680Driver::begin(uint8_t) {
    Wire.begin(8, 9); initialized_=sensor_.begin(0x77); if(!initialized_) initialized_=sensor_.begin(0x76);
    if(!initialized_) { Serial.println("[BME680] Not found at I2C 0x77 or 0x76"); return false; }
    sensor_.setTemperatureOversampling(BME680_OS_8X); sensor_.setHumidityOversampling(BME680_OS_2X); sensor_.setPressureOversampling(BME680_OS_4X); sensor_.setIIRFilterSize(BME680_FILTER_SIZE_3); sensor_.setGasHeater(320, 150);
    lastReadMs_=0; Serial.println("[BME680] Initialized on I2C"); return true;
}
bool BME680Driver::read(JsonObject out) {
    if(!initialized_) return false; uint32_t now=millis(); if(lastReadMs_ && now-lastReadMs_<1000) return false; lastReadMs_=now;
    if(!sensor_.performReading()) { Serial.println("[BME680] performReading failed"); return false; }
    out["temperature_c"]=sensor_.temperature; out["humidity_percent"]=sensor_.humidity; out["pressure_hpa"]=sensor_.pressure/100.0f; out["gas_resistance_ohm"]=sensor_.gas_resistance;
    return true;
}
const char* BME680Driver::type() { return "BME680"; }
