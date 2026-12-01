#include <WiFi.h>
#include <WebServer.h>
#include <DHT.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <math.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include "navdhara_secrets.h"

// ==========================================
// NAVDHARA - MULTI SENSOR MONITORING
// ESP32 DEVKIT V1 - OFFLINE WEBPAGE
// ==========================================

// WIFI ACCESS POINT
const char* AP_SSID = NAVDHARA_AP_SSID;
const char* AP_PASSWORD = NAVDHARA_AP_PASSWORD;

// Uplink Wi-Fi (ESP32 keeps its own ANANYA AP active simultaneously)
const char* UPLINK_SSID = NAVDHARA_WIFI_SSID;
const char* UPLINK_PASSWORD = NAVDHARA_WIFI_PASSWORD;
const char* MQTT_HOST = "y7227e8f.ala.asia-southeast1.emqxsl.com";
const uint16_t MQTT_PORT = 8883;
const char* DEVICE_ID = "navdhara_esp32_multisensor";
const char* MQTT_TOPIC = "navdhara/v1/devices/navdhara_esp32_multisensor/telemetry";

WiFiClientSecure mqttTls;
PubSubClient mqttClient(mqttTls);
unsigned long lastWifiAttempt = 0;
unsigned long lastWifiStatusLog = 0;
unsigned long lastMqttAttempt = 0;
unsigned long lastMqttPublish = 0;
const unsigned long MQTT_RETRY_MS = 5000;
const unsigned long MQTT_PUBLISH_MS = 3000;

// SENSOR PINS
#define TURBIDITY_PIN 34
#define TDS_PIN       32
#define DHT_PIN       4
#define MQ135_PIN     35
#define DS18B20_PIN   18

// SENSOR TYPES
#define DHT_TYPE DHT11

DHT dht(DHT_PIN, DHT_TYPE);

OneWire oneWire(DS18B20_PIN);
DallasTemperature ds18b20(&oneWire);

WebServer server(80);

// UPDATE TIMER
unsigned long previousMillis = 0;
const unsigned long interval = 1000;

// SENSOR VALUES
int turbRaw = 0;
int tdsRaw = 0;
int mqRaw = 0;

float turbVoltage = 0;
float tdsVoltage = 0;
float tdsEstimate = 0;
float mqVoltage = 0;

float humidity = NAN;
float dhtTempC = NAN;
float dhtTempF = NAN;
float heatIndexC = NAN;
float heatIndexF = NAN;
float dewPoint = NAN;

float dsTempC = NAN;
float dsTempF = NAN;
float dsTempK = NAN;

bool dsConnected = false;

// Load cell is unavailable: generate an explicitly simulated milk weight.
int simulatedWeightGrams = 10;

// ==========================================
// ANALOG SENSOR READING
// ==========================================

int readAverageADC(int pin) {
  unsigned long total = 0;

  for (int i = 0; i < 20; i++) {
    total += analogRead(pin);
    delay(2);
  }

  return total / 20;
}

float readAverageVoltage(int pin) {
  unsigned long total = 0;

  for (int i = 0; i < 20; i++) {
    total += analogReadMilliVolts(pin);
    delay(2);
  }

  return (total / 20.0) / 1000.0;
}

// ==========================================
// DEW POINT CALCULATION
// Magnus approximation
// ==========================================

float calculateDewPoint(float temp, float rh) {

  if (isnan(temp) || isnan(rh) || rh <= 0 || rh > 100) {
    return NAN;
  }

  float a = 17.27;
  float b = 237.7;

  float alpha = ((a * temp) / (b + temp))
                + log(rh / 100.0);

  return (b * alpha) / (a - alpha);
}

// ==========================================
// READ ALL SENSORS
// ==========================================

