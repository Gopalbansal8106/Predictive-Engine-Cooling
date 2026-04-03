#include <DHT.h>
#include <SPI.h>
#include <max6675.h>

/* ───────── PIN DEFINITIONS ───────── */
#define PUMP_PWM_PIN     9
#define HEATER_PWM_PIN   10
#define FLOW_PIN         2
#define DHT_PIN          4
#define DHT_TYPE         DHT11

#define TC_SCK           13
#define TC_CS            8
#define TC_SO            12

/* ───────── OBJECTS ───────── */
DHT dht(DHT_PIN, DHT_TYPE);
MAX6675 thermocouple(TC_SCK, TC_CS, TC_SO);

/* ───────── FLOW SENSOR ───────── */
volatile unsigned long flowPulses = 0;
volatile unsigned long lastPulseTime = 0;

float flowRate = 0.0;
float filteredFlow = 0.0;

const float PULSES_PER_LITER = 450.0;

/* ───────── CONTROL VARIABLES ───────── */
int pumpPWM   = 128;
int heaterPWM = 0;

/* ───────── TIMING ───────── */
unsigned long lastSampleTime = 0;
const unsigned long SAMPLE_INTERVAL = 4000; // ms (4 seconds)

/* ───────── FLOW ISR (DEBOUNCED) ───────── */
void flowISR() {
  unsigned long now = micros();
  if (now - lastPulseTime > 1000) { // 1 ms debounce
    flowPulses++;
    lastPulseTime = now;
  }
}

/* ───────── SERIAL COMMAND PARSER ───────── */
void readSerialCommand() {
  if (!Serial.available()) return;

  String cmd = Serial.readStringUntil('\n');
  cmd.trim();

  if (cmd.startsWith("PWM_PUMP:")) {
    pumpPWM = constrain(cmd.substring(9).toInt(), 0, 255);
    analogWrite(PUMP_PWM_PIN, pumpPWM);
  }
  else if (cmd.startsWith("PWM_HEATER:")) {
    heaterPWM = constrain(cmd.substring(11).toInt(), 0, 255);
    analogWrite(HEATER_PWM_PIN, heaterPWM);
  }
}

/* ───────── FLOW RATE CALCULATION ───────── */
float computeFlowRate() {
  noInterrupts();
  unsigned long pulses = flowPulses;
  flowPulses = 0;
  interrupts();

  float intervalSeconds = SAMPLE_INTERVAL / 1000.0;

  // Reject impossible pulse bursts (noise)
  if (pulses > 300) {       // ~2× max expected
    return filteredFlow;   // ignore spike
  }

  float flow = (pulses / PULSES_PER_LITER) * (60.0 / intervalSeconds);
  return flow;
}

/* ───────── SETUP ───────── */
void setup() {
  Serial.begin(9600);

  pinMode(PUMP_PWM_PIN, OUTPUT);
  pinMode(HEATER_PWM_PIN, OUTPUT);
  pinMode(FLOW_PIN, INPUT_PULLUP);

  attachInterrupt(digitalPinToInterrupt(FLOW_PIN), flowISR, RISING);

  dht.begin();

  analogWrite(PUMP_PWM_PIN, pumpPWM);
  analogWrite(HEATER_PWM_PIN, heaterPWM);

  delay(500); // MAX6675 startup delay
}

/* ───────── MAIN LOOP ───────── */
void loop() {
  readSerialCommand();

  unsigned long now = millis();
  if (now - lastSampleTime >= SAMPLE_INTERVAL) {
    lastSampleTime = now;

    /* ── Read sensors ── */
    float T_block = thermocouple.readCelsius();
    float T_env   = dht.readTemperature();
    float rawFlow = computeFlowRate();

    /* ── Sensor validation ── */
    if (isnan(T_env))    T_env = 25.0;
    if (T_block < 0 || T_block > 300) return; // discard bad thermocouple read

    /* ── Flow conditioning ── */
    rawFlow = constrain(rawFlow, 0.3, 6.0);     // physical limits
    filteredFlow = 0.3 * rawFlow + 0.7 * filteredFlow;
    flowRate = filteredFlow;

    /* ── SEND CLEAN JSON ── */
    Serial.print("{\"T_block\":");
    Serial.print(T_block, 2);
    Serial.print(",\"T_env\":");
    Serial.print(T_env, 2);
    Serial.print(",\"flow\":");
    Serial.print(flowRate, 2);
    Serial.println("}");
  }
}
