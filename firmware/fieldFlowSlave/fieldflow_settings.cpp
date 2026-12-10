#include "fieldflow_settings.h"

#include "fieldflow_logger.h"

#include <Preferences.h>

//======================================================
// NVS
//======================================================

static Preferences preferences;

//======================================================
// SETTINGS INSTANCE
//======================================================

static FieldFlowSettings settings;

//======================================================
// DEFAULT SETTINGS
//======================================================

static void loadDefaultSettings()
{
    settings.slaveId = FIELDFLOW_DEFAULT_SLAVE_ID;

    settings.localIP =
        IPAddress(FIELDFLOW_DEFAULT_LOCAL_IP);

    settings.gateway =
        IPAddress(FIELDFLOW_DEFAULT_GATEWAY);

    settings.subnet =
        IPAddress(FIELDFLOW_DEFAULT_SUBNET);

    settings.masterIP =
        IPAddress(FIELDFLOW_DEFAULT_MASTER_IP);
}

//======================================================
// IP TO UINT32
//======================================================

static uint32_t ipToUint32(
    const IPAddress &ip
)
{
    return
        ((uint32_t)ip[0] << 24) |
        ((uint32_t)ip[1] << 16) |
        ((uint32_t)ip[2] << 8)  |
        ((uint32_t)ip[3]);
}

//======================================================
// UINT32 TO IP
//======================================================

static IPAddress uint32ToIP(
    uint32_t value
)
{
    return IPAddress(
        (uint8_t)((value >> 24) & 0xFF),
        (uint8_t)((value >> 16) & 0xFF),
        (uint8_t)((value >> 8)  & 0xFF),
        (uint8_t)(value & 0xFF)
    );
}

//======================================================
// PRINT SETTINGS
//======================================================

static void printSettings()
{
    Serial.println();
    Serial.println("========== FIELD FLOW SETTINGS ==========");

    Serial.print("Slave ID  : ");
    Serial.println(settings.slaveId);

    Serial.print("Local IP  : ");
    Serial.println(settings.localIP);

    Serial.print("Gateway   : ");
    Serial.println(settings.gateway);

    Serial.print("Subnet    : ");
    Serial.println(settings.subnet);

    Serial.print("Master IP : ");
    Serial.println(settings.masterIP);

    Serial.println("=========================================");
    Serial.println();
}

//======================================================
// BEGIN
//======================================================

void fieldflowSettingsBegin()
{
    fieldflowLogInfo(
        "Settings module init"
    );

    loadDefaultSettings();

    if(fieldflowSettingsLoad())
    {
        fieldflowLogInfo(
            "Settings loaded from NVS"
        );
    }
    else
    {
        fieldflowLogInfo(
            "No saved settings, using default"
        );
    }

    printSettings();
}

//======================================================
// LOAD
//======================================================

bool fieldflowSettingsLoad()
{
    if(!preferences.begin(
        "fieldflow",
        false
    ))
    {
        fieldflowLogWarn(
            "NVS settings open failed"
        );

        return false;
    }

    bool valid =
        preferences.getBool(
            "valid",
            false
        );

    if(!valid)
    {
        preferences.end();

        return false;
    }

    settings.slaveId =
        preferences.getUChar(
            "slave_id",
            FIELDFLOW_DEFAULT_SLAVE_ID
        );

    uint32_t localIP =
        preferences.getUInt(
            "local_ip",
            ipToUint32(
                IPAddress(FIELDFLOW_DEFAULT_LOCAL_IP)
            )
        );

    uint32_t gateway =
        preferences.getUInt(
            "gateway",
            ipToUint32(
                IPAddress(FIELDFLOW_DEFAULT_GATEWAY)
            )
        );

    uint32_t subnet =
        preferences.getUInt(
            "subnet",
            ipToUint32(
                IPAddress(FIELDFLOW_DEFAULT_SUBNET)
            )
        );

    uint32_t masterIP =
        preferences.getUInt(
            "master_ip",
            ipToUint32(
                IPAddress(FIELDFLOW_DEFAULT_MASTER_IP)
            )
        );

    settings.localIP =
        uint32ToIP(localIP);

    settings.gateway =
        uint32ToIP(gateway);

    settings.subnet =
        uint32ToIP(subnet);

    settings.masterIP =
        uint32ToIP(masterIP);

    preferences.end();

    return true;
}

//======================================================
// SAVE
//======================================================

bool fieldflowSettingsSave()
{
    if(!preferences.begin(
        "fieldflow",
        false
    ))
    {
        fieldflowLogWarn(
            "NVS settings open failed"
        );

        return false;
    }

    preferences.putUChar(
        "slave_id",
        settings.slaveId
    );

    preferences.putUInt(
        "local_ip",
        ipToUint32(
            settings.localIP
        )
    );

    preferences.putUInt(
        "gateway",
        ipToUint32(
            settings.gateway
        )
    );

    preferences.putUInt(
        "subnet",
        ipToUint32(
            settings.subnet
        )
    );

    preferences.putUInt(
        "master_ip",
        ipToUint32(
            settings.masterIP
        )
    );

    preferences.putBool(
        "valid",
        true
    );

    preferences.end();

    fieldflowLogInfo(
        "Settings saved to NVS"
    );

    printSettings();

    return true;
}

//======================================================
// RESET
//======================================================

void fieldflowSettingsReset()
{
    loadDefaultSettings();

    fieldflowSettingsSave();

    fieldflowLogInfo(
        "Settings reset to default"
    );
}

//======================================================
// GET
//======================================================

FieldFlowSettings &fieldflowSettingsGet()
{
    return settings;
}
