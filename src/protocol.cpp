#include "protocol.h"

namespace Proto {
uint8_t crcUpdate(uint8_t crc, uint8_t value) {
    crc ^= value;
    for (uint8_t i=0; i<8; ++i)
        crc = (crc & 0x80) ? uint8_t((crc << 1) ^ 0x07) : uint8_t(crc << 1);
    return crc;
}

void send(uint8_t cmd, const uint8_t* data, uint8_t len) {
    if (len > MAX_DATA) return;
    uint8_t crc = crcUpdate(crcUpdate(0, cmd), len);
    Serial.write(STX); Serial.write(cmd); Serial.write(len);
    for (uint8_t i=0; i<len; ++i) {
        Serial.write(data[i]); crc = crcUpdate(crc, data[i]);
    }
    Serial.write(crc); Serial.write(ETX);
}
void ack(uint8_t cmd) { send(ACK, &cmd, 1); }
void nack(uint8_t cmd, Error error) {
    const uint8_t d[] = {cmd, uint8_t(error)};
    send(NACK, d, sizeof(d));
}

enum Rx : uint8_t { WAIT_STX, READ_CMD, READ_LEN, READ_DATA, READ_CRC, READ_ETX };
static Rx rx = WAIT_STX;
static uint8_t cmd, len, pos, crc, receivedCrc;
static uint8_t buffer[MAX_DATA];
static unsigned long lastByte = 0;

static void restart(uint8_t b) {
    rx = (b == STX) ? READ_CMD : WAIT_STX;
}

void poll(Handler handler) {
    if (rx != WAIT_STX && millis() - lastByte >= 100UL) rx = WAIT_STX;
    // Bound work per loop so incoming traffic cannot starve the FSM.
    for (uint8_t i=0; i<32 && Serial.available(); ++i) {
        uint8_t b = uint8_t(Serial.read());
        lastByte = millis();
        switch (rx) {
            case WAIT_STX: if (b == STX) rx = READ_CMD; break;
            case READ_CMD: cmd=b; crc=crcUpdate(0,b); rx=READ_LEN; break;
            case READ_LEN:
                len=b; pos=0;
                if (len > MAX_DATA) { restart(b); break; }
                crc=crcUpdate(crc,b);
                rx=len ? READ_DATA : READ_CRC;
                break;
            case READ_DATA:
                buffer[pos++]=b; crc=crcUpdate(crc,b);
                if (pos==len) rx=READ_CRC;
                break;
            case READ_CRC: receivedCrc=b; rx=READ_ETX; break;
            case READ_ETX:
                if (b==ETX && receivedCrc==crc) {
                    rx=WAIT_STX;
                    handler(cmd,buffer,len);
                } else restart(b); // malformed frames are discarded silently
                break;
        }
    }
}
}
