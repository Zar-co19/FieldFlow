#ifndef FIELDFLOW_BUTTONS_H
#define FIELDFLOW_BUTTONS_H

#include <Arduino.h>

//======================================================
// FIELD FLOW BUTTON DRIVER
//======================================================
//
// PCF8574 @ 0x20
//
// P0 = UP
// P1 = DOWN
// P2 = OK
// P3 = BACK
//
// Button active LOW.
//
//======================================================

//======================================================
// PCF8574 CONFIGURATION
//======================================================

#define FIELDFLOW_BUTTON_PCF_ADDRESS 0x20

//======================================================
// PCF8574 CHANNEL MAPPING
//======================================================

#define FIELDFLOW_BUTTON_CH_UP       0
#define FIELDFLOW_BUTTON_CH_DOWN     1
#define FIELDFLOW_BUTTON_CH_OK       2
#define FIELDFLOW_BUTTON_CH_BACK     3

//======================================================
// BUTTON EVENT
//======================================================

enum FieldFlowButton
{
    FIELDFLOW_BUTTON_NONE = 0,
    FIELDFLOW_BUTTON_EVENT_UP,
    FIELDFLOW_BUTTON_EVENT_DOWN,
    FIELDFLOW_BUTTON_EVENT_OK,
    FIELDFLOW_BUTTON_EVENT_BACK
};

//======================================================
// INIT
//======================================================

void fieldflowButtonsBegin();

//======================================================
// LOOP
//======================================================

void fieldflowButtonsLoop();

//======================================================
// READ EVENT
//======================================================

FieldFlowButton fieldflowButtonGetEvent();

//======================================================
// BUTTON NAME
//======================================================

const char *fieldflowButtonName(
    FieldFlowButton button
);

void fieldflowButtonsDebug();

#endif