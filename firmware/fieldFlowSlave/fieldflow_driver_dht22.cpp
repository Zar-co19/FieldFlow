#include "fieldflow_driver_dht22.h"
#include <math.h>
FieldFlowDriverDHT22::FieldFlowDriverDHT22() : dht_(nullptr), pin_(255), lastReadMs_(0), initialized_(false) {}
FieldFlowDriverDHT22::~FieldFlowDriverDHT22() { delete dht_; dht_ = nullptr; }
bool FieldFlowDriverDHT22::begin(uint8_t pin) {
    delete dht_; dht_ = nullptr; pin_ = pin; initialized_ = false; lastReadMs_ = 0;
    if (pin_ == 255) return false;
    dht_ = new DHT(pin_, DHT22);
    if (!dht_) return false;
    dht_->begin(); delay(1500); initialized_ = true;
    Serial.printf("[DHT22] Initialized | GPIO=%u\n", pin_); return true;
}
bool FieldFlowDriverDHT22::read(JsonObject out) {
    if (!initialized_ || !dht_) return false;
    uint32_t now = millis(); if (lastReadMs_ && now - lastReadMs_ < 2000) return false; lastReadMs_ = now;
    float t = dht_->readTemperature(); float h = dht_->readHumidity();
    if (isnan(t) || isnan(h) || h < 0 || h > 100 || t < -40 || t > 80) { Serial.printf("[DHT22] Invalid reading GPIO=%u T=%.2f H=%.2f\n", pin_, t, h); return false; }
    out["temperature"] = t; out["humidity"] = h;
    return true;
}
const char* FieldFlowDriverDHT22::type() { return "DHT22"; }
