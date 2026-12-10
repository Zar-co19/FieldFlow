#ifndef FIELDFLOW_DRIVER_PZEM004TV4_H
#define FIELDFLOW_DRIVER_PZEM004TV4_H
#include "fieldflow_driver_base.h"
#include <PZEM004Tv30.h>
class PZEM004TV4Driver : public FieldFlowDriverBase {
public: PZEM004TV4Driver(); ~PZEM004TV4Driver() override; bool begin(uint8_t pin) override; bool read(JsonObject out) override; const char* type() override;
private: HardwareSerial* serial_; PZEM004Tv30* pzem_; bool initialized_; uint8_t rxPin_; uint8_t txPin_;
};
#endif
