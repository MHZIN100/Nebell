/*
  esp_sensores — DevKit ESP32 (SEM tela) como placa de sensores da NEBELL.

  Lê temperatura/umidade (DHT22), luz (LDR) e presença (PIR) e manda para
  o PC, por WebSocket, UMA linha JSON por envio no formato que a autonomia
  da NEBELL entende:

      {"tipo":"quarto","temp":27.4,"umid":58,"luz":120,"presenca":1}

  A NEBELL (nebell_esp.py + nebell_autonomia.py) recebe isso e decide:
  passou do limite de temperatura -> liga o ar; presença -> acende a luz.
  Esta placa NÃO aciona nada; ela só informa. Quem decide é o PC.

  ------------------------------------------------------------------
  BIBLIOTECAS (Gerenciador de Bibliotecas do Arduino):
    - "WebSockets" de Markus Sattler (Links2004)
    - "ArduinoJson" de Benoit Blanchon
    - "DHT sensor library" de Adafruit (+ "Adafruit Unified Sensor")
  PLACA: ESP32 Dev Module.
  ------------------------------------------------------------------
  PREENCHA ABAIXO (NÃO comite suas senhas — o repositório é público):
*/

#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>
#include <DHT.h>

// ---------------- SEUS DADOS ----------------
const char* WIFI_NOME  = "SEU_WIFI_2.4GHz";   // o hotspot (2,4 GHz) onde o PC também está
const char* WIFI_SENHA = "SUA_SENHA";
IPAddress   PC_IP(192, 168, 0, 100);          // IP do PC nesse wifi (ipconfig; não é o .1 do roteador)
const uint16_t PC_PORTA = 8765;               // a mesma do nebell_config.json

// ---------------- PINOS ----------------
#define DHT_PIN   26        // DHT22 (AM2302) no D26
#define DHT_TIPO  DHT22
#define LDR_PIN   34        // LDR no IO34 (entrada analógica, só leitura)
#define PIR_PIN   27        // sensor de presença (HC-SR501); -1 se não tiver

const unsigned long INTERVALO_MS = 5000;   // de quanto em quanto manda as leituras

// ---------------- estado ----------------
DHT dht(DHT_PIN, DHT_TIPO);
WebSocketsClient ws;
bool conectado = false;
bool presenca = false;
unsigned long ultimoEnvio = 0;

void enviarLeituras() {
  if (!conectado) return;

  float temp = dht.readTemperature();   // °C
  float umid = dht.readHumidity();      // %
  int   luz  = analogRead(LDR_PIN);     // 0..4095 (quanto maior, mais claro — depende da ligação)

  StaticJsonDocument<160> doc;
  doc["tipo"] = "quarto";
  if (!isnan(temp)) doc["temp"] = temp;   // só manda o que leu de verdade
  if (!isnan(umid)) doc["umid"] = umid;
  doc["luz"] = luz;
  if (PIR_PIN >= 0) doc["presenca"] = presenca ? 1 : 0;

  char buf[160];
  size_t n = serializeJson(doc, buf);
  ws.sendTXT(buf, n);
  Serial.print("-> "); Serial.println(buf);
}

void aoEventoWs(WStype_t tipo, uint8_t* payload, size_t tam) {
  switch (tipo) {
    case WStype_CONNECTED:
      conectado = true;
      Serial.println("WebSocket conectado ao PC");
      enviarLeituras();            // manda uma leitura assim que conecta
      break;
    case WStype_DISCONNECTED:
      conectado = false;
      Serial.println("WebSocket caiu; tentando reconectar...");
      break;
    case WStype_TEXT:
      // O PC pode mandar {"estado":...} ou, no futuro, {"acao":...}.
      // Esta placa de sensores não precisa reagir; ignora de boa.
      break;
    default:
      break;
  }
}

void setup() {
  Serial.begin(115200);
  delay(200);

  dht.begin();
  if (PIR_PIN >= 0) pinMode(PIR_PIN, INPUT);
  analogReadResolution(12);       // 0..4095

  Serial.print("Conectando ao wifi");
  WiFi.begin(WIFI_NOME, WIFI_SENHA);
  while (WiFi.status() != WL_CONNECTED) { delay(400); Serial.print("."); }
  Serial.print("\nIP da placa: "); Serial.println(WiFi.localIP());

  ws.begin(PC_IP, PC_PORTA, "/");
  ws.onEvent(aoEventoWs);
  ws.setReconnectInterval(3000);
}

void loop() {
  ws.loop();

  // Presença muda rápido: manda na hora quando o PIR vira, para a luz
  // reagir sem esperar o intervalo.
  if (PIR_PIN >= 0) {
    bool agora = digitalRead(PIR_PIN) == HIGH;
    if (agora != presenca) {
      presenca = agora;
      enviarLeituras();
    }
  }

  if (millis() - ultimoEnvio >= INTERVALO_MS) {
    ultimoEnvio = millis();
    enviarLeituras();
  }
}
