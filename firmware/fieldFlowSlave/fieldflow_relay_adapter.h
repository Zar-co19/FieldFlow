#pragma once

#include <Arduino.h>
#include <ArduinoJson.h>

#define MAX_RUNTIME_RELAYS 32

enum RelayOutputBackend : uint8_t
{
    RELAY_BACKEND_GPIO = 0,
    RELAY_BACKEND_PCF8574 = 1
};

struct RelayRuntime
{
    String instanceId;
    String title;

    // GPIO backend
    uint8_t gpio;

    // Shared logical channel (used by hardware_command)
    uint8_t channel;

    // PCF8574 backend
    uint8_t i2cAddress;
    uint8_t pcfPin;
    RelayOutputBackend backend;

    // true: logical ON drives HIGH; false: logical ON drives LOW
    bool activeHigh;

    bool state;
    bool enabled;
};

extern RelayRuntime relayRegistry[MAX_RUNTIME_RELAYS];
extern uint8_t relayCount;

// Runtime Manifest
void relayRuntimeClear();
void relayRuntimeLoad(JsonArray actuatorArray);

bool relayRuntimeSetChannel(uint8_t channel, bool value);

// Runtime Command
bool relayRuntimeExecute(const String &instanceId, bool value);

// Runtime Lookup
int relayRuntimeFind(const String &instanceId);

// Runtime ACK
String relayRuntimeCreateAck(const String &instanceId);
