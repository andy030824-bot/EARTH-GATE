
#include "actuators.h"
#include <Servo.h>
#include <Adafruit_NeoPixel.h>

// ===== 장치 객체 =====
static Servo gate;

static Adafruit_NeoPixel pixels(
    PIXEL_COUNT,
    PIN_NEOPIXEL,
    NEO_GRBW + NEO_KHZ800
);

static bool armed = false;
static uint8_t lastProgress = 255;

// ===== 외부 장치 핀 목록 =====
static const uint8_t externalPins[] = {
    PIN_MOTOR_PWM,
    PIN_MOTOR_IN1,
    PIN_MOTOR_IN2,
    PIN_MOTOR_STBY,
    PIN_RELAY,
    PIN_SERVO,
    PIN_NEOPIXEL
};

// ===== 외부 핀 비활성화 =====
static void disablePins()
{
    for (uint8_t pin : externalPins)
    {
        digitalWrite(pin, LOW);
        pinMode(pin, INPUT);
    }
}

// ===== 안전한 출력 초기화 =====
static void initOutput(uint8_t pin)
{
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
}

// ===== 릴레이 =====
static void setRelay(bool on)
{
    digitalWrite(PIN_RELAY, on ? HIGH : LOW);
}

// ===== DC 모터 정지 =====
static void stopMotor()
{
    digitalWrite(PIN_MOTOR_STBY, LOW);
    analogWrite(PIN_MOTOR_PWM, 0);

    digitalWrite(PIN_MOTOR_IN1, LOW);
    digitalWrite(PIN_MOTOR_IN2, LOW);
}

// ===== DC 모터 속도 제어 =====
static void setMotorSpeed(uint8_t pwm)
{
    if (pwm == 0)
    {
        stopMotor();
        return;
    }

    // 정방향 회전
    digitalWrite(PIN_MOTOR_IN1, HIGH);
    digitalWrite(PIN_MOTOR_IN2, LOW);

    analogWrite(PIN_MOTOR_PWM, pwm);
    digitalWrite(PIN_MOTOR_STBY, HIGH);
}

// ===== NeoPixel 색상 출력 =====
static void showRing(
    uint8_t r,
    uint8_t g,
    uint8_t b,
    uint8_t count
)
{
    pixels.clear();

    if (count > PIXEL_COUNT)
        count = PIXEL_COUNT;

    for (uint8_t i = 0; i < count; i++)
    {
        pixels.setPixelColor(
            i,
            pixels.Color(r, g, b, 0)
        );
    }

    pixels.show();
}

// ===== 외부 장치 초기화 =====
void initActuators()
{
    armed = false;
    disablePins();
}

// ===== 외부 장치 활성화 =====
bool armActuators()
{
    if (!ENABLE_EXTERNAL_ACTUATORS)
        return false;

    if (armed)
        return true;

    initOutput(PIN_MOTOR_PWM);
    initOutput(PIN_MOTOR_IN1);
    initOutput(PIN_MOTOR_IN2);
    initOutput(PIN_MOTOR_STBY);
    initOutput(PIN_RELAY);

    stopMotor();
    setRelay(false);

    // 서보 초기 위치
    gate.write(GATE_CLOSED);
    gate.attach(PIN_SERVO);

    // NeoPixel 초기화
    pixels.begin();
    pixels.setBrightness(PIXEL_BRIGHTNESS);
    pixels.clear();
    pixels.show();

    armed = true;

    return true;
}

// ===== 외부 장치 비활성화 =====
void disarmActuators()
{
    if (!armed)
        return;

    stopMotor();
    setRelay(false);

    gate.detach();

    pixels.clear();
    pixels.show();

    disablePins();

    armed = false;
}

// ===== 외부 장치 활성 상태 =====
bool externalArmed()
{
    return armed;
}

// ===== FSM 상태에 따른 장치 제어 =====
void setActuatorState(State state)
{
    if (!armed)
        return;

    lastProgress = 255;

    stopMotor();
    setRelay(false);

    switch (state)
    {
        case State::IDLE:

            gate.write(GATE_CLOSED);
            showRing(0, 0, 255, 3);
            break;

        case State::SCANNING:

            gate.write(GATE_CLOSED);

            // 광학 검사 조명 ON
            setRelay(true);

            showRing(255, 180, 0, 1);
            break;

        case State::APPROVED:

            gate.write(GATE_OPEN);

            showRing(
                0, 255, 0, PIXEL_COUNT
            );

            break;

        case State::DENIED:

            gate.write(GATE_CLOSED);

            showRing(
                255, 0, 0, PIXEL_COUNT
            );

            break;

        case State::WAIT_CLEAR:

            // 차단기는 이전 위치 유지
            showRing(0, 0, 255, 3);
            break;

        case State::EMERGENCY_STOP:

            // 모터와 릴레이는 정지
            // 서보에는 새 이동 명령을 보내지 않음
            showRing(
                255, 0, 0, PIXEL_COUNT
            );

            break;
    }
}

// ===== 검사 중 연속 제어 =====
void updateActuators(
    State state,
    unsigned long elapsed,
    int pot
)
{
    if (!armed)
        return;

    if (state != State::SCANNING)
        return;

    // 검사 조명이 안정된 후 모터 구동
    if (elapsed >= 500)
    {
        uint8_t pwm = map(
            pot, 0, 1023, 0, 255
        );

        setMotorSpeed(pwm);
    }

    // 검사 진행률 계산
    if (elapsed > SCAN_DURATION)
        elapsed = SCAN_DURATION;

    uint8_t progress =
        elapsed * PIXEL_COUNT / SCAN_DURATION;

    if (progress == 0)
        progress = 1;

    if (progress != lastProgress)
    {
        lastProgress = progress;

        showRing(255, 180, 0, progress);
    }
}
