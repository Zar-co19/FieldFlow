#ifndef FIELDFLOW_SETTINGS_H
#define FIELDFLOW_SETTINGS_H

#include <Arduino.h>
#include <IPAddress.h>

//======================================================
// FIELD FLOW SETTINGS
//======================================================
//
// Menyimpan konfigurasi Slave ke NVS ESP32-S3.
//
// Parameter:
// - Slave ID
// - Local IP
// - Gateway
// - Subnet
// - Master / Edge Server IP
//
//======================================================

struct FieldFlowSettings
{
    uint8_t slaveId;

    IPAddress localIP;
    IPAddress gateway;
    IPAddress subnet;
    IPAddress masterIP;
};

//======================================================
// DEFAULT CONFIGURATION
//======================================================
//
// Nilai default mengikuti program Slave terakhir.
//
//======================================================

#define FIELDFLOW_DEFAULT_SLAVE_ID       1

#define FIELDFLOW_DEFAULT_LOCAL_IP       192,168,88,252
#define FIELDFLOW_DEFAULT_GATEWAY        192,168,88,254
#define FIELDFLOW_DEFAULT_SUBNET         255,255,255,0
#define FIELDFLOW_DEFAULT_MASTER_IP      192,168,88,254

//======================================================
// INIT
//======================================================

void fieldflowSettingsBegin();

//======================================================
// LOAD / SAVE
//======================================================

bool fieldflowSettingsLoad();

bool fieldflowSettingsSave();

//======================================================
// RESET
//======================================================

void fieldflowSettingsReset();

//======================================================
// GET SETTINGS
//======================================================

FieldFlowSettings &fieldflowSettingsGet();

#endif