void readAllSensors() {

  // SIMULATED WEIGHT: 10g through 30g inclusive (load cell unavailable).
  simulatedWeightGrams = random(10, 31);

  // TURBIDITY
  turbRaw = readAverageADC(TURBIDITY_PIN);
  turbVoltage = readAverageVoltage(TURBIDITY_PIN);

  // TDS
  tdsRaw = readAverageADC(TDS_PIN);
  tdsVoltage = readAverageVoltage(TDS_PIN);

  // Conventional water-based estimate only
  float v = tdsVoltage;

  tdsEstimate =
      (133.42 * v * v * v
      - 255.86 * v * v
      + 857.39 * v) * 0.5;

  if (tdsEstimate < 0) {
    tdsEstimate = 0;
  }

  // MQ135
  mqRaw = readAverageADC(MQ135_PIN);
  mqVoltage = readAverageVoltage(MQ135_PIN);

  // DHT11
  humidity = dht.readHumidity();
  dhtTempC = dht.readTemperature();

  if (!isnan(humidity) && !isnan(dhtTempC)) {

    dhtTempF = (dhtTempC * 9.0 / 5.0) + 32.0;

    heatIndexC = dht.computeHeatIndex(
      dhtTempC, humidity, false
    );

    heatIndexF = dht.computeHeatIndex(
      dhtTempF, humidity, true
    );

    dewPoint = calculateDewPoint(
      dhtTempC, humidity
    );

  } else {

    dhtTempF = NAN;
    heatIndexC = NAN;
    heatIndexF = NAN;
    dewPoint = NAN;
  }

  // DS18B20
  ds18b20.requestTemperatures();

  float temp = ds18b20.getTempCByIndex(0);

  if (temp != DEVICE_DISCONNECTED_C &&
      temp > -55 && temp <= 125) {

    dsConnected = true;

    dsTempC = temp;
    dsTempF = (temp * 9.0 / 5.0) + 32.0;
    dsTempK = temp + 273.15;

  } else {

    dsConnected = false;

    dsTempC = NAN;
    dsTempF = NAN;
    dsTempK = NAN;
  }

  // SERIAL MONITOR
  Serial.println("\n========== NAVDHARA ==========");

  Serial.println("TURBIDITY SENSOR");
  Serial.printf("ADC: %d\n", turbRaw);
  Serial.printf("Voltage: %.3f V\n", turbVoltage);

  Serial.println("\nTDS SENSOR");
  Serial.printf("ADC: %d\n", tdsRaw);
  Serial.printf("Voltage: %.3f V\n", tdsVoltage);
  Serial.printf("Water estimate: %.1f ppm\n", tdsEstimate);

  Serial.println("\nDHT11");
  Serial.printf("Temperature: %.2f C\n", dhtTempC);
  Serial.printf("Humidity: %.2f %%\n", humidity);
  Serial.printf("Heat Index: %.2f C\n", heatIndexC);
  Serial.printf("Dew Point: %.2f C\n", dewPoint);

  Serial.println("\nMQ135");
  Serial.printf("ADC: %d\n", mqRaw);
  Serial.printf("Voltage: %.3f V\n", mqVoltage);

  Serial.println("\nDS18B20");
  Serial.printf("Connected: %s\n", dsConnected ? "YES" : "NO");
  Serial.printf("Temperature: %.2f C\n", dsTempC);
  Serial.printf("Temperature: %.2f F\n", dsTempF);
  Serial.printf("Temperature: %.2f K\n", dsTempK);

  Serial.println("==============================");
}

// ==========================================
// JSON HELPER
// ==========================================

String jsonFloat(float value, int digits = 2) {

  if (isnan(value) || isinf(value)) {
    return "null";
  }

  return String(value, digits);
}

// ==========================================
// SENSOR API
// ==========================================

void handleAPI() {

  String json = "{";
  json += "\"weight_g\":" + String(simulatedWeightGrams) + ",";
  json += "\"weight_source\":\"SIMULATED\",";
  json += "\"turbRaw\":" + String(turbRaw) + ",";
  json += "\"turbVoltage\":" + jsonFloat(turbVoltage) + ",";

  json += "\"tdsRaw\":" + String(tdsRaw) + ",";
  json += "\"tdsVoltage\":" + jsonFloat(tdsVoltage) + ",";
  json += "\"tdsEstimate\":" + jsonFloat(tdsEstimate, 1) + ",";

  json += "\"humidity\":" + jsonFloat(humidity) + ",";
  json += "\"dhtTempC\":" + jsonFloat(dhtTempC) + ",";
  json += "\"dhtTempF\":" + jsonFloat(dhtTempF) + ",";
  json += "\"heatIndexC\":" + jsonFloat(heatIndexC) + ",";
  json += "\"heatIndexF\":" + jsonFloat(heatIndexF) + ",";
  json += "\"dewPoint\":" + jsonFloat(dewPoint) + ",";

  json += "\"mqRaw\":" + String(mqRaw) + ",";
  json += "\"mqVoltage\":" + jsonFloat(mqVoltage) + ",";

  json += "\"dsConnected\":";
  json += dsConnected ? "true," : "false,";

  json += "\"dsTempC\":" + jsonFloat(dsTempC) + ",";
  json += "\"dsTempF\":" + jsonFloat(dsTempF) + ",";
  json += "\"dsTempK\":" + jsonFloat(dsTempK);

  json += "}";

  server.sendHeader("Cache-Control", "no-store");
  server.send(200, "application/json", json);
}

