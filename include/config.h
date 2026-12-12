
#pragma once

#include <Arduino.h>

// ===== 입력장치 =====
constexpr uint8_t PIN_SW   = 2;
constexpr uint8_t PIN_ECHO = 3;
constexpr uint8_t PIN_TRIG = 4;

constexpr uint8_t PIN_POT = A0;
constexpr uint8_t PIN_LDR = A1;
constexpr uint8_t PIN_DHT = A2;

// ===== 출력장치 =====
constexpr uint8_t LED_GREEN  = A3;
constexpr uint8_t LED_YELLOW = A4;
constexpr uint8_t LED_RED    = A5;
constexpr uint8_t PIN_BUZZER = 11;

// ===== 외부 전원 장치 =====
constexpr uint8_t PIN_MOTOR_PWM  = 5;
constexpr uint8_t PIN_RELAY      = 6;
constexpr uint8_t PIN_MOTOR_IN1  = 7;
constexpr uint8_t PIN_MOTOR_IN2  = 8;
constexpr uint8_t PIN_MOTOR_STBY = 9;
constexpr uint8_t PIN_SERVO      = 10;
constexpr uint8_t PIN_NEOPIXEL   = 12;

constexpr uint8_t PIXEL_COUNT = 16;

// ===== UART =====
constexpr unsigned long BAUD_RATE = 38400;

// ===== 측정 주기 =====
constexpr unsigned long ADC_INTERVAL = 50;
constexpr unsigned long DIST_INTERVAL = 100;
constexpr unsigned long DHT_INTERVAL = 2500;
constexpr unsigned long STATUS_INTERVAL = 500;

// ===== FSM 설정 =====
constexpr unsigned long SCAN_DURATION = 3000;
constexpr unsigned long RESULT_DURATION = 2000;

constexpr float DETECT_DISTANCE = 20.0;
constexpr float CLEAR_DISTANCE  = 25.0;

// ===== 입국 심사 기준 =====
constexpr float TEMP_MIN = 10.0;
constexpr float TEMP_MAX = 40.0;

constexpr float HUM_MIN = 15.0;
constexpr float HUM_MAX = 90.0;

constexpr int DEFAULT_LIGHT_MIN = 350;

// ===== 외부 전원 장치 설정 =====
constexpr bool ENABLE_EXTERNAL_ACTUATORS = false;

// ===== 서보 차단기 각도 =====
constexpr uint8_t GATE_CLOSED = 10;
constexpr uint8_t GATE_OPEN = 85;

// ===== NeoPixel 밝기 =====
constexpr uint8_t PIXEL_BRIGHTNESS = 32;

// ===== 광학 검사 =====
constexpr int OPTICAL_DELTA_MIN = 40;

// ===== FSM 상태 정의 =====
enum class State : uint8_t
{
    IDLE,
    SCANNING,
    APPROVED,
    DENIED,
    WAIT_CLEAR,
    EMERGENCY_STOP
};