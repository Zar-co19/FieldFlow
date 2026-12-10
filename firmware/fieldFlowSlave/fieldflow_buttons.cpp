#include "fieldflow_buttons.h"

#include "fieldflow_pcf8574.h"
#include "fieldflow_logger.h"

//======================================================
// CONFIGURATION
//======================================================

static const uint8_t BUTTON_PCF_ADDRESS =
    FIELDFLOW_BUTTON_PCF_ADDRESS;

//======================================================
// STATE
//======================================================

static uint8_t lastRawState = 0xFF;
static uint8_t stableState = 0xFF;

static unsigned long lastChangeMillis = 0;

static const unsigned long debounceTime =
    50;

//======================================================
// EVENT
//======================================================

static FieldFlowButton pendingEvent =
    FIELDFLOW_BUTTON_NONE;

//======================================================
// BEGIN
//======================================================

void fieldflowButtonsBegin()
{
    //==================================================
    // RELEASE ALL PCF PINS
    //==================================================

    fieldflowPcf8574WriteByte(
        BUTTON_PCF_ADDRESS,
        0xFF
    );

    lastRawState = 0xFF;
    stableState = 0xFF;

    pendingEvent =
        FIELDFLOW_BUTTON_NONE;

    lastChangeMillis =
        millis();

    fieldflowLogInfo(
        "Button driver ready"
    );

    Serial.println();
    Serial.println(
        "========== FIELD FLOW BUTTON =========="
    );

    Serial.println(
        "PCF8574 : 0x20"
    );

    Serial.println(
        "P0      : UP"
    );

    Serial.println(
        "P1      : DOWN"
    );

    Serial.println(
        "P2      : OK"
    );

    Serial.println(
        "P3      : BACK"
    );

    Serial.println(
        "======================================="
    );
}

//======================================================
// LOOP
//======================================================

void fieldflowButtonsLoop()
{
    uint8_t currentState = 0;

    if(!fieldflowPcf8574Read(
        BUTTON_PCF_ADDRESS,
        currentState
    ))
    {
        return;
    }

    //==================================================
    // RAW CHANGE
    //==================================================

    if(currentState != lastRawState)
    {
        lastRawState =
            currentState;

        lastChangeMillis =
            millis();

        return;
    }

    //==================================================
    // DEBOUNCE
    //==================================================

    if(
        millis() -
        lastChangeMillis <
        debounceTime
    )
    {
        return;
    }

    //==================================================
    // NO STABLE CHANGE
    //==================================================

    if(currentState == stableState)
        return;

    uint8_t previousState =
        stableState;

    stableState =
        currentState;

    //==================================================
    // DETECT PRESS
    //==================================================
    //
    // Active LOW:
    //
    // HIGH = released
    // LOW  = pressed
    //
    //==================================================

    for(uint8_t channel = 0;
        channel < 4;
        channel++)
    {
        bool wasHigh =
            (previousState &
            (1 << channel)) != 0;

        bool isLow =
            (stableState &
            (1 << channel)) == 0;

        //================================================
        // HIGH -> LOW
        //================================================

        if(wasHigh && isLow)
        {
            switch(channel)
            {
                case FIELDFLOW_BUTTON_CH_UP:

                    pendingEvent =
                        FIELDFLOW_BUTTON_EVENT_UP;

                    break;

                case FIELDFLOW_BUTTON_CH_DOWN:

                    pendingEvent =
                        FIELDFLOW_BUTTON_EVENT_DOWN;

                    break;

                case FIELDFLOW_BUTTON_CH_OK:

                    pendingEvent =
                        FIELDFLOW_BUTTON_EVENT_OK;

                    break;

                case FIELDFLOW_BUTTON_CH_BACK:

                    pendingEvent =
                        FIELDFLOW_BUTTON_EVENT_BACK;

                    break;
            }

            Serial.print(
                "[BUTTON] "
            );

            Serial.println(
                fieldflowButtonName(
                    pendingEvent
                )
            );

            break;
        }
    }
}

//======================================================
// GET EVENT
//======================================================

FieldFlowButton fieldflowButtonGetEvent()
{
    FieldFlowButton event =
        pendingEvent;

    pendingEvent =
        FIELDFLOW_BUTTON_NONE;

    return event;
}

//======================================================
// BUTTON NAME
//======================================================

const char *fieldflowButtonName(
    FieldFlowButton button
)
{
    switch(button)
    {
        case FIELDFLOW_BUTTON_EVENT_UP:
            return "UP";

        case FIELDFLOW_BUTTON_EVENT_DOWN:
            return "DOWN";

        case FIELDFLOW_BUTTON_EVENT_OK:
            return "OK";

        case FIELDFLOW_BUTTON_EVENT_BACK:
            return "BACK";

        default:
            return "NONE";
    }
}

void fieldflowButtonsDebug()
{
    uint8_t value = 0;

    if(!fieldflowPcf8574Read(
        BUTTON_PCF_ADDRESS,
        value
    ))
    {
        Serial.println("[BUTTON] PCF READ FAILED");
        return;
    }

    Serial.print("[BUTTON RAW] 0x");
    
    if(value < 0x10)
        Serial.print("0");

    Serial.println(value, HEX);

    Serial.print("P0=");
    Serial.print((value & (1 << 0)) ? "HIGH" : "LOW");

    Serial.print("  P1=");
    Serial.print((value & (1 << 1)) ? "HIGH" : "LOW");

    Serial.print("  P2=");
    Serial.print((value & (1 << 2)) ? "HIGH" : "LOW");

    Serial.print("  P3=");
    Serial.println((value & (1 << 3)) ? "HIGH" : "LOW");
}