// ==========================================
// WEBPAGE
// ==========================================

const char webpage[] PROGMEM = R"rawliteral(

<!DOCTYPE html>
<html>
<head>

<meta name="viewport" content="width=device-width, initial-scale=1">

<title>NAVDHARA Sensor Monitoring</title>

<style>

* {
  box-sizing: border-box;
}

body {
  margin: 0;
  font-family: Arial, sans-serif;
  background: #f4f8f3;
  color: #26372c;
}

header {
  background: white;
  text-align: center;
  padding: 25px 12px;
  border-bottom: 2px solid #dce9dc;
}

header h1 {
  color: #388452;
  margin: 0;
  font-size: 29px;
}

header p {
  color: #738078;
  margin-bottom: 0;
}

.container {
  max-width: 1100px;
  margin: auto;
  padding: 18px;
}

.topbar {
  background: #e6f3e8;
  padding: 14px;
  border-radius: 12px;
  margin-bottom: 20px;
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}

.online {
  color: #268044;
  font-weight: bold;
}

.section {
  background: white;
  padding: 20px;
  margin-bottom: 20px;
  border-radius: 15px;
  border: 1px solid #e0eae0;
}

.section h2 {
  color: #388452;
  margin-top: 0;
  padding-bottom: 12px;
  border-bottom: 2px solid #edf3ed;
}

.grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
}

.metric {
  background: #f6f9f5;
  border: 1px solid #e7eee5;
  padding: 15px;
  border-radius: 10px;
  min-width: 0;
}

.metric span {
  display: block;
  color: #748078;
  font-size: 13px;
  margin-bottom: 8px;
}

.metric strong {
  font-size: 20px;
  color: #26372c;
  overflow-wrap: anywhere;
}

.unit {
  font-size: 13px;
  color: #78877b;
}

.note {
  color: #78847b;
  font-size: 12px;
  line-height: 1.6;
  margin-top: 14px;
}

footer {
  text-align: center;
  padding: 25px;
  color: #829087;
  font-size: 12px;
}

@media(max-width:600px) {
  .grid {
    grid-template-columns: 1fr;
  }

  header h1 {
    font-size: 24px;
  }

  .section {
    padding: 15px;
  }
}

</style>
</head>

<body>

<header>
  <h1>NAVDHARA</h1>
  <p>Multi-Sensor Live Monitoring System</p>
</header>

<div class="container">

<div class="topbar">
  <strong>System Status</strong>
  <span class="online" id="connection">Connecting...</span>
  <span id="lastUpdate">--</span>
</div>

<!-- WEIGHT -->
<div class="section">
<h2>Milk Weight</h2>
<div class="grid">
<div class="metric">
<span>Current Weight (Simulated)</span>
<strong id="weightGrams">--</strong>
</div>
<div class="metric">
<span>Weight Source</span>
<strong id="weightSource">--</strong>
</div>
</div>
<p class="note">Load cell is currently unavailable. This is a simulated value between 10 g and 30 g, not a physical measurement.</p>
</div>

<!-- TURBIDITY -->

<div class="section">

<h2>Turbidity Sensor</h2>

<div class="grid">

<div class="metric">
<span>Raw ADC Value</span>
<strong id="turbRaw">--</strong>
</div>

<div class="metric">
<span>Output Voltage</span>
<strong id="turbVoltage">--</strong>
</div>

<div class="metric">
<span>ADC Range</span>
<strong>0 - 4095</strong>
</div>

<div class="metric">
<span>Reading Status</span>
<strong id="turbStatus">--</strong>
</div>

</div>

<p class="note">
NTU measurement requires sensor-specific calibration with
reference turbidity standards.
</p>

</div>

<!-- TDS -->

<div class="section">

<h2>TDS Sensor</h2>

<div class="grid">

<div class="metric">
<span>Raw ADC Value</span>
<strong id="tdsRaw">--</strong>
</div>

<div class="metric">
<span>Output Voltage</span>
<strong id="tdsVoltage">--</strong>
</div>

