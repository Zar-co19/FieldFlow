
#pragma once

#include <Arduino.h>
#include <ArduinoJson.h>
#include "fieldflow_driver_base.h"

class YFS201Driver : public FieldFlowDriverBase {
public:
    YFS201Driver();
    ~YFS201Driver() override;

    bool begin(uint8_t pin) override;
    bool read(JsonObject out) override;
    const char* type() override;

private:
    static void IRAM_ATTR pulseISR(void* arg);

    uint8_t pin_ = 255;

    volatile uint32_t pulseCount_ = 0;
    uint32_t totalPulseCount_ = 0;

    uint32_t lastReadMs_ = 0;
    float totalLiters_ = 0.0f;

    bool initialized_ = false;

    portMUX_TYPE mux_ = portMUX_INITIALIZER_UNLOCKED;

    static constexpr float PULSES_PER_LITER = 450.0f;
};
