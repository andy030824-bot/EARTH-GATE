
#include <Arduino.h>
#include <DHT.h>

// ===== 핀 배치 =====
#define PIN_SW       2
#define PIN_ECHO     3
#define PIN_TRIG     4
#define PIN_BUZZER  11

#define PIN_POT     A0
#define PIN_LDR     A1
#define PIN_DHT     A2
#define LED_GREEN   A3
#define LED_YELLOW  A4
#define LED_RED     A5

DHT dht(PIN_DHT, DHT22);

// ===== 상태 변수 =====
volatile bool stopRequested = false;
bool stopped = false;

unsigned long lastDHT = 0;
unsigned long lastPrint = 0;

float temperature = NAN;
float humidity = NAN;

// ===== 외부 인터럽트 =====
void onStop()
{
    stopRequested = true;
}

// ===== 초음파센서 =====
float readDistance()
{
    digitalWrite(PIN_TRIG, LOW);
    delayMicroseconds(2);

    digitalWrite(PIN_TRIG, HIGH);
    delayMicroseconds(10);
    digitalWrite(PIN_TRIG, LOW);

    unsigned long duration =
        pulseIn(PIN_ECHO, HIGH, 25000UL);

    if (duration == 0)
        return -1.0;

    return duration * 0.0343 / 2.0;
}

// ===== LED 제어 =====
void updateLED()
{
    if (stopped)
    {
        digitalWrite(LED_GREEN, LOW);
        digitalWrite(LED_YELLOW, LOW);
        digitalWrite(LED_RED, HIGH);
        return;
    }

    int step = (millis() / 1000) % 3;

    digitalWrite(LED_GREEN, step == 0);
    digitalWrite(LED_YELLOW, step == 1);
    digitalWrite(LED_RED, step == 2);
}

// ===== 초기화 =====
void setup()
{
    Serial.begin(38400);

    pinMode(PIN_SW, INPUT_PULLUP);
    pinMode(PIN_TRIG, OUTPUT);
    pinMode(PIN_ECHO, INPUT);
    pinMode(PIN_BUZZER, OUTPUT);

    pinMode(LED_GREEN, OUTPUT);
    pinMode(LED_YELLOW, OUTPUT);
    pinMode(LED_RED, OUTPUT);

    digitalWrite(PIN_TRIG, LOW);

    attachInterrupt(
        digitalPinToInterrupt(PIN_SW),
        onStop,
        FALLING
    );

    dht.begin();

    Serial.println("EARTH GATE Hardware Test");
    Serial.println("Press switch: STOP");
    Serial.println("Send r: RESET");
    Serial.println("Send b: BUZZER TEST");
}

// ===== 메인 루프 =====
void loop()
{
    unsigned long now = millis();

    // 비상정지 처리
    if (!stopped &&
        (stopRequested || digitalRead(PIN_SW) == LOW))
    {
        stopped = true;
        noTone(PIN_BUZZER);

        Serial.println("[EVENT] EMERGENCY STOP");
    }

    // UART 명령 처리
    while (Serial.available())
    {
        char cmd = Serial.read();

        if (cmd == 'r')
        {
            noInterrupts();

            if (digitalRead(PIN_SW) == HIGH)
            {
                stopRequested = false;
                stopped = false;
            }

            interrupts();

            if (!stopped)
                Serial.println("[EVENT] RESET");
        }

        if (cmd == 'b' && !stopped)
        {
            tone(PIN_BUZZER, 1500, 300);
            Serial.println("[EVENT] BUZZER TEST");
        }
    }

    // 온습도 측정: 2.5초 간격
    if (now - lastDHT >= 2500)
    {
        lastDHT = now;

        temperature = dht.readTemperature();
        humidity = dht.readHumidity();
    }

    updateLED();

    // 센서값 전송: 0.5초 간격
    if (now - lastPrint >= 500)
    {
        lastPrint = now;

        int pot = analogRead(PIN_POT);
        int light = analogRead(PIN_LDR);
        float distance = readDistance();

        Serial.print("POT=");
        Serial.print(pot);

        Serial.print(" | LDR=");
        Serial.print(light);

        Serial.print(" | TEMP=");
        Serial.print(temperature, 1);

        Serial.print(" C | HUM=");
        Serial.print(humidity, 1);

        Serial.print(" % | DIST=");
        Serial.print(distance, 1);

        Serial.print(" cm | SW=");
        Serial.print(digitalRead(PIN_SW));

        Serial.print(" | STATE=");
        Serial.println(stopped ? "STOP" : "NORMAL");
    }
}