<div class="metric">
<span>Water-Based TDS Estimate</span>
<strong id="tdsEstimate">--</strong>
</div>

<div class="metric">
<span>ADC Range</span>
<strong>0 - 4095</strong>
</div>

</div>

<p class="note">
The displayed ppm estimate uses a conventional water-based
TDS formula. It is not a validated milk TDS measurement.
</p>

</div>

<!-- DHT11 -->

<div class="section">

<h2>DHT11 Readings</h2>

<div class="grid">

<div class="metric">
<span>Temperature Celsius</span>
<strong id="dhtTempC">--</strong>
</div>

<div class="metric">
<span>Temperature Fahrenheit</span>
<strong id="dhtTempF">--</strong>
</div>

<div class="metric">
<span>Relative Humidity</span>
<strong id="humidity">--</strong>
</div>

<div class="metric">
<span>Heat Index Celsius</span>
<strong id="heatIndexC">--</strong>
</div>

<div class="metric">
<span>Heat Index Fahrenheit</span>
<strong id="heatIndexF">--</strong>
</div>

<div class="metric">
<span>Estimated Dew Point</span>
<strong id="dewPoint">--</strong>
</div>

</div>

<p class="note">
Heat index and dew point are calculated estimates based on
temperature and relative humidity. DHT11 accuracy and range
are limited by the sensor.
</p>

</div>

<!-- MQ135 -->

<div class="section">

<h2>MQ135 Readings</h2>

<div class="grid">

<div class="metric">
<span>Raw ADC Value</span>
<strong id="mqRaw">--</strong>
</div>

<div class="metric">
<span>Analog Output Voltage</span>
<strong id="mqVoltage">--</strong>
</div>

<div class="metric">
<span>ADC Range</span>
<strong>0 - 4095</strong>
</div>

<div class="metric">
<span>Signal Status</span>
<strong id="mqStatus">--</strong>
</div>

</div>

<p class="note">
MQ135 analog output is displayed directly. Gas concentration
in ppm requires calibration, gas-specific reference data
and suitable measurement conditions.
</p>

</div>

<!-- DS18B20 -->

<div class="section">

<h2>DS18B20 Readings</h2>

<div class="grid">

<div class="metric">
<span>Temperature Celsius</span>
<strong id="dsTempC">--</strong>
</div>

<div class="metric">
<span>Temperature Fahrenheit</span>
<strong id="dsTempF">--</strong>
</div>

<div class="metric">
<span>Temperature Kelvin</span>
<strong id="dsTempK">--</strong>
</div>

<div class="metric">
<span>Sensor Connection</span>
<strong id="dsStatus">--</strong>
</div>

<div class="metric">
<span>Temperature Range</span>
<strong>-55 to 125 °C</strong>
</div>

<div class="metric">
<span>Resolution</span>
<strong>12-bit</strong>
</div>

</div>

</div>

</div>

<footer>
NAVDHARA | ESP32 OFFLINE SENSOR MONITORING
</footer>

<script>

function show(id, value, unit = "") {

  document.getElementById(id).innerText =
    value === null || value === undefined
    ? "Not Available"
    : value + unit;

}

function number(value, digits = 2) {

  if (value === null || value === undefined ||
      !Number.isFinite(Number(value))) {
    return null;
  }

  return Number(value).toFixed(digits);
}

async function updateDashboard() {

  try {

    const response = await fetch("/api?t=" + Date.now());

    if (!response.ok) {
      throw new Error("Connection error");
    }

    const d = await response.json();

    show("weightGrams", d.weight_g, " g");
    show("weightSource", d.weight_source || "SIMULATED");

    // TURBIDITY

    show("turbRaw", d.turbRaw);
    show("turbVoltage", number(d.turbVoltage), " V");

    show(
      "turbStatus",
      d.turbRaw > 5 && d.turbRaw < 4090
      ? "Reading Available"
      : "Check Sensor"
    );

    // TDS

    show("tdsRaw", d.tdsRaw);
    show("tdsVoltage", number(d.tdsVoltage), " V");
    show("tdsEstimate", number(d.tdsEstimate, 1), " ppm*");

    // DHT11

    show("dhtTempC", number(d.dhtTempC), " °C");
    show("dhtTempF", number(d.dhtTempF), " °F");
    show("humidity", number(d.humidity), " %");
    show("heatIndexC", number(d.heatIndexC), " °C");
    show("heatIndexF", number(d.heatIndexF), " °F");
    show("dewPoint", number(d.dewPoint), " °C");

    // MQ135

    show("mqRaw", d.mqRaw);
    show("mqVoltage", number(d.mqVoltage), " V");

    show(
      "mqStatus",
      d.mqRaw > 5 && d.mqRaw < 4090
      ? "Signal Available"
      : "Check Sensor"
    );

    // DS18B20

    show("dsTempC", number(d.dsTempC), " °C");
    show("dsTempF", number(d.dsTempF), " °F");
    show("dsTempK", number(d.dsTempK), " K");

    show(
      "dsStatus",
      d.dsConnected ? "Connected" : "Disconnected"
    );

    document.getElementById("connection").innerText =
      "CONNECTED";

    document.getElementById("lastUpdate").innerText =
      "Updated: " + new Date().toLocaleTimeString();

  }

  catch(error) {

    document.getElementById("connection").innerText =
      "DISCONNECTED";

  }

}

