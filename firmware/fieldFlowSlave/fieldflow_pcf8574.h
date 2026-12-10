#ifndef FIELDFLOW_PCF8574_H
#define FIELDFLOW_PCF8574_H

#include <Arduino.h>

//======================================================
// FIELD FLOW PCF8574 DRIVER
//======================================================
//
// I2C mapping dari PCB FieldFlow:
//
// SDA = GPIO 8
// SCL = GPIO 9
//
// PCF8574 address:
//
// 0x20 - 0x27
//
//======================================================

#define FIELDFLOW_I2C_SDA 8
#define FIELDFLOW_I2C_SCL 9

#define PCF8574_MIN_ADDRESS 0x20
#define PCF8574_MAX_ADDRESS 0x27

// Dedicated relay expansion address. 0x20 is reserved for OLED buttons.
#define FIELDFLOW_RELAY_PCF_ADDRESS 0x21

//======================================================
// INIT
//======================================================

void fieldflowPcf8574Begin();

//======================================================
// DEVICE
//======================================================

bool fieldflowPcf8574Available(
    uint8_t address
);

//======================================================
// WRITE
//======================================================
//
// channel : 0 - 7
// state   : true = ON
//           false = OFF
//
//======================================================

bool fieldflowPcf8574Write(
    uint8_t address,
    uint8_t channel,
    bool state
);

//======================================================
// WRITE FULL BYTE
//======================================================
//
// bit 0 = P0
// bit 1 = P1
// ...
// bit 7 = P7
//
//======================================================

bool fieldflowPcf8574WriteByte(
    uint8_t address,
    uint8_t value
);

//======================================================
// READ
//======================================================

bool fieldflowPcf8574Read(
    uint8_t address,
    uint8_t &value
);

//======================================================
// READ CHANNEL
//======================================================

bool fieldflowPcf8574ReadChannel(
    uint8_t address,
    uint8_t channel,
    bool &state
);

//======================================================
// GET CURRENT OUTPUT CACHE
//======================================================

uint8_t fieldflowPcf8574GetOutput(
    uint8_t address
);

void fieldflowPcf8574Scan();

#endif