// Smart Soil & Water Analyzer - ESP32 (Arduino IDE)
// Le sol est simulé :
//   - encodeur KY-040 : pH du sol de 4,0 à 9,5 (CLK = GPIO 18, DT = GPIO 19)
//   - potentiomètre   : EC du sol de 0 à 15 dS/m (sortie centrale sur GPIO 32)
// Envoi toutes les 10 secondes vers le Raspberry Pi.
// Bibliothèque : ArduinoJson (version 7) à installer dans le gestionnaire de bibliothèques.

#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>

// ---- Wi-Fi et Raspberry Pi ----
const char* WIFI_SSID = "MAHDI8220";
const char* WIFI_PASS = "votre_mot_de_passe";
const char* URL_SOL = "http://192.168.137.135:8001/api/measurements/soil";

// ---- Broches ----
const int PIN_CLK = 18;   // encodeur
const int PIN_DT  = 19;   // encodeur
const int PIN_POT = 32;   // potentiomètre (ADC1 : fonctionne avec le Wi-Fi)

// ---- Plages ----
const int PH_MIN = 40;    // 40 = pH 4,0
const int PH_MAX = 95;    // 95 = pH 9,5
const float EC_MAX = 15.0;  // dS/m à pleine course du potentiomètre

volatile int compteurPh = 70;   // 70 = pH 7,0 au démarrage

unsigned long dernierCoup = 0;

// Interruption sur CLK : sens de rotation lu sur DT
void IRAM_ATTR tourner() {
  unsigned long maintenant = millis();
  if (maintenant - dernierCoup < 3) return;   // anti-rebond
  dernierCoup = maintenant;

  if (digitalRead(PIN_DT) == HIGH) compteurPh++;
  else compteurPh--;

  if (compteurPh < PH_MIN) compteurPh = PH_MIN;
  if (compteurPh > PH_MAX) compteurPh = PH_MAX;
}

// Moyenne de 32 lectures du potentiomètre
int lireBrutEc() {
  long somme = 0;
  for (int i = 0; i < 32; i++) {
    somme += analogRead(PIN_POT);
    delayMicroseconds(200);
  }
  return somme / 32;
}

void connecterWifi() {
  Serial.print("Connexion au Wi-Fi ");
  Serial.println(WIFI_SSID);
  WiFi.disconnect(true);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  int essais = 0;
  while (WiFi.status() != WL_CONNECTED && essais < 40) {
    delay(500);
    Serial.print(".");
    essais++;
  }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("Connecté, IP : ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("Echec de la connexion, nouvel essai au prochain cycle");
  }
}

void envoyerSol(int brutPh, float ph, int brutEc, float ec) {
  HTTPClient http;
  http.begin(URL_SOL);
  http.addHeader("Content-Type", "application/json");

  JsonDocument doc;
  doc["device_id"] = "esp32-sol-01";
  doc["soil_ph_raw"] = brutPh;
  doc["soil_ph"] = ph;
  doc["ec_raw"] = brutEc;
  doc["soil_ec_ds_m"] = ec;

  String corps;
  serializeJson(doc, corps);
  int code = http.POST(corps);

  Serial.print("pH ");
  Serial.print(ph, 1);
  Serial.print(" | EC sol ");
  Serial.print(ec, 1);
  Serial.print(" dS/m | reponse du serveur ");
  Serial.println(code);
  http.end();
}

void setup() {
  Serial.begin(115200);
  delay(500);

  pinMode(PIN_CLK, INPUT_PULLUP);
  pinMode(PIN_DT, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_CLK), tourner, FALLING);

  analogReadResolution(12);   // 0 à 4095
  connecterWifi();
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) connecterWifi();

  int brutPh = compteurPh;
  float ph = compteurPh / 10.0;

  int brutEc = lireBrutEc();
  float ec = brutEc * EC_MAX / 4095.0;

  if (WiFi.status() == WL_CONNECTED) {
    envoyerSol(brutPh, ph, brutEc, ec);
  }
  delay(10000);
}