updateDashboard();

setInterval(updateDashboard, 1000);

</script>

</body>
</html>

)rawliteral";

// ==========================================
// WEBPAGE ROUTE
// ==========================================

void handleRoot() {
  server.send_P(200, "text/html", webpage);
}

// ==========================================
// MQTT UPLINK (non-blocking; local AP/dashboard remains available)
// ==========================================
void maintainCloudConnection() {
  unsigned long now = millis();
  wl_status_t wifiStatus = WiFi.status();
  if (wifiStatus != WL_CONNECTED && now - lastWifiStatusLog >= 10000) {
    lastWifiStatusLog = now;
    Serial.printf("Waiting for WiFi uplink to %s (status=%d)\n", UPLINK_SSID, (int)wifiStatus);
  }
  if (WiFi.status() == WL_CONNECTED && !mqttClient.connected() && now - lastMqttAttempt >= MQTT_RETRY_MS) {
    lastMqttAttempt = now;
    String clientId = String("navdhara-") + DEVICE_ID + "-" + String((uint32_t)ESP.getEfuseMac(), HEX);
    if (mqttClient.connect(clientId.c_str(), NAVDHARA_MQTT_USERNAME, NAVDHARA_MQTT_PASSWORD)) {
      Serial.println("MQTT cloud connected");
    } else {
      Serial.printf("MQTT connect failed, state=%d\n", mqttClient.state());
    }
  }
  if (mqttClient.connected()) mqttClient.loop();
}

void publishSensorTelemetry() {
  if (!mqttClient.connected()) return;
  unsigned long now = millis();
  if (now - lastMqttPublish < MQTT_PUBLISH_MS) return;
  lastMqttPublish = now;
  String json = "{";
  json += "\"device_id\":\"" + String(DEVICE_ID) + "\",";
  json += "\"data_source\":\"LIVE_SENSOR\",";
  json += "\"weight_source\":\"SIMULATED\",";
  json += "\"weight_g\":" + String(simulatedWeightGrams) + ",";
  json += "\"milk_weight_kg\":" + String(simulatedWeightGrams / 1000.0, 3) + ",";
  json += "\"turbRaw\":" + String(turbRaw) + ",";
  json += "\"turbidity_raw_adc\":" + String(turbRaw) + ",";
  json += "\"turbVoltage\":" + jsonFloat(turbVoltage) + ",";
  json += "\"turbidity_voltage_v\":" + jsonFloat(turbVoltage) + ",";
  json += "\"tdsRaw\":" + String(tdsRaw) + ",";
  json += "\"tds_raw_adc\":" + String(tdsRaw) + ",";
  json += "\"tdsVoltage\":" + jsonFloat(tdsVoltage) + ",";
  json += "\"tds_voltage_v\":" + jsonFloat(tdsVoltage) + ",";
  json += "\"tdsEstimate\":" + jsonFloat(tdsEstimate, 1) + ",";
  json += "\"tds_ppm\":" + jsonFloat(tdsEstimate, 1) + ",";
  json += "\"dhtTempC\":" + jsonFloat(dhtTempC) + ",";
  json += "\"temperature_c\":" + jsonFloat(dhtTempC) + ",";
  json += "\"dhtTempF\":" + jsonFloat(dhtTempF) + ",";
  json += "\"humidity\":" + jsonFloat(humidity) + ",";
  json += "\"humidity_percent\":" + jsonFloat(humidity) + ",";
  json += "\"heatIndexC\":" + jsonFloat(heatIndexC) + ",";
  json += "\"heatIndexF\":" + jsonFloat(heatIndexF) + ",";
  json += "\"dewPoint\":" + jsonFloat(dewPoint) + ",";
  json += "\"mqRaw\":" + String(mqRaw) + ",";
  json += "\"mq135_raw_adc\":" + String(mqRaw) + ",";
  json += "\"mqVoltage\":" + jsonFloat(mqVoltage) + ",";
  json += "\"mq135_voltage_v\":" + jsonFloat(mqVoltage) + ",";
  json += "\"dsConnected\":" + String(dsConnected ? "true" : "false") + ",";
  json += "\"ds18b20_connected\":" + String(dsConnected ? "true" : "false") + ",";
  json += "\"dsTempC\":" + jsonFloat(dsTempC) + ",";
  json += "\"ds18b20_temperature_c\":" + jsonFloat(dsTempC) + ",";
  json += "\"dsTempF\":" + jsonFloat(dsTempF) + ",";
  json += "\"dsTempK\":" + jsonFloat(dsTempK);
  json += "}";
  bool ok = mqttClient.publish(MQTT_TOPIC, json.c_str(), false);
  if (ok) Serial.printf("MQTT telemetry published (%u bytes)\n", (unsigned)json.length());
  else Serial.println("MQTT telemetry publish failed");
}

