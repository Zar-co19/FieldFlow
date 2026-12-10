#include "fieldflow_display.h"

#include "fieldflow_system_status.h"
#include "fieldflow_buttons.h"
#include "fieldflow_settings.h"

#include <Arduino.h>
#include <U8g2lib.h>

//======================================================
// OLED CONFIGURATION
//======================================================

static U8G2_SH1106_128X64_NONAME_F_HW_I2C oled(
    U8G2_R0,
    U8X8_PIN_NONE
);

static uint32_t lastRefresh = 0;

//======================================================
// MAIN MENU
//======================================================

enum DisplayPage
{
    PAGE_HOME = 0,
    PAGE_MONITORING,
    PAGE_NETWORK,
    PAGE_DEVICE_INFO,
    PAGE_DIAGNOSTICS,
    PAGE_CONFIGURATION
};

static DisplayPage currentPage = PAGE_HOME;

static const char *menuItems[] =
{
    "Monitoring",
    "Network Status",
    "Device Information",
    "System Diagnostics",
    "Configuration"
};

static const uint8_t MENU_COUNT =
    sizeof(menuItems) / sizeof(menuItems[0]);

static uint8_t menuCursor = 0;
static uint8_t menuScroll = 0;

static const uint8_t MENU_VISIBLE_ITEMS = 4;

//======================================================
// CONFIGURATION MENU
//======================================================

enum ConfigItem
{
    CONFIG_SLAVE_ID = 0,
    CONFIG_LOCAL_IP,
    CONFIG_GATEWAY,
    CONFIG_SUBNET,
    CONFIG_MASTER_IP,
    CONFIG_SAVE,
    CONFIG_CANCEL
};

static const char *configItems[] =
{
    "Slave ID",
    "Local IP",
    "Gateway",
    "Subnet",
    "Master IP",
    "Save & Restart",
    "Cancel"
};

static const uint8_t CONFIG_COUNT =
    sizeof(configItems) / sizeof(configItems[0]);

static uint8_t configCursor = 0;
static uint8_t configScroll = 0;

static const uint8_t CONFIG_VISIBLE_ITEMS = 4;

//======================================================
// CONFIGURATION EDITOR STATE
//======================================================

static FieldFlowSettings draftSettings;
static FieldFlowSettings originalSettings;

static bool configEditing = false;
static bool confirmSave = false;
static bool saveError = false;

static uint8_t editOctet = 0;

//======================================================
// DISPLAY HELPER
//======================================================

static void drawHeader(const char *title)
{
    oled.setFont(u8g2_font_5x8_tf);

    oled.drawStr(0, 9, title);
    oled.drawHLine(0, 12, 128);
}

static void drawFooter(const char *text)
{
    oled.drawHLine(0, 56, 128);

    oled.setFont(u8g2_font_4x6_tf);
    oled.drawStr(0, 63, text);
}

static void drawLabelValue(
    uint8_t y,
    const char *label,
    const String &value
)
{
    char buffer[32];

    snprintf(
        buffer,
        sizeof(buffer),
        "%s%s",
        label,
        value.c_str()
    );

    oled.drawStr(0, y, buffer);
}

//======================================================
// MAIN MENU SCROLL
//======================================================

static void updateMenuScroll()
{
    if(menuCursor < menuScroll)
    {
        menuScroll = menuCursor;
    }

    if(menuCursor >= menuScroll + MENU_VISIBLE_ITEMS)
    {
        menuScroll =
            menuCursor - MENU_VISIBLE_ITEMS + 1;
    }
}

//======================================================
// CONFIG MENU SCROLL
//======================================================

static void updateConfigScroll()
{
    if(configCursor < configScroll)
    {
        configScroll = configCursor;
    }

    if(
        configCursor >=
        configScroll + CONFIG_VISIBLE_ITEMS
    )
    {
        configScroll =
            configCursor - CONFIG_VISIBLE_ITEMS + 1;
    }
}

//======================================================
// GET IP ADDRESS POINTER
//======================================================

