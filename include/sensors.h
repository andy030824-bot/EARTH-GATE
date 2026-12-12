
#pragma once

#include <Arduino.h>

struct SensorData
{
    int pot;
    int light;

    float temperature;
    float humidity;
    float distance;

    bool present;
    bool dhtReady;
};

void initSensors();
void updateSensors();

const SensorData& getSensors();
