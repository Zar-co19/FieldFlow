#include "fieldflow_port_map.h"
#include "fieldflow_logger.h"

// FieldFlow Slave port map based on Schematic_FieldFlow-Slave_2026-10-29.pdf
uint8_t fieldflowResolvePort(const String &port)
{
    // Digital terminal blocks
    if (port == "NIO1") return 38;
    if (port == "NIO2") return 37;
    if (port == "NIO3") return 36;
    if (port == "NIO4") return 35;
    if (port == "NIO5") return 42;
    if (port == "NIO6") return 41;
    if (port == "NIO7") return 40;
    if (port == "NIO8") return 39;

    // Analog inputs
    if (port == "AI1") return 7;
    if (port == "AI2") return 3;
    if (port == "AI3") return 2;
    if (port == "AI4") return 1;

    // Shared I2C resource. Drivers must initialize both SDA and SCL.
    if (port == "I2C") return 8;       // representative pin: SDA
    if (port == "I2C_SDA") return 8;
    if (port == "I2C_SCL") return 9;

    // Dedicated UART expansion J4: RX=GPIO4, TX=GPIO5, CTRL=GPIO6.
    // UART resource resolves to its RX pin; the driver owns the TX mapping.
    if (port == "UART") return 4;
    if (port == "UART1") return 4;
    if (port == "UART_RX") return 4;
    if (port == "UART1_RX") return 4;
    if (port == "UART_TX") return 5;
    if (port == "UART1_TX") return 5;
    if (port == "UART_CTRL") return 6;
    if (port == "UART1_CTRL") return 6;

    fieldflowLogWarn(("INVALID PORT : " + port).c_str());
    return 255;
}
