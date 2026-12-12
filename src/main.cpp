#include <Arduino.h>
#include "config.h"
#include "sensors.h"
#include "actuators.h"
#include "protocol.h"

static State state = State::IDLE;
static unsigned long stateStarted=0, lastStatus=0;
static volatile bool stopRequested=false;
static uint8_t alarmStep=255;
static uint16_t approvedCount=0, deniedCount=0;
static int lightMin=DEFAULT_LIGHT_MIN, opticalMin=OPTICAL_DELTA_MIN, opticalBaseline=0;
static int16_t tempMin=int16_t(TEMP_MIN*10), tempMax=int16_t(TEMP_MAX*10);
static uint16_t humMin=uint16_t(HUM_MIN*10), humMax=uint16_t(HUM_MAX*10);
static bool manualMode=false, pcSpeed=false;
static uint8_t pcPwm=128;

enum Reason : uint8_t { NONE=0, TARGET_LOST=1, DHT_ERROR=2, TEMPERATURE=3,
                        HUMIDITY=4, LIGHT_BLOCKED=5, STOPPED=6 };
static Reason reason=NONE;

void onEmergencyStop() { stopRequested=true; }
static void setLED(bool g,bool y,bool r) {
    digitalWrite(LED_GREEN,g); digitalWrite(LED_YELLOW,y); digitalWrite(LED_RED,r);
}
static uint8_t requestedPwm() {
    return pcSpeed ? pcPwm : uint8_t(map(getSensors().pot,0,1023,0,255));
}
static int actuatorPot() {
    // The existing actuator module accepts a 0..1023 ADC-equivalent value.
    // Round upward so its floor mapping to PWM produces the exact PC duty.
    return pcSpeed ? int((uint32_t(pcPwm)*1023+254)/255) : getSensors().pot;
}
static void stateEvent() {
    const uint8_t d[]={uint8_t(state),uint8_t(reason)};
    Proto::send(Proto::EVT_STATE,d,sizeof(d));
}
static void changeState(State next) {
    state=next; stateStarted=millis(); alarmStep=255;
    noTone(PIN_BUZZER);
    if(next==State::SCANNING) opticalBaseline=getSensors().light;
    switch(state) {
        case State::IDLE: setLED(false,false,false); break;
        case State::SCANNING: setLED(false,true,false); tone(PIN_BUZZER,1200,150); break;
        case State::APPROVED: setLED(true,false,false); tone(PIN_BUZZER,2200,250); break;
        case State::DENIED: setLED(false,false,true); tone(PIN_BUZZER,400,600); break;
        case State::WAIT_CLEAR: setLED(false,false,false); break;
        case State::EMERGENCY_STOP: setLED(false,false,true); break;
    }
    setActuatorState(state);
    stateEvent();
}
static void stopSystem() {
    if(state!=State::EMERGENCY_STOP) {
        reason=STOPPED; changeState(State::EMERGENCY_STOP);
    }
}
static void checkEmergencyStop() {
    if(stopRequested || digitalRead(PIN_SW)==LOW) stopSystem();
}
static void updateEmergencyAlarm() {
    if(state!=State::EMERGENCY_STOP) return;
    unsigned long elapsed=millis()-stateStarted;
    if(elapsed>=3000) {
        if(alarmStep!=254) { noTone(PIN_BUZZER); alarmStep=254; }
        return;
    }
    uint8_t step=elapsed/200;
    if(step==alarmStep) return;
    alarmStep=step;
    switch(step%5) {
        case 0: case 1: tone(PIN_BUZZER,1500,100); break;
        case 2: tone(PIN_BUZZER,2300,180); break;
        default: noTone(PIN_BUZZER); break;
    }
}
static bool dhtValid() {
    const auto& s=getSensors();
    return s.dhtReady && !isnan(s.temperature) && !isnan(s.humidity);
}
static Reason evaluate() {
    const auto& s=getSensors();
    if(!s.present || s.distance<0 || s.distance>=CLEAR_DISTANCE) return TARGET_LOST;
    if(!dhtValid()) return DHT_ERROR;
    if(s.temperature*10<tempMin || s.temperature*10>tempMax) return TEMPERATURE;
    if(s.humidity*10<humMin || s.humidity*10>humMax) return HUMIDITY;
    if(externalArmed() ? s.light-opticalBaseline<opticalMin : s.light<lightMin)
        return LIGHT_BLOCKED;
    return NONE;
}
static void resultEvent() {
    uint8_t d[6]={uint8_t(state),uint8_t(reason),0,0,0,0};
    Proto::put16(d+2,approvedCount); Proto::put16(d+4,deniedCount);
    Proto::send(Proto::SCAN_RESULT,d,sizeof(d));
}
static bool readyToScan() {
    const auto& s=getSensors();
    return s.present && s.distance>=2.0 && s.distance<CLEAR_DISTANCE && s.dhtReady;
}
static void updateFSM() {
    unsigned long elapsed=millis()-stateStarted;
    switch(state) {
        case State::IDLE:
            if(!manualMode && readyToScan()) { reason=NONE; changeState(State::SCANNING); }
            break;
        case State::SCANNING:
            if(elapsed>=SCAN_DURATION) {
                reason=evaluate();
                if(reason==NONE) {
                    if(approvedCount!=65535U) ++approvedCount;
                    changeState(State::APPROVED);
                } else {
                    if(deniedCount!=65535U) ++deniedCount;
                    changeState(State::DENIED);
                }
                resultEvent();
            }
            break;
        case State::APPROVED: case State::DENIED:
            if(elapsed>=RESULT_DURATION) changeState(State::WAIT_CLEAR);
            break;
        case State::WAIT_CLEAR:
            if(!getSensors().present) changeState(State::IDLE);
            break;
        case State::EMERGENCY_STOP: break;
    }
}
static bool configurable() { return state==State::IDLE || state==State::WAIT_CLEAR; }
static uint8_t progress() {
    if(state==State::APPROVED || state==State::DENIED) return 100;
    if(state!=State::SCANNING) return 0;
    unsigned long elapsed=millis()-stateStarted;
    return elapsed>=SCAN_DURATION ? 100 : uint8_t(elapsed*100/SCAN_DURATION);
}
static void sendStatus(uint8_t cmd) {
    const auto& s=getSensors();
    uint8_t d[23];
    d[0]=uint8_t(state);
    d[1]=(s.present?1:0) | (dhtValid()?2:0) | (externalArmed()?4:0) |
         (ENABLE_EXTERNAL_ACTUATORS?8:0) | (digitalRead(PIN_SW)==LOW?16:0) |
         (manualMode?32:0) | (pcSpeed?64:0);
    Proto::put16(d+2,uint16_t(s.pot)); Proto::put16(d+4,uint16_t(s.light));
    int16_t t=dhtValid()?int16_t(roundf(s.temperature*10)) : INT16_MIN;
    uint16_t h=dhtValid()?uint16_t(roundf(s.humidity*10)) : UINT16_MAX;
    int16_t dist=s.distance<0 ? -1 : int16_t(roundf(s.distance*10));
    Proto::put16(d+6,uint16_t(t)); Proto::put16(d+8,h);
    Proto::put16(d+10,uint16_t(dist)); Proto::put16(d+12,uint16_t(lightMin));
    Proto::put16(d+14,uint16_t(int16_t(s.light-opticalBaseline)));
    Proto::put16(d+16,approvedCount); Proto::put16(d+18,deniedCount);
    d[20]=requestedPwm(); d[21]=uint8_t(reason); d[22]=progress();
    Proto::send(cmd,d,sizeof(d));
}
static void sendConfig() {
    uint8_t d[15];
    Proto::put16(d,uint16_t(tempMin)); Proto::put16(d+2,uint16_t(tempMax));
    Proto::put16(d+4,humMin); Proto::put16(d+6,humMax);
    Proto::put16(d+8,uint16_t(lightMin)); Proto::put16(d+10,uint16_t(opticalMin));
    d[12]=manualMode; d[13]=pcSpeed; d[14]=pcPwm;
    Proto::send(Proto::CONFIG,d,sizeof(d));
}
static bool setThreshold(uint8_t id, int16_t v) {
    switch(id) {
        case 0: if(v < -400 || v>tempMax) return false; tempMin=v; break;
        case 1: if(v > 800 || v<tempMin) return false; tempMax=v; break;
        case 2: if(v < 0 || v>int16_t(humMax)) return false; humMin=v; break;
        case 3: if(v > 1000 || v<int16_t(humMin)) return false; humMax=v; break;
        case 4: if(v < 0 || v>1023) return false; lightMin=v; break;
        case 5: if(v < 1 || v>1023) return false; opticalMin=v; break;
        default: return false;
    }
    return true;
}
static void onCommand(uint8_t cmd,const uint8_t* d,uint8_t len) {
    using namespace Proto;
    uint8_t expected=0;
    switch(cmd) {
        case PING: case GET_STATUS: case GET_CONFIG: case START_SCAN:
        case EMERGENCY_STOP: case RESET: case ARM: case DISARM: case CALIBRATE_LIGHT: break;
        case SET_MODE: case SET_MOTOR_SPEED: case SET_SPEED_SRC: expected=1; break;
        case SET_THRESHOLD: expected=3; break;
        default: nack(cmd,BAD_CMD); return;
    }
    if(len!=expected) { nack(cmd,BAD_LEN); return; }
    switch(cmd) {
        case PING: ack(cmd); break;
        case GET_STATUS: sendStatus(STATUS); break;
        case GET_CONFIG: sendConfig(); break;
        case START_SCAN:
            if(state!=State::IDLE || stopRequested || digitalRead(PIN_SW)==LOW) { nack(cmd,INVALID_STATE); break; }
            if(!getSensors().present || getSensors().distance<2 || getSensors().distance>=CLEAR_DISTANCE) { nack(cmd,NO_TARGET); break; }
            if(!getSensors().dhtReady) { nack(cmd,SENSOR_NOT_READY); break; }
            reason=NONE; ack(cmd); changeState(State::SCANNING); break;
        case EMERGENCY_STOP:
            // Stop the outputs before emitting any reply.
            stopRequested=true; stopSystem(); ack(cmd); break;
        case RESET: {
            noInterrupts();
            bool released=digitalRead(PIN_SW)==HIGH;
            if(released) stopRequested=false;
            interrupts();
            if(!released) { nack(cmd,SWITCH_PRESSED); break; }
            reason=NONE; ack(cmd); changeState(State::WAIT_CLEAR); break;
        }
        case SET_MODE:
            if(d[0]>1) { nack(cmd,BAD_VALUE); break; }
            if(!configurable()) { nack(cmd,INVALID_STATE); break; }
            manualMode=d[0]; ack(cmd); break;
        case ARM:
            if(!ENABLE_EXTERNAL_ACTUATORS) { nack(cmd,EXTERNAL_DISABLED); break; }
            if(state!=State::IDLE || getSensors().present || stopRequested || digitalRead(PIN_SW)==LOW) { nack(cmd,INVALID_STATE); break; }
            if(!armActuators()) { nack(cmd,EXTERNAL_DISABLED); break; }
            setActuatorState(state); ack(cmd); break;
        case DISARM:
            if(externalArmed()) { stopRequested=true; stopSystem(); disarmActuators(); }
            ack(cmd); break;
        case SET_THRESHOLD:
            if(!configurable()) { nack(cmd,INVALID_STATE); break; }
            if(!setThreshold(d[0],int16_t(get16(d+1)))) { nack(cmd,BAD_VALUE); break; }
            ack(cmd); break;
        case SET_MOTOR_SPEED: pcPwm=d[0]; ack(cmd); break;
        case SET_SPEED_SRC:
            if(d[0]>1) { nack(cmd,BAD_VALUE); break; }
            pcSpeed=d[0]; ack(cmd); break;
        case CALIBRATE_LIGHT:
            if(!configurable() || externalArmed()) { nack(cmd,INVALID_STATE); break; }
            if(getSensors().light<50) { nack(cmd,TOO_DARK); break; }
            lightMin=getSensors().light*7L/10; ack(cmd); break;
    }
}
void setup() {
    Serial.begin(BAUD_RATE);
    initActuators();
    pinMode(PIN_SW,INPUT_PULLUP);
    pinMode(LED_GREEN,OUTPUT); pinMode(LED_YELLOW,OUTPUT); pinMode(LED_RED,OUTPUT);
    pinMode(PIN_BUZZER,OUTPUT); setLED(false,false,false); digitalWrite(PIN_BUZZER,LOW);
    initSensors();
    attachInterrupt(digitalPinToInterrupt(PIN_SW),onEmergencyStop,FALLING);
    changeState(State::IDLE); checkEmergencyStop();
}
void loop() {
    checkEmergencyStop();
    Proto::poll(onCommand);
    checkEmergencyStop();
    updateSensors();
    checkEmergencyStop();
    updateFSM();
    updateEmergencyAlarm();
    checkEmergencyStop();
    updateActuators(state,millis()-stateStarted,actuatorPot());
    unsigned long now=millis();
    if(now-lastStatus>=STATUS_INTERVAL && Serial.availableForWrite()>=28) {
        lastStatus=now; sendStatus(Proto::SENSOR_DATA);
    }
}
