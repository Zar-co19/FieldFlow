#include "fieldflow_driver_soil_moisture.h"
#include <Arduino.h>
bool SoilMoistureDriver::begin(uint8_t pin) {
    if (pin == 255) return false; pin_ = pin; pinMode(pin_, INPUT); analogReadResolution(12);
    Serial.printf("[SOIL] Initialized | GPIO=%u | ADC 12-bit\n", pin_); return true;
}
bool SoilMoistureDriver::read(JsonObject out) {
    if (pin_ == 255) return false;
    uint32_t sum = 0; constexpr uint8_t N = 8;
    for (uint8_t i=0; i<N; ++i) { sum += analogRead(pin_); delayMicroseconds(250); }
    uint16_t raw = sum / N; uint32_t mv = analogReadMilliVolts(pin_);
    out["raw"] = raw; out["voltage_mv"] = mv;
    // Calibration must be configured from measured dry/wet raw values.
    out["moisture_percent"] = nullptr;
    return true;
}
const char* SoilMoistureDriver::type() { return "SOIL_MOISTURE_V2"; }
