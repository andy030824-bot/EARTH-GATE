# EARTH GATE UART Protocol v1

38400 bps, 8N1, unsigned byte framing. Multi-byte integers are big endian.
`02 | CMD | LEN | DATA[LEN] | CRC8 | 03` (LEN 0..32).
CRC-8 polynomial 0x07, initial 0x00, MSB first, no reflection or final XOR;
computed over CMD, LEN, DATA only. Payload may contain 02/03: length determines boundaries.
Incomplete frame timeout: 100 ms between serviced bytes. Invalid CRC/ETX or length >32 is silently dropped.
Valid frames with unknown commands, wrong command lengths or invalid arguments receive NACK.
No sequence number: send one command at a time, wait for its response. Events/telemetry can arrive independently, including stop event before ACK (safety first).
After timeout, request STATUS/CONFIG to verify before retrying state-changing commands.

## PC -> UNO commands

| CMD | Name | LEN | DATA / response |
|---|---|---|---|
| 01 | PING | 0 | ACK |
| 02 | GET_STATUS | 0 | STATUS |
| 03 | GET_CONFIG | 0 | CONFIG |
| 10 | START_SCAN | 0 | ACK; IDLE, valid target and first DHT sample required |
| 11 | EMERGENCY_STOP | 0 | ACK; stop event may precede ACK |
| 12 | RESET | 0 | ACK; physical switch must be released, goes to WAIT_CLEAR |
| 13 | SET_MODE | 1 | 0 automatic, 1 manual; IDLE/WAIT_CLEAR only |
| 14 | ARM | 0 | ACK; compile-time enable, IDLE, clear area, switch released required |
| 15 | DISARM | 0 | ACK; if armed, stop and deactivate external devices |
| 20 | SET_THRESHOLD | 3 | ID (u8), value (i16); IDLE/WAIT_CLEAR only |
| 21 | SET_MOTOR_SPEED | 1 | 0..255 PWM request; PC source must be selected to apply |
| 22 | SET_SPEED_SRC | 1 | 0 potentiometer, 1 PC |
| 23 | CALIBRATE_LIGHT | 0 | ACK; USB mode only, IDLE/WAIT_CLEAR, light >=50; threshold=floor(light*0.7) |

Threshold IDs: 0=temp min, 1=temp max (tenths C, -400..800); 2=humidity min, 3=humidity max (tenths %, 0..1000); 4=USB light minimum (0..1023); 5=external optical delta minimum (1..1023). Min must be <= max.

## UNO -> PC

- 80 ACK, length 1: original CMD.
- 81 NACK, length 2: original CMD, error. Errors: 1 BAD_CMD, 2 BAD_LEN, 3 BAD_VALUE, 4 INVALID_STATE, 5 EXTERNAL_DISABLED, 6 SWITCH_PRESSED, 7 TOO_DARK, 8 NO_TARGET, 9 SENSOR_NOT_READY.
- 90 EVT_STATE, length 2: state, reason.
- A0 SENSOR_DATA (periodic approximately every 500ms) and B0 STATUS (solicited), length 23, identical layout below.
- B1 SCAN_RESULT, length 6: state(u8), reason(u8), pass(u16), fail(u16).
- B2 CONFIG, length 15: tempMin(i16), tempMax(i16), humMin(u16), humMax(u16), lightMin(u16), opticalMin(u16), mode(u8), speedSource(u8), pcPwm(u8).

### Status offsets (zero based)

| Offset | Type | Value |
|---:|---|---|
| 0 | u8 | state |
| 1 | u8 | flags |
| 2 | u16 | potentiometer ADC |
| 4 | u16 | light ADC |
| 6 | i16 | temperature x10; -32768 invalid |
| 8 | u16 | humidity x10; 65535 invalid |
| 10 | i16 | distance cm x10; -1 invalid/no echo |
| 12 | u16 | USB light minimum |
| 14 | i16 | light minus last scan baseline (valid as optical measurement during external scan) |
| 16 | u16 | approved count (saturates at 65535) |
| 18 | u16 | denied count (saturates at 65535) |
| 20 | u8 | PWM request, not measured RPM or actual running state |
| 21 | u8 | reason |
| 22 | u8 | progress 0..100 |

Flags: bit0 present; bit1 valid DHT; bit2 external armed (software, not voltage detection); bit3 compile-time external enable; bit4 switch pressed; bit5 manual mode; bit6 PC speed source; bit7 reserved.
State: 0 IDLE, 1 SCANNING, 2 APPROVED, 3 DENIED, 4 WAIT_CLEAR, 5 EMERGENCY_STOP.
Reason: 0 NONE, 1 TARGET_LOST, 2 DHT_ERROR, 3 TEMPERATURE, 4 HUMIDITY, 5 LIGHT_BLOCKED, 6 STOPPED.
Counts and settings are RAM-only and reset on board reset. Emergency stop is software-only, not a safety-rated stop. External hardware must remain disconnected in USB-only tests; do not enable without verified external power. DHT/NeoPixel interrupt masking may occasionally lose bytes; CRC/timeout detects malformed packets but cannot guarantee delivery.
