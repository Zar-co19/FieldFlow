#include "fieldflow_system.h"
#include "fieldflow_logger.h"
#include "fieldflow_ethernet.h"
#include "fieldflow_tcp_bus.h"
#include "fieldflow_manifest.h"
#include "fieldflow_registry.h"
#include "fieldflow_scheduler.h"
#include "fieldflow_display.h"
#include "fieldflow_system_status.h"
#include "fieldflow_pcf8574.h"
#include "fieldflow_settings.h"
#include "fieldflow_buttons.h"
#include "fieldflow_timing.h"
#include "fieldflow_process_image.h"
#include "fieldflow_process_image_telemetry.h"
#include "fieldflow_hardware_discovery.h"

#include <Arduino.h>

void fieldflowSystemBegin()
{
    Serial.begin(115200);
    delay(2000);
    Serial.println();
    Serial.println("============================");
    Serial.println("FIELD FLOW SLAVE CONTROLLER");
    Serial.println("============================");
    fieldflowLogInfo("System boot");

    fieldflowSettingsBegin();
    systemStatus.slaveId = fieldflowSettingsGet().slaveId;
    fieldflowEthernetBegin();
    fieldflowTcpBusBegin();
    fieldflowPcf8574Begin();
    fieldflowPcf8574Scan();
    fieldflowButtonsBegin();
    fieldflowHardwareDiscoveryBegin();
    fieldflowManifestBegin();
    fieldflowRegistryBegin();
    fieldflowProcessImageBegin();
    fieldflowSchedulerBegin();
    fieldflowSystemStatusBegin();
    fieldflowDisplayBegin();

    fieldflowTimingBegin();
}

void fieldflowSystemLoop()
{
    fieldflowTimingLoopBegin();

    fieldflowEthernetLoop();
    fieldflowTcpBusLoop();
    fieldflowButtonsLoop();
    fieldflowSchedulerLoop();
    fieldflowProcessImageTelemetryLoop();

    fieldflowTimingLoopEnd();
}
