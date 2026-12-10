
#include "fieldflow_driver_bh1750.h"

bool BH1750Driver::begin(uint8_t pin)
{
    // BH1750 menggunakan I2C, bukan GPIO tunggal.
    (void)pin;

    address_ = 0x23;

    // Gunakan bus Wire yang sudah diinisialisasi
    // oleh sistem utama.
    Wire.beginTransmission(address_);

    if (Wire.endTransmission() != 0)
    {
        initialized_ = false;
        return false;
    }

    initialized_ = writeCommand(0x01) &&
                   writeCommand(0x10);

    delay(180);

    return initialized_;
}


bool BH1750Driver::begin(JsonObject config)
{
    Serial.println("\n[BH1750] BEGIN DIAGNOSTIC");

    JsonObject bus =
        config["bus"].as<JsonObject>();

    address_ = 0x23;

    if (!bus.isNull())
    {
        address_ = bus["address"] | 0x23;
    }
    else
    {
        address_ = config["address"] | 0x23;
    }

    Serial.printf(
        "[BH1750] I2C Address: 0x%02X\n",
        address_
    );

    if (address_ != 0x23 && address_ != 0x5C)
    {
        Serial.println("[ERROR] Invalid I2C address!");
        return false;
    }

    Serial.println("[BH1750] Checking I2C device...");

    Wire.beginTransmission(address_);
    uint8_t error = Wire.endTransmission();

    Serial.printf(
        "[BH1750] I2C ACK result: %u\n",
        error
    );

    if (error != 0)
    {
        initialized_ = false;
        Serial.println("[ERROR] BH1750 not responding on I2C!");
        return false;
    }

    Serial.println("[BH1750] Device detected!");

    bool powerOn = writeCommand(0x01);

    Serial.printf(
        "[BH1750] Power ON: %s\n",
        powerOn ? "OK" : "FAILED"
    );

    bool measurementMode = writeCommand(0x10);

    Serial.printf(
        "[BH1750] Measurement Mode: %s\n",
        measurementMode ? "OK" : "FAILED"
    );

    initialized_ = powerOn && measurementMode;

    if (!initialized_)
    {
        Serial.println("[ERROR] BH1750 initialization failed!");
        return false;
    }

    delay(180);

    Serial.println("[BH1750] Initialized successfully!");
    Serial.println("[BH1750] END DIAGNOSTIC\n");

    return true;
}

bool BH1750Driver::writeCommand(uint8_t command)
{
    Wire.beginTransmission(address_);
    Wire.write(command);

    return Wire.endTransmission() == 0;
}

bool BH1750Driver::read(JsonObject out)
{
    if (!initialized_)
    {
        out["valid"] = false;
        out["status"] = "driver_not_ready";
        return false;
    }

    if (!writeCommand(0x10))
    {
        out["valid"] = false;
        out["status"] = "i2c_write_error";
        return false;
    }

    delay(180);

    Wire.requestFrom(
        static_cast<int>(address_),
        2
    );

    if (Wire.available() < 2)
    {
        out["valid"] = false;
        out["status"] = "i2c_read_error";
        return false;
    }

    uint16_t raw =
        (static_cast<uint16_t>(Wire.read()) << 8) |
        static_cast<uint16_t>(Wire.read());

    float lux =
        static_cast<float>(raw) / 1.2f;

    out["valid"] = true;
    out["status"] = "ok";
    out["raw"] = raw;
    out["lux"] = lux;
    out["unit"] = "lx";

    return true;
}

const char* BH1750Driver::type()
{
    return "BH1750";
}
