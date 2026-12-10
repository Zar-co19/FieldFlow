#include "fieldflow_pcf8574.h"

#include "fieldflow_logger.h"

#include <Wire.h>

//======================================================
// PCF8574 OUTPUT CACHE
//======================================================
//
// PCF8574 memiliki 8-bit I/O.
//
// Kita simpan state terakhir setiap address agar ketika
// satu channel diubah, channel lain tidak ikut berubah.
//
//======================================================

struct Pcf8574Runtime
{
    uint8_t address;
    uint8_t output;
    bool initialized;
};

static Pcf8574Runtime pcfRegistry[8];

//======================================================
// FIND ADDRESS
//======================================================

static int findPcf8574(
    uint8_t address
)
{
    for(uint8_t i = 0; i < 8; i++)
    {
        if(!pcfRegistry[i].initialized)
            continue;

        if(pcfRegistry[i].address == address)
            return i;
    }

    return -1;
}

//======================================================
// CREATE / REGISTER ADDRESS
//======================================================

static int registerPcf8574(
    uint8_t address
)
{
    int existing = findPcf8574(address);

    if(existing >= 0)
        return existing;

    for(uint8_t i = 0; i < 8; i++)
    {
        if(!pcfRegistry[i].initialized)
        {
            pcfRegistry[i].address = address;

            //================================================
            // PCF8574 POR condition:
            // I/O starts HIGH / input-like.
            //
            // Untuk FieldFlow relay runtime kita gunakan
            // cache HIGH sebagai kondisi awal hardware.
            //================================================

            pcfRegistry[i].output = 0xFF;

            pcfRegistry[i].initialized = true;

            return i;
        }
    }

    return -1;
}

//======================================================
// BEGIN
//======================================================

void fieldflowPcf8574Begin()
{
    Wire.begin(
        FIELDFLOW_I2C_SDA,
        FIELDFLOW_I2C_SCL
    );

    Wire.setClock(100000);

    for(uint8_t i = 0; i < 8; i++)
    {
        pcfRegistry[i].address = 0;
        pcfRegistry[i].output = 0xFF;
        pcfRegistry[i].initialized = false;
    }

    fieldflowLogInfo(
        "PCF8574 I2C driver ready"
    );

    Serial.print("[I2C] SDA : GPIO ");
    Serial.println(FIELDFLOW_I2C_SDA);

    Serial.print("[I2C] SCL : GPIO ");
    Serial.println(FIELDFLOW_I2C_SCL);

    Serial.println("[I2C] PCF8574 address range : 0x20 - 0x27");
}

//======================================================
// CHECK DEVICE
//======================================================

bool fieldflowPcf8574Available(
    uint8_t address
)
{
    if(address < PCF8574_MIN_ADDRESS)
        return false;

    if(address > PCF8574_MAX_ADDRESS)
        return false;

    Wire.beginTransmission(address);

    uint8_t error = Wire.endTransmission();

    return error == 0;
}

//======================================================
// WRITE BYTE
//======================================================

bool fieldflowPcf8574WriteByte(
    uint8_t address,
    uint8_t value
)
{
    if(address < PCF8574_MIN_ADDRESS)
        return false;

    if(address > PCF8574_MAX_ADDRESS)
        return false;

    int idx = registerPcf8574(address);

    if(idx < 0)
    {
        fieldflowLogWarn(
            "PCF8574 registry full"
        );

        return false;
    }

    Wire.beginTransmission(address);

    Wire.write(value);

    uint8_t error = Wire.endTransmission();

    if(error != 0)
    {
        Serial.print("[I2C] PCF8574 WRITE ERROR addr=0x");
        Serial.println(address, HEX);

        return false;
    }

    pcfRegistry[idx].output = value;

    return true;
}

//======================================================
// WRITE CHANNEL
//======================================================

bool fieldflowPcf8574Write(
    uint8_t address,
    uint8_t channel,
    bool state
)
{
    if(channel > 7)
    {
        fieldflowLogWarn(
            "PCF8574 invalid channel"
        );

        return false;
    }

    int idx = registerPcf8574(address);

    if(idx < 0)
    {
        fieldflowLogWarn(
            "PCF8574 registry full"
        );

        return false;
    }

    uint8_t value =
        pcfRegistry[idx].output;

    if(state)
        value |= (1 << channel);
    else
        value &= ~(1 << channel);

    return fieldflowPcf8574WriteByte(
        address,
        value
    );
}

//======================================================
// READ BYTE
//======================================================

bool fieldflowPcf8574Read(
    uint8_t address,
    uint8_t &value
)
{
    if(address < PCF8574_MIN_ADDRESS)
        return false;

    if(address > PCF8574_MAX_ADDRESS)
        return false;

    Wire.requestFrom(
        (int)address,
        1
    );

    if(Wire.available() < 1)
        return false;

    value = Wire.read();

    return true;
}

//======================================================
// READ CHANNEL
//======================================================

bool fieldflowPcf8574ReadChannel(
    uint8_t address,
    uint8_t channel,
    bool &state
)
{
    if(channel > 7)
        return false;

    uint8_t value = 0;

    if(!fieldflowPcf8574Read(
        address,
        value
    ))
    {
        return false;
    }

    state =
        (value & (1 << channel)) != 0;

    return true;
}

//======================================================
// GET OUTPUT CACHE
//======================================================

uint8_t fieldflowPcf8574GetOutput(
    uint8_t address
)
{
    int idx = findPcf8574(address);

    if(idx < 0)
        return 0xFF;

    return pcfRegistry[idx].output;
}

void fieldflowPcf8574Scan()
{
    Serial.println();
    Serial.println("==============================");
    Serial.println("FIELD FLOW I2C SCANNER");
    Serial.println("==============================");

    uint8_t found = 0;

    for(uint8_t address = 0x20;
        address <= 0x27;
        address++)
    {
        if(fieldflowPcf8574Available(address))
        {
            Serial.print("[I2C] FOUND : 0x");

            if(address < 0x10)
                Serial.print("0");

            Serial.println(
                address,
                HEX
            );

            found++;
        }
    }

    if(found == 0)
    {
        Serial.println(
            "[I2C] No PCF8574 found"
        );
    }
    else
    {
        Serial.print(
            "[I2C] PCF8574 FOUND = "
        );

        Serial.println(found);
    }

    Serial.println("==============================");
}