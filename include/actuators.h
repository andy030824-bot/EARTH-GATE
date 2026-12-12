
#pragma once

#include "config.h"

void initActuators();

bool armActuators();
void disarmActuators();

bool externalArmed();

void setActuatorState(State state);

void updateActuators(
    State state,
    unsigned long elapsed,
    int pot
);
