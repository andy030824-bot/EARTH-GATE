
#include <Arduino.h>
#include "config.h"
#include "sensors.h"
#include "actuators.h"

// ===== FSM 상태 정의 =====

static State state = State::IDLE;

static unsigned long stateStarted = 0;
static unsigned long lastStatus = 0;

static volatile bool stopRequested = false;
static uint8_t alarmStep = 255;

static uint16_t approvedCount = 0;
static uint16_t deniedCount = 0;

static int lightMin = DEFAULT_LIGHT_MIN;
static int opticalBaseline = 0;

static const __FlashStringHelper* reason = nullptr;
// ===== 비상정지 ISR =====
void onEmergencyStop()
{
    stopRequested = true;
}

// ===== 상태 이름 반환 =====
const __FlashStringHelper* stateName()
{
    switch (state)
    {
        case State::IDLE:
            return F("IDLE");

        case State::SCANNING:
            return F("SCANNING");

        case State::APPROVED:
            return F("APPROVED");

        case State::DENIED:
            return F("DENIED");

        case State::WAIT_CLEAR:
            return F("WAIT_CLEAR");

        case State::EMERGENCY_STOP:
            return F("EMERGENCY_STOP");
    }

    return F("UNKNOWN");
}

// ===== LED 제어 =====
void setLED(bool green, bool yellow, bool red)
{
    digitalWrite(LED_GREEN, green);
    digitalWrite(LED_YELLOW, yellow);
    digitalWrite(LED_RED, red);
}

// ===== 상태 전이 =====
void changeState(State next)
{
    state = next;
    stateStarted = millis();

    noTone(PIN_BUZZER);
    alarmStep = 255;

    // 검사 조명이 켜지기 전 밝기 저장
    if (next == State::SCANNING)
    {
        opticalBaseline = getSensors().light;
    }

    // 상태에 따른 출력 제어
    switch (state)
    {
        case State::IDLE:
            setLED(false, false, false);
            break;

        case State::SCANNING:
            setLED(false, true, false);
            tone(PIN_BUZZER, 1200, 150);
            break;

        case State::APPROVED:
            setLED(true, false, false);
            tone(PIN_BUZZER, 2200, 250);
            break;

        case State::DENIED:
            setLED(false, false, true);
            tone(PIN_BUZZER, 400, 600);
            break;

        case State::WAIT_CLEAR:
            setLED(false, false, false);
            break;

        case State::EMERGENCY_STOP:
            setLED(false, false, true);
            break;
    }

    setActuatorState(state);


    Serial.print(F("[STATE] "));
    Serial.println(stateName());
}

// ===== 입국 심사 =====
const __FlashStringHelper* evaluate()
{
    const SensorData& s = getSensors();

    if (!s.present ||
        s.distance < 0 ||
        s.distance >= CLEAR_DISTANCE)
    {
        return F("TARGET_LOST");
    }

    if (isnan(s.temperature) ||
        isnan(s.humidity))
    {
        return F("DHT_ERROR");
    }

    if (s.temperature < TEMP_MIN ||
        s.temperature > TEMP_MAX)
    {
        return F("TEMPERATURE");
    }

    if (s.humidity < HUM_MIN ||
        s.humidity > HUM_MAX)
    {
        return F("HUMIDITY");
    }

    // 외부 전원 장치가 활성화된 경우
if (externalArmed())
{
    int delta = s.light - opticalBaseline;

    if (delta < OPTICAL_DELTA_MIN)
    {
        return F("LIGHT_BLOCKED");
    }
}
// USB 테스트 모드
else
{
    if (s.light < lightMin)
    {
        return F("LIGHT_BLOCKED");
    }
}

return nullptr;
}

// ===== FSM 실행 =====
void updateFSM()
{
    const SensorData& s = getSensors();

    unsigned long elapsed =
        millis() - stateStarted;

    switch (state)
    {
        case State::IDLE:

            if (s.present && s.dhtReady)
            {
                reason = F("NONE");
                changeState(State::SCANNING);
            }

            break;

        case State::SCANNING:

            if (elapsed >= SCAN_DURATION)
            {
                const __FlashStringHelper* result =
                    evaluate();

                if (result == nullptr)
                {
                    approvedCount++;
                    reason = F("NONE");

                    changeState(State::APPROVED);
                }
                else
                {
                    deniedCount++;
                    reason = result;

                    changeState(State::DENIED);

                    Serial.print(F("[REASON] "));
                    Serial.println(reason);
                }
            }

            break;

        case State::APPROVED:
        case State::DENIED:

            if (elapsed >= RESULT_DURATION)
            {
                changeState(State::WAIT_CLEAR);
            }

            break;

        case State::WAIT_CLEAR:

            if (!s.present)
            {
                changeState(State::IDLE);
            }

            break;

        case State::EMERGENCY_STOP:

            // RESET 명령을 기다림
            break;
    }
}


 // ===== 비상정지 경고음 =====
void updateEmergencyAlarm()
{
    if (state != State::EMERGENCY_STOP)
        return;

    unsigned long elapsed =
        millis() - stateStarted;

    // 3초가 지나면 경고음 종료
    if (elapsed >= 3000)
    {
        if (alarmStep != 254)
        {
            noTone(PIN_BUZZER);
            alarmStep = 254;
        }

        return;
    }

    // 200ms 단위로 경고음 단계 구분
    uint8_t step = elapsed / 200;

    // 동일한 단계에서는 다시 실행하지 않음
    if (step == alarmStep)
        return;

    alarmStep = step;

    switch (step % 5)
    {
        case 0:
            tone(PIN_BUZZER, 1500, 100);
            break;

        case 1:
            tone(PIN_BUZZER, 1500, 100);
            break;

        case 2:
            tone(PIN_BUZZER, 2300, 180);
            break;

        case 3:
        case 4:
            noTone(PIN_BUZZER);
            break;
    }
}

