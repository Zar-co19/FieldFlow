#include "fieldflow_tcp_bus.h"

#include "fieldflow_logger.h"
#include "fieldflow_ethernet.h"
#include "fieldflow_manifest.h"
#include "fieldflow_system_status.h"
#include "fieldflow_settings.h"
#include "fieldflow_hardware_discovery.h"

#include <WiFi.h>

//======================================================
// TCP CLIENT
// FieldFlow Slave -> FieldFlow Edge Server
//======================================================

static uint16_t serverPort = 5000;

static WiFiClient client;

static bool helloSent = false;
static bool inventorySent = false;

static unsigned long lastReconnectAttempt = 0;
static unsigned long lastHeartbeat = 0;

static String rxLine;

//======================================================
// GET CURRENT SETTINGS
//======================================================

static IPAddress getServerIP()
{
    FieldFlowSettings &settings =
        fieldflowSettingsGet();

    return settings.masterIP;
}

//======================================================
// CONNECT TO EDGE SERVER
//======================================================

static void connectServer()
{
    if(client.connected())
        return;

    FieldFlowSettings &settings =
        fieldflowSettingsGet();

    IPAddress serverIP =
        settings.masterIP;

    Serial.print(
        "[TCP] Connecting to Edge Server : "
    );

    Serial.print(serverIP);

    Serial.print(":");
    Serial.println(serverPort);

    fieldflowLogInfo(
        "Connecting FieldFlow Edge Server"
    );

    if(client.connect(
        serverIP,
        serverPort
    ))
    {
        client.setNoDelay(true);
        client.setTimeout(20);

        helloSent = false;
        inventorySent = false;
        rxLine = "";

        systemStatus.tcpConnected =
            true;

        systemStatus.tcpReconnectCounter++;

        fieldflowLogInfo(
            "TCP connected to Edge Server"
        );
    }
    else
    {
        systemStatus.tcpConnected =
            false;

        fieldflowLogWarn(
            "TCP Edge Server connect failed"
        );
    }
}

//======================================================
// SEND HELLO
//======================================================

static void sendHello()
{
    if(!client.connected())
        return;

    if(helloSent)
        return;

    FieldFlowSettings &settings =
        fieldflowSettingsGet();

    String message;

    message.reserve(256);

    message =
        "{\"type\":\"hello\","
        "\"slave_id\":" +
        String(settings.slaveId) +
        ","
        "\"slave_uid\":\"SLV-" +
        String(settings.slaveId) +
        "\","
        "\"device_type\":\"slave_sensor\","
        "\"fw\":\"2.1.0\"}";

    client.println(
        message
    );

    client.flush();

    helloSent = true;

    systemStatus.tcpTxCounter++;

    fieldflowLogInfo(
        "HELLO sent"
    );

    if(fieldflowDebugEnabled())
    {
        Serial.println(
            "[TCP TX] "
        );

        Serial.println(
            message
        );
    }
}

//======================================================
// SEND HEARTBEAT
//======================================================

static void sendHeartbeat()
{
    if(!client.connected())
        return;

    FieldFlowSettings &settings =
        fieldflowSettingsGet();

    String message;

    message.reserve(128);

    message =
        "{\"type\":\"heartbeat\","
        "\"slave_id\":" +
        String(settings.slaveId) +
        "}";

    client.println(
        message
    );

    client.flush();

    systemStatus.heartbeatCounter++;
    systemStatus.tcpTxCounter++;

    systemStatus.lastHeartbeatMillis =
        millis();

    if(fieldflowDebugEnabled())
    {
        fieldflowLogDebug(
            "Heartbeat sent"
        );

        Serial.print(
            "[TCP TX] "
        );

        Serial.println(
            message
        );
    }
}

//======================================================
// BEGIN
//======================================================

void fieldflowTcpBusBegin()
{
    rxLine.reserve(4096);

    FieldFlowSettings &settings =
        fieldflowSettingsGet();

    Serial.println();

    Serial.print(
        "[TCP] Edge Server IP : "
    );

    Serial.println(
        settings.masterIP
    );

    Serial.print(
        "[TCP] Edge Server Port : "
    );

    Serial.println(
        serverPort
    );

    fieldflowLogInfo(
        "TCP bus init"
    );
}

//======================================================
// LOOP
//======================================================

void fieldflowTcpBusLoop()
{
    if(!ethernetReady())
    {
        if(client.connected())
            client.stop();

        helloSent = false;
        inventorySent = false;

        systemStatus.tcpConnected =
            false;

        return;
    }

    //==================================================
    // CONNECT
    //==================================================

    if(!client.connected())
    {
        helloSent = false;

        if(
            millis() -
            lastReconnectAttempt >=
            3000
        )
        {
            lastReconnectAttempt =
                millis();

            connectServer();
        }

        return;
    }

    //==================================================
    // HELLO
    //==================================================

    sendHello();

    if (helloSent && !inventorySent)
    {
        String inventory;
        if (fieldflowHardwareDiscoveryBuildInventory(inventory) && fieldflowTcpPublish(inventory))
        {
            inventorySent = true;
            Serial.println("[DISCOVERY] Hardware inventory published");
        }
    }

    //==================================================
    // RECEIVE
    //==================================================

    while(client.available())
    {
        char c =
            client.read();

        if(c == '\n')
        {
            rxLine.trim();

            if(rxLine.length())
            {
                systemStatus.tcpRxCounter++;

                fieldflowManifestHandle(
                    rxLine
                );
            }

            rxLine = "";
        }
        else if(c != '\r')
        {
            if(rxLine.length() < 4096)
            {
                rxLine += c;
            }
        }
    }

    //==================================================
    // HEARTBEAT
    //==================================================

    if(
        millis() -
        lastHeartbeat >=
        5000
    )
    {
        lastHeartbeat =
            millis();

        sendHeartbeat();
    }
}

//======================================================
// CONNECTED
//======================================================

bool tcpBusConnected()
{
    return client.connected();
}

//======================================================
// PUBLISH
//======================================================

bool fieldflowTcpPublish(
    const String &json
)
{
    if(!client.connected())
        return false;

    size_t sent =
        client.println(json);

    if(sent == 0)
    {
        fieldflowLogWarn(
            "TCP TX failed"
        );

        client.stop();

        helloSent = false;
        inventorySent = false;

        systemStatus.tcpConnected =
            false;

        return false;
    }

    client.flush();

    systemStatus.tcpTxCounter++;

    return true;
}