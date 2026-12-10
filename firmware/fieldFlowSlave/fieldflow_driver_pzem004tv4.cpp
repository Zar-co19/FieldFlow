#include "fieldflow_driver_pzem004tv4.h"
#include <Arduino.h>
#include <math.h>

// Dedicated UART expansion J4 from schematic:
// UART1_RX = GPIO4, UART1_TX = GPIO5, UART1_CTRL = GPIO6.
// RS485 separately uses GPIO17/18 and must not be reused here.
PZEM004TV4Driver::PZEM004TV4Driver()
    : serial_(&Serial1), pzem_(nullptr), initialized_(false), rxPin_(4), txPin_(5)
{
}

PZEM004TV4Driver::~PZEM004TV4Driver()
{
    delete pzem_;
    pzem_ = nullptr;
}

bool PZEM004TV4Driver::begin(uint8_t pin)
{
    delete pzem_;
    pzem_ = nullptr;
    initialized_ = false;

    // The manifest's port="UART" resolves to dedicated UART RX GPIO4.
    // Keep the TX pin fixed to the matching dedicated TX GPIO5.
    rxPin_ = (pin == 255) ? 4 : pin;
    txPin_ = 5;

    serial_->begin(9600, SERIAL_8N1, rxPin_, txPin_);
    delay(100);

    pzem_ = new PZEM004Tv30(*serial_, rxPin_, txPin_);
    if (pzem_ == nullptr)
    {
        Serial.println("[PZEM004T_V4] Failed to allocate driver");
        return false;
    }

    initialized_ = true;
    Serial.printf("[PZEM004T_V4] UART1 dedicated RX=GPIO%u TX=GPIO%u baud=9600\n", rxPin_, txPin_);
    return true;
}

bool PZEM004TV4Driver::read(JsonObject out)
{
    if (!initialized_ || pzem_ == nullptr)
    {
        return false;
    }

    const float voltage = pzem_->voltage();
    const float current = pzem_->current();
    const float power = pzem_->power();
    const float energy = pzem_->energy();
    const float frequency = pzem_->frequency();
    const float powerFactor = pzem_->pf();

    if (!isfinite(voltage) || !isfinite(current) || !isfinite(power) ||
        !isfinite(energy) || !isfinite(frequency) || !isfinite(powerFactor))
    {
        Serial.println("[PZEM004T_V4] Read failed; check UART wiring, address, and AC input");
        return false;
    }

    out["voltage_v"] = voltage;
    out["current_a"] = current;
    out["power_w"] = power;
    out["energy_kwh"] = energy;
    out["frequency_hz"] = frequency;
    out["power_factor"] = powerFactor;
    return true;
}

const char* PZEM004TV4Driver::type()
{
    return "PZEM004T_V4";
}
