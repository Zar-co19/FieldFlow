
#include "fieldflow_driver_bme280.h"

BME280Driver::BME280Driver()
{
    initialized_ = false;
    address_ = 0x76;
    lastReadMs_ = 0;
}

// ==================================================
// INITIALIZATION
// ==================================================

bool BME280Driver::begin(uint8_t pin)
{
    (void)pin;

    initialized_ = false;

    // Mengikuti konfigurasi bus pada BME680
    // SDA = GPIO 8, SCL = GPIO 9
    Wire.begin(8, 9);

    Serial.println("[BME280] Scanning I2C address...");

    // Coba alamat default 0x76
    address_ = 0x76;

    initialized_ = sensor_.begin(
        address_,
        &Wire
    );

    // Jika tidak ditemukan, coba 0x77
    if (!initialized_)
    {
        address_ = 0x77;

        initialized_ = sensor_.begin(
            address_,
            &Wire
        );
    }

    if (!initialized_)
    {
        Serial.println(
            "[BME280] ERROR: Sensor not found at 0x76 or 0x77"
        );

        return false;
    }

    // Sampling configuration
    sensor_.setSampling(
        Adafruit_BME280::MODE_NORMAL,
        Adafruit_BME280::SAMPLING_X2,   // Temperature
        Adafruit_BME280::SAMPLING_X16,  // Pressure
        Adafruit_BME280::SAMPLING_X1,   // Humidity
        Adafruit_BME280::FILTER_X16,
        Adafruit_BME280::STANDBY_MS_500
    );

    lastReadMs_ = 0;

    Serial.println("[BME280] Initialized successfully");

    Serial.printf(
        "[BME280] I2C Address: 0x%02X\n",
        address_
    );

    Serial.println("[BME280] SDA=GPIO8 SCL=GPIO9");

    return true;
}

// ==================================================
// CONFIGURATION INTERFACE
// ==================================================

bool BME280Driver::begin(JsonObject config)
{
    JsonObject bus =
        config["bus"].as<JsonObject>();

    if (!bus.isNull())
    {
        address_ = bus["address"] | 0x76;
    }
    else
    {
        address_ = config["parameters"]["address"] | 0x76;
    }

    if (address_ != 0x76 && address_ != 0x77)
    {
        Serial.println("[BME280] ERROR: Invalid I2C address");
        return false;
    }

    return begin(255);
}

// ==================================================
// SENSOR READING
// ==================================================

bool BME280Driver::read(JsonObject out)
{
    if (!initialized_)
    {
        return false;
    }

    float temperature =
        sensor_.readTemperature();

    float humidity =
        sensor_.readHumidity();

    float pressure =
        sensor_.readPressure() / 100.0f;

    if (
        isnan(temperature) ||
        isnan(humidity) ||
        isnan(pressure)
    )
    {
        Serial.println("[BME280] ERROR: Invalid sensor reading");
        return false;
    }

    // Main runtime values
    out["temperature_c"] = temperature;
    out["humidity_percent"] = humidity;
    out["pressure_hpa"] = pressure;

    return true;
}

// ==================================================
// DRIVER TYPE
// ==================================================

const char* BME280Driver::type()
{
    return "BME280";
}
