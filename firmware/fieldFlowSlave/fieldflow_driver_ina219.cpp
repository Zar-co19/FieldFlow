#include "fieldflow_driver_ina219.h"
#include <Wire.h>
INA219Driver::INA219Driver() : initialized_(false), lastReadMs_(0) {}
bool INA219Driver::begin(uint8_t) {
    Wire.begin(8, 9); initialized_=sensor_.begin(); lastReadMs_=0;
    if(initialized_) Serial.println("[INA219] Initialized at I2C address 0x40"); else Serial.println("[INA219] Not found; check SDA=GPIO8 SCL=GPIO9 and address");
    return initialized_;
}
bool INA219Driver::read(JsonObject out) {
    if(!initialized_) return false; uint32_t now=millis(); if(lastReadMs_ && now-lastReadMs_<200) return false; lastReadMs_=now;
    float busV=sensor_.getBusVoltage_V(); float shuntMv=sensor_.getShuntVoltage_mV(); float currentMa=sensor_.getCurrent_mA(); float powerMw=sensor_.getPower_mW();
    if(!isfinite(busV) || !isfinite(currentMa) || busV < 0) return false;
    out["bus_voltage_v"]=busV; out["shunt_voltage_mv"]=shuntMv; out["current_ma"]=currentMa; out["power_mw"]=powerMw; out["load_voltage_v"]=busV + shuntMv/1000.0f; return true;
}
const char* INA219Driver::type() { return "INA219"; }