static IPAddress *getEditingIP()
{
    switch(configCursor)
    {
        case CONFIG_LOCAL_IP:
            return &draftSettings.localIP;

        case CONFIG_GATEWAY:
            return &draftSettings.gateway;

        case CONFIG_SUBNET:
            return &draftSettings.subnet;

        case CONFIG_MASTER_IP:
            return &draftSettings.masterIP;

        default:
            return nullptr;
    }
}

//======================================================
// CONFIGURATION INITIALIZATION
//======================================================

static void beginConfiguration()
{
    FieldFlowSettings &settings =
        fieldflowSettingsGet();

    originalSettings = settings;
    draftSettings = settings;

    configCursor = 0;
    configScroll = 0;

    configEditing = false;
    confirmSave = false;
    saveError = false;

    editOctet = 0;
}

//======================================================
// MAIN MENU EVENT
//======================================================

static void handleMenuEvent(FieldFlowButton event)
{
    switch(event)
    {
        case FIELDFLOW_BUTTON_EVENT_UP:

            if(menuCursor > 0)
            {
                menuCursor--;
            }
            else
            {
                menuCursor = MENU_COUNT - 1;
            }

            updateMenuScroll();
            break;

        case FIELDFLOW_BUTTON_EVENT_DOWN:

            if(menuCursor < MENU_COUNT - 1)
            {
                menuCursor++;
            }
            else
            {
                menuCursor = 0;
            }

            updateMenuScroll();
            break;

        case FIELDFLOW_BUTTON_EVENT_OK:

            if(menuCursor == 4)
            {
                beginConfiguration();
                currentPage = PAGE_CONFIGURATION;
            }
            else
            {
                currentPage =
                    static_cast<DisplayPage>(
                        menuCursor + 1
                    );
            }

            break;

        case FIELDFLOW_BUTTON_EVENT_BACK:

            // Sudah berada di halaman utama.
            break;

        default:
            break;
    }
}

//======================================================
// DETAIL PAGE EVENT
//======================================================

static void handleDetailEvent(FieldFlowButton event)
{
    if(event == FIELDFLOW_BUTTON_EVENT_BACK)
    {
        currentPage = PAGE_HOME;
    }
}

//======================================================
// CONFIGURATION EDITOR EVENT
//======================================================

