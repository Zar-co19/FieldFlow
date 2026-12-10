#include "fieldflow_driver_ds18b20.h"
DS18B20Driver::DS18B20Driver() : oneWire_(nullptr), sensor_(nullptr), pin_(255), lastReadMs_(0), initialized_(false) {}
DS18B20Driver::~DS18B20Driver() { delete sensor_; delete oneWire_; sensor_=nullptr; oneWire_=nullptr; }
bool DS18B20Driver::begin(uint8_t pin) {
    delete sensor_; delete oneWire_; sensor_=nullptr; oneWire_=nullptr; pin_=pin; initialized_=false;
    if (pin_==255) return false; oneWire_=new OneWire(pin_); if(!oneWire_) return false;
    sensor_=new DallasTemperature(oneWire_); if(!sensor_) return false;
    sensor_->begin(); sensor_->setWaitForConversion(true); sensor_->setResolution(12);
    initialized_=sensor_->getDeviceCount()>0; lastReadMs_=0;
    Serial.printf("[DS18B20] GPIO=%u devices=%u\n", pin_, sensor_->getDeviceCount()); return initialized_;
}
bool DS18B20Driver::read(JsonObject out) {
    if(!initialized_ || !sensor_) return false; uint32_t now=millis(); if(lastReadMs_ && now-lastReadMs_<750) return false; lastReadMs_=now;
    sensor_->requestTemperatures(); float t=sensor_->getTempCByIndex(0);
    if(t==DEVICE_DISCONNECTED_C || t < -55.0f || t > 125.0f) { Serial.println("[DS18B20] Invalid/disconnected reading"); return false; }
    out["temperature"] = t; return true;
}
const char* DS18B20Driver::type() { return "DS18B20"; }
