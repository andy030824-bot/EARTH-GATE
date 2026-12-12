
#include "config.h"
#include "sensors.h"
#include <DHT.h>

static DHT dht(PIN_DHT, DHT22);

static SensorData data = {
    0,
    0,
    NAN,
    NAN,
    -1.0,
    false,
    false
};

static unsigned long lastADC = 0;
static unsigned long lastDHT = 0;
static unsigned long lastDistance = 0;

static uint8_t detectCount = 0;
static uint8_t clearCount = 0;

// ===== 초음파 거리 측정 =====
static float readDistance()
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

    float distance = duration * 0.0343 / 2.0;

    if (distance < 2.0 || distance > 400.0)
        return -1.0;

    return distance;
}

// ===== 대상 감지 =====
static void updatePresence()
{
    if (data.distance >= 0 &&
        data.distance <= DETECT_DISTANCE)
    {
        clearCount = 0;

        if (detectCount < 3)
            detectCount++;

        if (detectCount >= 3)
            data.present = true;
    }
    else if (data.distance < 0 ||
             data.distance >= CLEAR_DISTANCE)
    {
        detectCount = 0;

        if (clearCount < 3)
            clearCount++;

        if (clearCount >= 3)
            data.present = false;
    }
    else
    {
        detectCount = 0;
        clearCount = 0;
    }
}

// ===== 센서 초기화 =====
void initSensors()
{
    pinMode(PIN_TRIG, OUTPUT);
    pinMode(PIN_ECHO, INPUT);

    pinMode(PIN_POT, INPUT);
    pinMode(PIN_LDR, INPUT);

    digitalWrite(PIN_TRIG, LOW);

    dht.begin();

    data.pot = analogRead(PIN_POT);
    data.light = analogRead(PIN_LDR);

    lastDHT = millis();
}

// ===== 센서 데이터 갱신 =====
void updateSensors()
{
    unsigned long now = millis();

    if (now - lastADC >= ADC_INTERVAL)
    {
        lastADC = now;

        data.pot = analogRead(PIN_POT);
        data.light = analogRead(PIN_LDR);
    }

    if (now - lastDistance >= DIST_INTERVAL)
    {
        lastDistance = now;

        data.distance = readDistance();
        updatePresence();
    }

    if (now - lastDHT >= DHT_INTERVAL)
    {
        lastDHT = now;

        data.humidity = dht.readHumidity();
        data.temperature = dht.readTemperature();

        data.dhtReady = true;
    }
}

// ===== 센서값 반환 =====
const SensorData& getSensors()
{
    return data;
}
