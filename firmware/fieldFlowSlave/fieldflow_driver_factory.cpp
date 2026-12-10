
#include "fieldflow_driver_factory.h"

// Existing drivers
#include "fieldflow_driver_dht11.h"
#include "fieldflow_driver_mq_analog.h"
#include "fieldflow_driver_hcsr501.h"
#include "fieldflow_driver_yfs201.h"

// Previously integrated drivers
#include "fieldflow_driver_jsnsr04t.h"
#include "fieldflow_driver_mfrc522.h"
#include "fieldflow_driver_pressure_1_2mpa.h"

// New drivers
#include "fieldflow_driver_bh1750.h"
#include "fieldflow_driver_hx711.h"
#include "fieldflow_driver_rain_3ch.h"

// Proximity sensor
#include "fieldflow_driver_sn04n.h"

#include "fieldflow_driver_flame_5ch.h"

#include "fieldflow_driver_bme280.h"

FieldFlowDriverBase* fieldflowCreateDriver(
    const String& sensorType,
    uint8_t pin
)
{
    (void)pin;

    // BASIC SENSOR DRIVERS

    if (sensorType == "DHT11")
        return new FieldFlowDriverDHT11();

    if (sensorType == "MQ_ANALOG")
        return new MQAnalogDriver();

    if (sensorType == "HCSR501DRIVER")
        return new HCSR501Driver();

    if (sensorType == "YFS201")
        return new YFS201Driver();

    // DIGITAL / PROXIMITY DRIVERS

    // ==================================================
    // DIGITAL / PROXIMITY DRIVERS
    // ==================================================

    if (
        sensorType == "SN04N" ||
        sensorType == "SN04O_NPN"
    )
    {
        return new SN04NDriver();
    }

    // MULTI-RESOURCE DRIVERS

    if (sensorType == "JSNSR04T")
        return new JSNSR04TDriver();

    if (sensorType == "HX711")
        return new HX711Driver();

    if (sensorType == "RAIN_3CH")
        return new Rain3ChannelDriver();

    // SPI DRIVERS

    if (sensorType == "MFRC522")
        return new MFRC522Driver();

    // I2C DRIVERS

    if (sensorType == "BH1750")
        return new BH1750Driver();

    // ANALOG DRIVERS

    if (sensorType == "PRESSURE_1_2MPA")
        return new Pressure12MPaDriver();

    if (sensorType == "FLAME_5CH")
    {
        return new Flame5CHDriver();
    }

    if (sensorType == "BME280")
    {
        return new BME280Driver();
    }

    // UNKNOWN DRIVER

    Serial.printf(
        "[DRIVER FACTORY] Unsupported driver: %s\n",
        sensorType.c_str()
    );

    return nullptr;
}