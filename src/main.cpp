#include <Arduino.h>

void setup()
{
    Serial.begin(38400);
    pinMode(LED_BUILTIN, OUTPUT);

    Serial.println("EARTH GATE Project Start");
}

void loop()
{
    digitalWrite(LED_BUILTIN, HIGH);
    Serial.println("System Online");
    delay(500);

    digitalWrite(LED_BUILTIN, LOW);
    delay(500);
}