// ===== 비상정지 확인 =====
void checkEmergencyStop()
{
    if (state != State::EMERGENCY_STOP &&
        (stopRequested ||
         digitalRead(PIN_SW) == LOW))
    {
        changeState(State::EMERGENCY_STOP);
    }
}

// ===== RESET 처리 =====
void resetSystem()
{
    bool canReset = false;

    noInterrupts();

    if (digitalRead(PIN_SW) == HIGH)
    {
        stopRequested = false;
        canReset = true;
    }

    interrupts();

    if (canReset)
    {
        reason = F("NONE");

        changeState(State::WAIT_CLEAR);

        Serial.println(F("[EVENT] RESET"));
    }
    else
    {
        Serial.println(F("[ERROR] SWITCH PRESSED"));
    }
}

// ===== 임시 UART 명령 =====
void handleSerial()
{
    // 한 번에 최대 16바이트만 처리
    for (uint8_t i = 0;
         i < 16 && Serial.available();
         i++)
    {
        char cmd = Serial.read();

        if (cmd == 'r')
        {
            resetSystem();
        }
        else if (cmd == 'e')
        {
            stopRequested = true;
            checkEmergencyStop();
        }
        
else if (cmd == 'a')
{
    if (!ENABLE_EXTERNAL_ACTUATORS)
    {
        Serial.println(
            F("[ERROR] EXTERNAL_DISABLED")
        );
    }
    else if (state == State::IDLE &&
             !getSensors().present &&
             digitalRead(PIN_SW) == HIGH)
    {
        if (armActuators())
        {
            setActuatorState(state);

            Serial.println(
                F("[EVENT] EXTERNAL_ARMED")
            );
        }
    }
    else
    {
        Serial.println(
            F("[ERROR] INVALID STATE")
        );
    }
}
else if (cmd == 'x')
{
    if (externalArmed())
    {
        stopRequested = true;
        checkEmergencyStop();

        disarmActuators();
    }

    Serial.println(
        F("[EVENT] EXTERNAL_DISARMED")
    );
}

        else if (cmd == 'c')
        {
            if (state == State::IDLE ||
                state == State::WAIT_CLEAR)
            {
                int light = getSensors().light;

                if (light >= 50)
                {
                    lightMin = light * 7L / 10;

                    Serial.print(F("[CALIBRATION] LIGHT_MIN="));
                    Serial.println(lightMin);
                }
                else
                {
                    Serial.println(F("[ERROR] TOO DARK"));
                }
            }
            else
            {
                Serial.println(F("[ERROR] INVALID STATE"));
            }
        }
    }
}

// ===== 상태 출력 =====
void printStatus()
{
    const SensorData& s = getSensors();

    Serial.print(F("STATE="));
    Serial.print(stateName());

    Serial.print(F(" | POT="));
    Serial.print(s.pot);

    Serial.print(F(" | PWM_REQ="));
    Serial.print(map(s.pot, 0, 1023, 0, 255));

    Serial.print(F(" | LDR="));
    Serial.print(s.light);

    Serial.print(F(" | LIGHT_MIN="));
    Serial.print(lightMin);

    Serial.print(F(" | TEMP="));
    Serial.print(s.temperature, 1);

    Serial.print(F(" | HUM="));
    Serial.print(s.humidity, 1);

    Serial.print(F(" | DIST="));
    Serial.print(s.distance, 1);

    Serial.print(F(" | PASS="));
    Serial.print(approvedCount);

    Serial.print(F(" | FAIL="));
    Serial.print(deniedCount);
    Serial.print(F(" | EXT="));
    Serial.print(
    externalArmed() ? F("ON") : F("OFF")
    );

    Serial.print(F(" | LIGHT_DELTA="));
    Serial.print(s.light - opticalBaseline);
    Serial.print(F(" | REASON="));
    Serial.println(reason);
}

// ===== 초기화 =====
void setup()
{
    Serial.begin(BAUD_RATE);

    reason = F("NONE");

    initActuators();

    pinMode(PIN_SW, INPUT_PULLUP);

    pinMode(LED_GREEN, OUTPUT);
    pinMode(LED_YELLOW, OUTPUT);
    pinMode(LED_RED, OUTPUT);

    pinMode(PIN_BUZZER, OUTPUT);

    setLED(false, false, false);
    digitalWrite(PIN_BUZZER, LOW);

    initSensors();

    attachInterrupt(
        digitalPinToInterrupt(PIN_SW),
        onEmergencyStop,
        FALLING
    );

    Serial.println(F("======================"));
    Serial.println(F("EARTH GATE - USB TEST"));
    Serial.println(F("r : Reset"));
    Serial.println(F("e : Emergency Stop"));
    Serial.println(F("c : Calibrate Light"));
    Serial.println(F("a : Arm external devices"));
    Serial.println(F("x : Disarm external devices"));
    Serial.println(F("======================"));
    

    changeState(State::IDLE);
}

// ===== 메인 루프 =====


void loop()
{
    checkEmergencyStop();

    handleSerial();

    checkEmergencyStop();

    updateSensors();

    checkEmergencyStop();

    updateFSM();

    // 비상정지 경고음
    updateEmergencyAlarm();

    // 외부 장치 연속 제어
    updateActuators(
        state,
        millis() - stateStarted,
        getSensors().pot
    );

    unsigned long now = millis();

    if (now - lastStatus >= STATUS_INTERVAL)
    {
        lastStatus = now;
        printStatus();
    }
}