static void handleEditorEvent(FieldFlowButton event)
{
    if(event == 0)
    {
        return;
    }

    //==============================================
    // EDITING VALUE
    //==============================================

    if(configEditing)
    {
        // Slave ID editing
        if(configCursor == CONFIG_SLAVE_ID)
        {
            if(event == FIELDFLOW_BUTTON_EVENT_UP)
            {
                if(draftSettings.slaveId < 255)
                {
                    draftSettings.slaveId++;
                }
                else
                {
                    draftSettings.slaveId = 1;
                }
            }

            else if(event == FIELDFLOW_BUTTON_EVENT_DOWN)
            {
                if(draftSettings.slaveId > 1)
                {
                    draftSettings.slaveId--;
                }
                else
                {
                    draftSettings.slaveId = 255;
                }
            }

            else if(
                event == FIELDFLOW_BUTTON_EVENT_OK ||
                event == FIELDFLOW_BUTTON_EVENT_BACK
            )
            {
                configEditing = false;
            }

            return;
        }

        // IP address editing
        IPAddress *ip = getEditingIP();

        if(ip == nullptr)
        {
            configEditing = false;
            return;
        }

        if(event == FIELDFLOW_BUTTON_EVENT_UP)
        {
            uint8_t value = (*ip)[editOctet];

            (*ip)[editOctet] =
                (value == 255) ? 0 : value + 1;
        }

        else if(event == FIELDFLOW_BUTTON_EVENT_DOWN)
        {
            uint8_t value = (*ip)[editOctet];

            (*ip)[editOctet] =
                (value == 0) ? 255 : value - 1;
        }

        else if(event == FIELDFLOW_BUTTON_EVENT_OK)
        {
            if(editOctet < 3)
            {
                editOctet++;
            }
            else
            {
                configEditing = false;
                editOctet = 0;
            }
        }

        else if(event == FIELDFLOW_BUTTON_EVENT_BACK)
        {
            configEditing = false;
            editOctet = 0;
        }

        return;
    }

    //==============================================
    // SAVE CONFIRMATION
    //==============================================

    if(confirmSave)
    {
        if(
            event == FIELDFLOW_BUTTON_EVENT_UP ||
            event == FIELDFLOW_BUTTON_EVENT_DOWN
        )
        {
            // Toggle pilihan YES / NO
            confirmSave = !confirmSave;
        }

        else if(event == FIELDFLOW_BUTTON_EVENT_OK)
        {
            // Simpan konfigurasi
            FieldFlowSettings &settings =
                fieldflowSettingsGet();

            settings = draftSettings;

            if(fieldflowSettingsSave())
            {
                oled.clearBuffer();

                oled.setFont(u8g2_font_6x12_tf);
                oled.drawStr(15, 25, "SETTINGS SAVED");

                oled.setFont(u8g2_font_5x8_tf);
                oled.drawStr(12, 43, "Restarting device...");

                oled.sendBuffer();

                delay(1000);

                ESP.restart();
            }
            else
            {
                // Kembalikan konfigurasi aktif
                // jika penyimpanan NVS gagal.
                settings = originalSettings;

                saveError = true;
                confirmSave = false;
            }
        }

        else if(event == FIELDFLOW_BUTTON_EVENT_BACK)
        {
            confirmSave = false;
        }

        return;
    }

    //==============================================
    // CONFIGURATION MENU NAVIGATION
    //==============================================

    switch(event)
    {
        case FIELDFLOW_BUTTON_EVENT_UP:

            if(configCursor > 0)
            {
                configCursor--;
            }
            else
            {
                configCursor = CONFIG_COUNT - 1;
            }

            updateConfigScroll();
            saveError = false;
            break;

        case FIELDFLOW_BUTTON_EVENT_DOWN:

            if(configCursor < CONFIG_COUNT - 1)
            {
                configCursor++;
            }
            else
            {
                configCursor = 0;
            }

            updateConfigScroll();
            saveError = false;
            break;

        case FIELDFLOW_BUTTON_EVENT_OK:

            if(configCursor == CONFIG_CANCEL)
            {
                currentPage = PAGE_HOME;
            }

            else if(configCursor == CONFIG_SAVE)
            {
                confirmSave = true;
            }

            else
            {
                configEditing = true;
                editOctet = 0;
            }

            break;

        case FIELDFLOW_BUTTON_EVENT_BACK:

            currentPage = PAGE_HOME;
            break;

        default:
            break;
    }
}

//======================================================
// HOME MENU RENDER
//======================================================

static void renderHome()
{
    drawHeader("FIELD FLOW SLAVE");

    oled.setFont(u8g2_font_5x8_tf);

    for(
        uint8_t i = 0;
        i < MENU_VISIBLE_ITEMS;
        i++
    )
    {
        uint8_t itemIndex = menuScroll + i;

        if(itemIndex >= MENU_COUNT)
        {
            break;
        }

        uint8_t y = 23 + (i * 11);

        if(itemIndex == menuCursor)
        {
            oled.drawStr(0, y, ">");
        }

        oled.drawStr(
            9,
            y,
            menuItems[itemIndex]
        );
    }

    drawFooter("UP/DOWN: MOVE  OK: SELECT");
}

//======================================================
// MONITORING PAGE
//======================================================

static void renderMonitoring()
{
    char buffer[32];

    drawHeader("MONITORING");

    oled.setFont(u8g2_font_5x8_tf);

    snprintf(
        buffer,
        sizeof(buffer),
        "Slave ID : %u",
        systemStatus.slaveId
    );

    oled.drawStr(0, 23, buffer);

    oled.drawStr(
        0,
        33,
        systemStatus.ethernetLink ?
        "ETH      : CONNECTED" :
        "ETH      : DISCONNECTED"
    );

    oled.drawStr(
        0,
        43,
        systemStatus.tcpConnected ?
        "TCP      : CONNECTED" :
        "TCP      : WAITING"
    );

    snprintf(
        buffer,
        sizeof(buffer),
        "Heap     : %lu KB",
        (unsigned long)(systemStatus.freeHeap / 1024)
    );

    oled.drawStr(0, 53, buffer);

    drawFooter("BACK: MAIN MENU");
}

