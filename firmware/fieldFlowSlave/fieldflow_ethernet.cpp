#include "fieldflow_ethernet.h"

#include "fieldflow_logger.h"
#include "fieldflow_settings.h"
#include "fieldflow_system_status.h"

#include <SPI.h>
#include <ETH.h>

//======================================================
// W5500 PIN CONFIGURATION
//======================================================

#define ETH_MISO 13
#define ETH_MOSI 11
#define ETH_SCLK 12
#define ETH_CS   10

#define ETH_INT  -1
#define ETH_RST  -1

//======================================================
// ETHERNET STATE
//======================================================

static bool ethStarted = false;

//======================================================
// ETHERNET EVENT
//======================================================

static void onEthernetEvent(
    arduino_event_id_t event
)
{
    switch(event)
    {
        case ARDUINO_EVENT_ETH_START:

            fieldflowLogInfo(
                "ETH START"
            );

            ETH.setHostname(
                "FieldFlow-Slave"
            );

            break;


        case ARDUINO_EVENT_ETH_CONNECTED:

            fieldflowLogInfo(
                "ETH LINK UP"
            );

            systemStatus.ethernetLink = true;

            break;


        case ARDUINO_EVENT_ETH_GOT_IP:
        {
            String ipMessage =
                "ETH IP : " +
                ETH.localIP().toString();

            fieldflowLogInfo(
                ipMessage.c_str()
            );

            systemStatus.ethernetLink = true;

            break;
        }


        case ARDUINO_EVENT_ETH_DISCONNECTED:

            fieldflowLogWarn(
                "ETH LINK DOWN"
            );

            systemStatus.ethernetLink = false;

            break;


        case ARDUINO_EVENT_ETH_STOP:

            fieldflowLogWarn(
                "ETH STOP"
            );

            systemStatus.ethernetLink = false;

            break;


        default:
            break;
    }
}

//======================================================
// BEGIN
//======================================================

void fieldflowEthernetBegin()
{
    fieldflowLogInfo(
        "Init Ethernet"
    );

    //==================================================
    // LOAD SETTINGS
    //==================================================

    FieldFlowSettings &settings =
        fieldflowSettingsGet();

    Serial.println();
    Serial.println(
        "========== ETHERNET CONFIG =========="
    );

    Serial.print(
        "Local IP : "
    );
    Serial.println(
        settings.localIP
    );

    Serial.print(
        "Gateway  : "
    );
    Serial.println(
        settings.gateway
    );

    Serial.print(
        "Subnet   : "
    );
    Serial.println(
        settings.subnet
    );

    Serial.println(
        "====================================="
    );

    //==================================================
    // EVENT HANDLER
    //==================================================

    Network.onEvent(
        onEthernetEvent
    );

    //==================================================
    // SPI
    //==================================================

    SPI.begin(
        ETH_SCLK,
        ETH_MISO,
        ETH_MOSI,
        ETH_CS
    );

    //==================================================
    // W5500
    //==================================================

    if(!ETH.begin(
        ETH_PHY_W5500,
        1,
        ETH_CS,
        ETH_INT,
        ETH_RST,
        SPI
    ))
    {
        fieldflowLogWarn(
            "ETH BEGIN FAILED"
        );

        return;
    }

    ethStarted = true;

    //==================================================
    // STATIC IP
    //==================================================

    bool configOK =
        ETH.config(
            settings.localIP,
            settings.gateway,
            settings.subnet
        );

    if(!configOK)
    {
        fieldflowLogWarn(
            "ETH STATIC IP CONFIG FAILED"
        );
    }
    else
    {
        fieldflowLogInfo(
            "ETH STATIC IP CONFIGURED"
        );
    }
}

//======================================================
// LOOP
//======================================================

void fieldflowEthernetLoop()
{
    if(!ethStarted)
        return;

    systemStatus.ethernetLink =
        ETH.linkUp();
}

//======================================================
// READY
//======================================================

bool ethernetReady()
{
    return
        systemStatus.ethernetLink;
}

//======================================================
// LINK
//======================================================

bool ethernetLinkUp()
{
    return
        systemStatus.ethernetLink;
}

//======================================================
// IP
//======================================================

IPAddress ethernetLocalIP()
{
    return ETH.localIP();
}