
#include "fieldflow_driver_yfs201.h"

YFS201Driver::YFS201Driver() {
}

YFS201Driver::~YFS201Driver() {
    if (initialized_) {
        detachInterrupt(digitalPinToInterrupt(pin_));
        initialized_ = false;
    }
}

//======================================================
// INTERRUPT SERVICE ROUTINE
//======================================================

void IRAM_ATTR YFS201Driver::pulseISR(void* arg) {
    YFS201Driver* self = static_cast<YFS201Driver*>(arg);

    if (self == nullptr) {
        return;
    }

    portENTER_CRITICAL_ISR(&self->mux_);
    self->pulseCount_++;
    portEXIT_CRITICAL_ISR(&self->mux_);
}

//======================================================
// INITIALIZATION
//======================================================

bool YFS201Driver::begin(uint8_t pin) {
    if (pin == 255 || pin >= SOC_GPIO_PIN_COUNT) {
        Serial.printf("[YFS201] Invalid GPIO: %u\n", pin);
        return false;
    }

    if (initialized_) {
        detachInterrupt(digitalPinToInterrupt(pin_));
        initialized_ = false;
    }

    pin_ = pin;

    portENTER_CRITICAL(&mux_);
    pulseCount_ = 0;
    portEXIT_CRITICAL(&mux_);

    totalPulseCount_ = 0;
    totalLiters_ = 0.0f;
    lastReadMs_ = millis();

    pinMode(pin_, INPUT_PULLUP);

    // Callback menerima objek driver yang benar.
    attachInterruptArg(
        digitalPinToInterrupt(pin_),
        pulseISR,
        this,
        FALLING
    );

    initialized_ = true;

    Serial.printf(
        "[YFS201] Ready | GPIO=%u | INPUT_PULLUP | FALLING\n",
        pin_
    );

    return true;
}

//======================================================
// READ SENSOR
//======================================================

bool YFS201Driver::read(JsonObject out) {
    if (!initialized_) {
        return false;
    }

    const uint32_t now = millis();
    const uint32_t elapsedMs = now - lastReadMs_;

    if (elapsedMs == 0) {
        return false;
    }

    uint32_t pulses;

    // Ambil pulsa secara atomik agar ISR tidak beradu
    // dengan proses pembacaan dan reset counter.
    portENTER_CRITICAL(&mux_);
    pulses = pulseCount_;
    pulseCount_ = 0;
    portEXIT_CRITICAL(&mux_);

    lastReadMs_ = now;
    totalPulseCount_ += pulses;

    const float elapsedSeconds =
        static_cast<float>(elapsedMs) / 1000.0f;

    // Frekuensi pulsa / 7.5 menghasilkan L/min.
    const float flowRateLpm =
        (static_cast<float>(pulses) / elapsedSeconds) / 7.5f;

    totalLiters_ +=
        static_cast<float>(pulses) / PULSES_PER_LITER;

    out["flow_rate"] = flowRateLpm;
    out["total_volume"] = totalLiters_;
    out["pulse_count"] = pulses;


    return true;
}

//======================================================
// DRIVER TYPE
//======================================================

const char* YFS201Driver::type() {
    return "YFS201";
}