//======================================================
// NETWORK STATUS PAGE
//======================================================

static void renderNetwork()
{
    FieldFlowSettings &settings =
        fieldflowSettingsGet();

    drawHeader("NETWORK STATUS");

    oled.setFont(u8g2_font_5x8_tf);

    drawLabelValue(
        22,
        "LOCAL : ",
        settings.localIP.toString()
    );

    drawLabelValue(
        32,
        "GATE  : ",
        settings.gateway.toString()
    );

    drawLabelValue(
        42,
        "MASK  : ",
        settings.subnet.toString()
    );

    drawLabelValue(
        52,
        "MASTER: ",
        settings.masterIP.toString()
    );

    drawFooter("BACK: MAIN MENU");
}

//======================================================
// DEVICE INFORMATION PAGE
//======================================================

static void renderDeviceInfo()
{
    char buffer[32];

    drawHeader("DEVICE INFORMATION");

    oled.setFont(u8g2_font_5x8_tf);

    snprintf(
        buffer,
        sizeof(buffer),
        "Slave ID : %u",
        systemStatus.slaveId
    );

    oled.drawStr(0, 23, buffer);

    oled.drawStr(0, 33, "Firmware : v2.1");

    snprintf(
        buffer,
        sizeof(buffer),
        "Manifest : %u",
        systemStatus.manifestVersion
    );

    oled.drawStr(0, 43, buffer);

    snprintf(
        buffer,
        sizeof(buffer),
        "Sensors  : %u",
        systemStatus.sensorCount
    );

    oled.drawStr(0, 53, buffer);

    drawFooter("BACK: MAIN MENU");
}

//======================================================
// SYSTEM DIAGNOSTICS PAGE
//======================================================

static void renderDiagnostics()
{
    char buffer[32];

    drawHeader("SYSTEM DIAGNOSTICS");

    oled.setFont(u8g2_font_5x8_tf);

    snprintf(
        buffer,
        sizeof(buffer),
        "Uptime   : %lu sec",
        (unsigned long)systemStatus.uptimeSec
    );

    oled.drawStr(0, 22, buffer);

    snprintf(
        buffer,
        sizeof(buffer),
        "Free Heap: %lu KB",
        (unsigned long)(systemStatus.freeHeap / 1024)
    );

    oled.drawStr(0, 32, buffer);

    snprintf(
        buffer,
        sizeof(buffer),
        "TCP RX   : %lu",
        (unsigned long)systemStatus.tcpRxCounter
    );

    oled.drawStr(0, 42, buffer);

    snprintf(
        buffer,
        sizeof(buffer),
        "TCP TX   : %lu",
        (unsigned long)systemStatus.tcpTxCounter
    );

    oled.drawStr(0, 52, buffer);

    drawFooter("BACK: MAIN MENU");
}

//======================================================
// CONFIGURATION MENU RENDER
//======================================================

static void renderConfigurationMenu()
{
    drawHeader("CONFIGURATION");

    oled.setFont(u8g2_font_5x8_tf);

    for(
        uint8_t i = 0;
        i < CONFIG_VISIBLE_ITEMS;
        i++
    )
    {
        uint8_t itemIndex = configScroll + i;

        if(itemIndex >= CONFIG_COUNT)
        {
            break;
        }

        uint8_t y = 23 + (i * 10);

        if(itemIndex == configCursor)
        {
            oled.drawStr(0, y, ">");
        }

        oled.drawStr(
            9,
            y,
            configItems[itemIndex]
        );
    }

    if(saveError)
    {
        drawFooter("SAVE FAILED - CHECK NVS");
    }
    else
    {
        drawFooter("UP/DOWN: MOVE  OK: SELECT");
    }
}

//======================================================
// CONFIGURATION VALUE EDITOR RENDER
//======================================================

