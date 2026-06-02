#include <OneWire.h>
#include <DallasTemperature.h>
#define ONE_WIRE_BUS 4
OneWire oneWire(ONE_WIRE_BUS);
DallasTemperature sensors(&oneWire);

int pulsePin = A0;
int threshold = 540;
bool beatDetected = false;
unsigned long lastBeatTime = 0;

void setup() {
  Serial.begin(9600);
  sensors.begin();
  delay(1000);

  // STEP 1: Temperature readings
  Serial.println("Taking temperature readings...");
  float tempSum = 0;
  for(int i = 0; i < 10; i++) {
    sensors.requestTemperatures();
    delay(1000);
    float t = sensors.getTempCByIndex(0);
    tempSum += t;
    Serial.print("Temp reading ");
    Serial.print(i + 1);
    Serial.print(": ");
    Serial.println(t);
  }
  float avgTemp = tempSum / 10;
  Serial.print("Average Temp: ");
  Serial.println(avgTemp);

  // STEP 2: BPM readings with 3 minute timeout
  Serial.println("Now place finger on pulse sensor...");
  delay(3000);

  int bpmReadings[10];
  int count = 0;
  beatDetected = false;
  lastBeatTime = 0;

  unsigned long startTime = millis();
  unsigned long timeoutMs = 180000; // 3 minutes

  while(count < 10 && (millis() - startTime) < timeoutMs) {
    int signal = analogRead(pulsePin);
    unsigned long now = millis();

    if(signal > threshold && !beatDetected) {
      beatDetected = true;
      unsigned long interval = now - lastBeatTime;
      lastBeatTime = now;

      if(interval > 400 && interval < 1500 && lastBeatTime != 0) {
        int bpm = 60000 / interval;
        bpmReadings[count] = bpm;
        count++;
        Serial.print("BPM reading ");
        Serial.print(count);
        Serial.print(": ");
        Serial.println(bpm);
      }
    }

    if(signal < threshold - 5) beatDetected = false;
    delay(10);
  }

  // STEP 3: Average whatever was collected
  int avgBpm = 0;
  if(count == 0) {
    Serial.println("No BPM readings collected. Sending 0.");
    avgBpm = 0;
  } else {
    int bpmSum = 0;
    for(int i = 0; i < count; i++) bpmSum += bpmReadings[i];
    avgBpm = bpmSum / count;
    if(count < 10) {
      Serial.print("Timeout reached. Only ");
      Serial.print(count);
      Serial.println(" readings collected.");
    }
  }

  Serial.print("Average BPM: ");
  Serial.println(avgBpm);

  // STEP 4: Send to Python
  Serial.print("RESULT|");
  Serial.print(avgBpm);
  Serial.print("|");
  Serial.println(avgTemp);
}

void loop() {
  
}