// ==========================================
// SETUP
// ==========================================

void setup() {

  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("================================");
  Serial.println("     NAVDHARA STARTING");
  Serial.println("================================");

  // ADC CONFIGURATION

  analogReadResolution(12);
  randomSeed((uint32_t)analogRead(39) ^ (uint32_t)micros());

  analogSetPinAttenuation(TURBIDITY_PIN, ADC_11db);
  analogSetPinAttenuation(TDS_PIN, ADC_11db);
  analogSetPinAttenuation(MQ135_PIN, ADC_11db);

  pinMode(TURBIDITY_PIN, INPUT);
  pinMode(TDS_PIN, INPUT);
  pinMode(MQ135_PIN, INPUT);

  // START SENSORS

  dht.begin();

  ds18b20.begin();
  ds18b20.setResolution(12);

  // CREATE OFFLINE ACCESS POINT + CONNECT TO CLOUD UPLINK

  WiFi.mode(WIFI_AP_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
  mqttTls.setInsecure(); // TLS encryption enabled; CA validation to be provisioned for production
  mqttClient.setServer(MQTT_HOST, MQTT_PORT);
  mqttClient.setBufferSize(768);

  bool success = WiFi.softAP(
    AP_SSID,
    AP_PASSWORD
  );

  if (success) {

    Serial.println("WIFI NETWORK CREATED!");

    Serial.print("SSID: ");
    Serial.println(AP_SSID);

    Serial.print("PASSWORD: ");
    Serial.println(AP_PASSWORD);

    Serial.print("WEBPAGE IP: ");
    Serial.println(WiFi.softAPIP());

  } else {

    Serial.println("WIFI CREATION FAILED!");

  }

  Serial.printf("Scanning for uplink SSID: %s\n", UPLINK_SSID);
  int foundNetworks = WiFi.scanNetworks();
  bool uplinkVisible = false;
  for (int i = 0; i < foundNetworks; i++) {
    if (WiFi.SSID(i) == UPLINK_SSID) {
      uplinkVisible = true;
      Serial.printf("Uplink SSID found (RSSI=%d dBm)\n", WiFi.RSSI(i));
    }
  }
  WiFi.scanDelete();
  if (!uplinkVisible) {
    Serial.println("Uplink SSID not visible. Enable the 2.4 GHz Nataranet hotspot.");
  }

  WiFi.begin(UPLINK_SSID, UPLINK_PASSWORD);
  lastWifiAttempt = millis();

  // WEB SERVER

  server.on("/", HTTP_GET, handleRoot);
  server.on("/api", HTTP_GET, handleAPI);

  server.begin();

  Serial.println("WEB SERVER STARTED!");

  // FIRST SENSOR READING

  readAllSensors();

  previousMillis = millis();

  Serial.println("NAVDHARA READY!");
  Serial.printf("Cloud uplink target: %s\n", UPLINK_SSID);

}

// ==========================================
// MAIN LOOP
// ==========================================

void loop() {

  server.handleClient();
  maintainCloudConnection();
  publishSensorTelemetry();

  if (millis() - previousMillis >= interval) {

    previousMillis = millis();

    readAllSensors();

  }

}