static void renderConfigurationEditor()
{
    char buffer[32];

    drawHeader("EDIT CONFIGURATION");

    oled.setFont(u8g2_font_5x8_tf);

    oled.drawStr(
        0,
        23,
        configItems[configCursor]
    );

    // Slave ID editor
    if(configCursor == CONFIG_SLAVE_ID)
    {
        snprintf(
            buffer,
            sizeof(buffer),
            "VALUE: %u",
            draftSettings.slaveId
        );

        oled.setFont(u8g2_font_6x12_tf);
        oled.drawStr(10, 43, buffer);

        drawFooter("UP/DOWN: CHANGE  OK: DONE");
    }

    // IP address editor
    else
    {
        IPAddress *ip = getEditingIP();

        if(ip != nullptr)
        {
            snprintf(
                buffer,
                sizeof(buffer),
                "%u.%u.%u.%u",
                (*ip)[0],
                (*ip)[1],
                (*ip)[2],
                (*ip)[3]
            );

            oled.setFont(u8g2_font_6x12_tf);
            oled.drawStr(0, 43, buffer);

            snprintf(
                buffer,
                sizeof(buffer),
                "OCTET: %u / 4",
                editOctet + 1
            );

            oled.setFont(u8g2_font_5x8_tf);
            oled.drawStr(0, 53, buffer);
        }

        drawFooter("UP/DOWN: VALUE  OK: NEXT");
    }
}

//======================================================
// SAVE CONFIRMATION RENDER
//======================================================

static void renderSaveConfirmation()
{
    drawHeader("SAVE CONFIGURATION");

    oled.setFont(u8g2_font_5x8_tf);

    oled.drawStr(0, 24, "Save all changes and");
    oled.drawStr(0, 34, "restart the device?");

    oled.setFont(u8g2_font_6x12_tf);

    oled.drawStr(18, 51, "> YES");

    drawFooter("OK: CONFIRM  BACK: CANCEL");
}

//======================================================
// CONFIGURATION PAGE ROUTER
//======================================================

static void renderConfiguration()
{
    if(confirmSave)
    {
        renderSaveConfirmation();
    }
    else if(configEditing)
    {
        renderConfigurationEditor();
    }
    else
    {
        renderConfigurationMenu();
    }
}

//======================================================
// DISPLAY RENDER ROUTER
//======================================================

static void renderDisplay()
{
    oled.clearBuffer();

    switch(currentPage)
    {
        case PAGE_HOME:
            renderHome();
            break;

        case PAGE_MONITORING:
            renderMonitoring();
            break;

        case PAGE_NETWORK:
            renderNetwork();
            break;

        case PAGE_DEVICE_INFO:
            renderDeviceInfo();
            break;

        case PAGE_DIAGNOSTICS:
            renderDiagnostics();
            break;

        case PAGE_CONFIGURATION:
            renderConfiguration();
            break;

        default:
            currentPage = PAGE_HOME;
            renderHome();
            break;
    }

    oled.sendBuffer();
}

//======================================================
// DISPLAY INITIALIZATION
//======================================================

void fieldflowDisplayBegin()
{
    // I2C sudah diinisialisasi oleh PCF8574.
    // Tidak perlu memanggil Wire.begin() kembali.

    oled.begin();

    oled.clearBuffer();

    oled.setFont(u8g2_font_6x12_tf);

    oled.drawStr(10, 20, "FIELD FLOW SLAVE");
    oled.drawStr(20, 40, "ESP32-S3 READY");

    oled.sendBuffer();

    delay(1000);

    currentPage = PAGE_HOME;

    menuCursor = 0;
    menuScroll = 0;

    renderDisplay();
}

//======================================================
// DISPLAY LOOP
//======================================================

void fieldflowDisplayLoop()
{
    FieldFlowButton event =
        fieldflowButtonGetEvent();

    // Main menu
    if(currentPage == PAGE_HOME)
    {
        handleMenuEvent(event);
    }

    // Configuration menu
    else if(currentPage == PAGE_CONFIGURATION)
    {
        handleEditorEvent(event);
    }

    // Other detail pages
    else
    {
        handleDetailEvent(event);
    }

    // OLED refresh interval
    if(millis() - lastRefresh < 200)
    {
        return;
    }

    lastRefresh = millis();

    renderDisplay();
}