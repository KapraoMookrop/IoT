/**
 * @file tharit_rs485_modbus.ino
 * @brief ESP32-S3 Modbus RTU Master for THARIT-EXP-RS485-01 (ISORS485 Module V1)
 *        Reads Temperature & Humidity from XY-MD02 (SHT20) Industrial Sensor.
 *
 * Hardware Connections (ESP32-S3 <-> PCB v2 J1 Header):
 *   - 5V / VBUS  -> J1 Pin 1 (5V)
 *   - 3V3        -> J1 Pin 2 (3V3)
 *   - GPIO17     -> J1 Pin 3 (TX)
 *   - GPIO16     -> J1 Pin 4 (RX)
 *   - GPIO04     -> J1 Pin 5 (DIR)  [Set JP2 jumper to 1-2: MCU_DIR]
 *   - GND        -> J1 Pin 6 (GND)
 *
 * Sensor Connections (XY-MD02 <-> ISORS485 Module V1 Screw Terminal):
 *   - Yellow (A+)      -> A/+
 *   - Green/White (B-) -> B/-
 *   - Black (GND)      -> G1 (Isolated Bus GND)
 *   - Red (V+)         -> External 5V-24V DC (or 5V)
 */

#include <Arduino.h>

// -----------------------------------------------------------------------------
// Pin & UART Configuration
// -----------------------------------------------------------------------------
#define RS485_TX_PIN    17    // UART2 TX -> J1 Pin 3 (TX)
#define RS485_RX_PIN    16    // UART2 RX -> J1 Pin 4 (RX)
#define RS485_DIR_PIN   4     // DE /RE   -> J1 Pin 5 (DIR)

#define RS485_BAUD      9600
#define MODBUS_SLAVE_ID 0x01  // Default XY-MD02 Slave ID
#define POLL_INTERVAL_MS 2000

HardwareSerial RS485Serial(2);

// -----------------------------------------------------------------------------
// Modbus CRC-16 (Polynomial 0xA001, Init 0xFFFF)
// -----------------------------------------------------------------------------
uint16_t modbusCRC16(const uint8_t *buf, size_t len) {
    uint16_t crc = 0xFFFF;
    for (size_t i = 0; i < len; i++) {
        crc ^= buf[i];
        for (uint8_t bit = 0; bit < 8; bit++) {
            if (crc & 0x0001) {
                crc = (crc >> 1) ^ 0xA001;
            } else {
                crc >>= 1;
            }
        }
    }
    return crc;
}

// -----------------------------------------------------------------------------
// Send & Receive Modbus RTU Frame (Half-Duplex)
// -----------------------------------------------------------------------------
void rs485SendFrame(const uint8_t *frame, size_t len) {
    // Clear any stale RX bytes before transmitting
    while (RS485Serial.available()) {
        RS485Serial.read();
    }

    // Switch transceiver to Transmit Mode (DE = HIGH, /RE = HIGH)
    digitalWrite(RS485_DIR_PIN, HIGH);
    delayMicroseconds(100);

    RS485Serial.write(frame, len);
    RS485Serial.flush();  // Wait until the last stop bit is physically shifted out

    // Switch back to Receive Mode immediately
    delayMicroseconds(100);
    digitalWrite(RS485_DIR_PIN, LOW);
}

bool readXYMD02(uint8_t slaveId, float &tempC, float &humidPct) {
    // Function Code 0x04 (Read Input Registers): Start Addr 0x0001, Qty 0x0002
    // Reg 0x0001 = Temperature (x0.1 C), Reg 0x0002 = Humidity (x0.1 %RH)
    uint8_t req[8];
    req[0] = slaveId;
    req[1] = 0x04;
    req[2] = 0x00;
    req[3] = 0x01;
    req[4] = 0x00;
    req[5] = 0x02;

    uint16_t crc = modbusCRC16(req, 6);
    req[6] = crc & 0xFF;         // CRC Low byte
    req[7] = (crc >> 8) & 0xFF;  // CRC High byte

    Serial.print("[TX] ");
    for (int i = 0; i < 8; i++) {
        if (req[i] < 0x10) Serial.print("0");
        Serial.print(req[i], HEX);
        Serial.print(" ");
    }
    Serial.println();

    rs485SendFrame(req, sizeof(req));

    // Expected response: [ID][0x04][0x04][TempH][TempL][HumH][HumL][CRCL][CRCH] = 9 bytes
    uint8_t resp[9];
    size_t idx = 0;
    uint32_t startMs = millis();
    const uint32_t timeoutMs = 300;

    while ((millis() - startMs) < timeoutMs && idx < sizeof(resp)) {
        if (RS485Serial.available()) {
            resp[idx++] = RS485Serial.read();
        }
    }

    if (idx == 0) {
        Serial.println("[ERR] No response (Timeout). Check A+/B- polarity, sensor power, or JP2 jumper (1-2).");
        return false;
    }

    Serial.print("[RX] ");
    for (size_t i = 0; i < idx; i++) {
        if (resp[i] < 0x10) Serial.print("0");
        Serial.print(resp[i], HEX);
        Serial.print(" ");
    }
    Serial.println();

    if (idx < 9) {
        Serial.printf("[ERR] Incomplete frame (%u/9 bytes).\n", (unsigned)idx);
        return false;
    }

    uint16_t rxCrc = (uint16_t)resp[7] | ((uint16_t)resp[8] << 8);
    uint16_t calcCrc = modbusCRC16(resp, 7);
    if (rxCrc != calcCrc) {
        Serial.printf("[ERR] CRC mismatch (RX=0x%04X, Calc=0x%04X).\n", rxCrc, calcCrc);
        return false;
    }

    if (resp[0] != slaveId || resp[1] != 0x04 || resp[2] != 0x04) {
        Serial.println("[ERR] Unexpected Modbus header.");
        return false;
    }

    // Signed 16-bit for Temperature (supports negative temperatures)
    int16_t rawTemp = (int16_t)(((uint16_t)resp[3] << 8) | resp[4]);
    uint16_t rawHum = ((uint16_t)resp[5] << 8) | resp[6];

    tempC = rawTemp / 10.0f;
    humidPct = rawHum / 10.0f;
    return true;
}

// -----------------------------------------------------------------------------
// Arduino Setup & Loop
// -----------------------------------------------------------------------------
void setup() {
    Serial.begin(115200);
    delay(500);

    pinMode(RS485_DIR_PIN, OUTPUT);
    digitalWrite(RS485_DIR_PIN, LOW);  // Default to Receive Mode

    RS485Serial.begin(RS485_BAUD, SERIAL_8N1, RS485_RX_PIN, RS485_TX_PIN);

    Serial.println("====================================================");
    Serial.println(" THARIT-EXP-RS485-01 | XY-MD02 Modbus RTU Reader");
    Serial.printf(" TX=GPIO%d, RX=GPIO%d, DIR=GPIO%d @ %d bps\n",
                  RS485_TX_PIN, RS485_RX_PIN, RS485_DIR_PIN, RS485_BAUD);
    Serial.println("====================================================");
}

void loop() {
    float temperature = 0.0f;
    float humidity = 0.0f;

    if (readXYMD02(MODBUS_SLAVE_ID, temperature, humidity)) {
        Serial.printf("[OK] Temp: %.1f C | Humidity: %.1f %%RH\n\n", temperature, humidity);
    } else {
        Serial.println();
    }

    delay(POLL_INTERVAL_MS);
}
