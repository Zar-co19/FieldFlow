
#ifndef FIELDFLOW_DRIVER_MFRC522_H
#define FIELDFLOW_DRIVER_MFRC522_H

#include <Arduino.h>
#include <ArduinoJson.h>
#include <SPI.h>
#include <MFRC522.h>

#include "fieldflow_driver_base.h"

class MFRC522Driver : public FieldFlowDriverBase
{
public:
    MFRC522Driver();
    ~MFRC522Driver();

    bool begin(uint8_t pin) override;
    bool begin(JsonObject config) override;

    bool read(JsonObject out) override;
    const char* type() override;

private:
    MFRC522* reader_;

    uint8_t ssPin_;
    uint8_t rstPin_;

    bool initialized_;

    bool initializeReader();
};

#endif
