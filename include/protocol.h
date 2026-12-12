#pragma once
#include <Arduino.h>

namespace Proto {
constexpr uint8_t STX = 0x02, ETX = 0x03, MAX_DATA = 32;
enum Command : uint8_t {
    PING=0x01, GET_STATUS=0x02, GET_CONFIG=0x03,
    START_SCAN=0x10, EMERGENCY_STOP=0x11, RESET=0x12,
    SET_MODE=0x13, ARM=0x14, DISARM=0x15,
    SET_THRESHOLD=0x20, SET_MOTOR_SPEED=0x21,
    SET_SPEED_SRC=0x22, CALIBRATE_LIGHT=0x23, SET_PERMIT_RANGE=0x24,
    ACK=0x80, NACK=0x81, EVT_STATE=0x90, SENSOR_DATA=0xA0,
    STATUS=0xB0, SCAN_RESULT=0xB1, CONFIG=0xB2
};
enum Error : uint8_t {
    BAD_CMD=1, BAD_LEN=2, BAD_VALUE=3, INVALID_STATE=4,
    EXTERNAL_DISABLED=5, SWITCH_PRESSED=6, TOO_DARK=7,
    NO_TARGET=8, SENSOR_NOT_READY=9
};
using Handler = void (*)(uint8_t cmd, const uint8_t* data, uint8_t len);
uint8_t crcUpdate(uint8_t crc, uint8_t value);
void poll(Handler handler);
void send(uint8_t cmd, const uint8_t* data, uint8_t len);
void ack(uint8_t cmd);
void nack(uint8_t cmd, Error error);
inline void put16(uint8_t* p, uint16_t v) {
    p[0] = uint8_t(v >> 8); p[1] = uint8_t(v);
}
inline uint16_t get16(const uint8_t* p) {
    return (uint16_t(p[0]) << 8) | p[1];
}
}
