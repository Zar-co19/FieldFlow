#pragma once
#include <Arduino.h>

void fieldflowHardwareDiscoveryBegin();
bool fieldflowHardwareDiscoveryBuildInventory(String &json);
