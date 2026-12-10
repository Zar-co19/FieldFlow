
#include "fieldflow_driver_pressure_1_2mpa.h"

bool Pressure12MPaDriver::begin(uint8_t pin)
{
    pin_ = pin;

    pinMode(pin_, INPUT);

    analogReadResolution(12);

    analogSetPinAttenuation(
        pin_,
        ADC_11db
    );

    initialized_ = true;

    return true;
}

bool Pressure12MPaDriver::read(JsonObject out)
{
    if (!initialized_)
    {
        out["valid"] = false;
        out["status"] = "driver_not_ready";

        return false;
    }

    uint32_t milliVoltSum = 0;

    for (uint8_t i = 0; i < SAMPLE_COUNT; i++)
    {
        milliVoltSum += analogReadMilliVolts(pin_);
    }

    float adcVoltage =
        (static_cast<float>(milliVoltSum) /
         SAMPLE_COUNT) / 1000.0f;

    // Menghitung tegangan sebelum voltage divider.
    float sensorVoltage =
        adcVoltage *
        (R1_OHMS + R2_OHMS) /
        R2_OHMS;

    // Asumsi sensor:
    // 0.5 V = 0 MPa
    // 4.5 V = 1.2 MPa

    float rawPressure =
        ((sensorVoltage - SENSOR_V_MIN) /
         (SENSOR_V_MAX - SENSOR_V_MIN)) *
        PRESSURE_MAX_MPA;

    bool voltageInRange =
        sensorVoltage >= SENSOR_V_MIN - 0.15f &&
        sensorVoltage <= SENSOR_V_MAX + 0.15f;

    float pressure = rawPressure;

    if (pressure < 0.0f)
        pressure = 0.0f;

    if (pressure > PRESSURE_MAX_MPA)
        pressure = PRESSURE_MAX_MPA;

    out["valid"] = voltageInRange;

    out["status"] =
        voltageInRange ? "ok" : "voltage_out_of_range";

    out["adc_voltage_v"] = adcVoltage;
    out["sensor_voltage_v"] = sensorVoltage;

    out["pressure_mpa"] = pressure;
    out["pressure_bar"] = pressure * 10.0f;

    return true;
}

const char* Pressure12MPaDriver::type()
{
    return "PRESSURE_1_2MPA";
}
