/*
  esp_sensores — DevKit ESP32 (SEM tela): placa de sensores da NEBELL.

  Reconstruído a partir do documento do projeto (fluxo, pinos e JSON), para
  casar com a CYD e com a autonomia da NEBELL. Lê DHT22 (temperatura/
  umidade), LDR (luz) e KY-032 (obstáculo) e manda para o PC por WebSocket,
  UMA linha JSON por envio:

      {"tipo":"quarto","temperatura":23.5,"umidade":66,"luz":0,"ligada":false,"obstaculo":false}

  O PC (nebell_esp.py) REPASSA os "quarto" para a CYD (que mostra na tela) e
  entrega para a autonomia (nebell_autonomia). Esta placa NÃO aciona nada —
  só informa. Quem decide é o PC.

  ------------------------------------------------------------------
  BIBLIOTECAS (Gerenciador de Bibliotecas do Arduino):
    - "WebSockets" de Markus Sattler (Links2004)
    - "ArduinoJson" de Benoit Blanchon (versão 7)
    - "DHT sensor library" de Adafruit (+ "Adafruit Unified Sensor")
  PLACA: ESP32 Dev Module.
  ------------------------------------------------------------------
  PREENCHA SEUS DADOS ABAIXO (não suba suas senhas: o repositório é público).
*/

#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>
#include <DHT.h>

// ---------------- SEUS DADOS ----------------
const char* WIFI_NOME  = "SEU_WIFI_2.4GHz";   // hotspot do celular (2,4 GHz)
const char* WIFI_SENHA = "SUA_SENHA";
IPAddress   PC_IP(192, 168, 0, 100);          // IPv4 do PC no hotspot ("ipconfig", o do Wi-Fi)
const uint16_t PC_PORTA = 8765;               // a mesma do nebell_config.json

// ---------------- PINOS ----------------
#define DHT_PIN   26        // DHT22 (AM2302) no D26
#define DHT_TIPO  DHT22
#define LDR_PIN   34        // LDR no IO34 (entrada analógica)
#define LED_PIN   27        // LED indicador (acende quando a luz está "apagada")
#define KY_OUT    25        // KY-032 OUT: LOW = tem obstáculo
#define KY_EN     32        // KY-032 EN: mantido em HIGH (liga o módulo)

// ---------------- PARÂMETROS ----------------
const int LDR_LIGA = 170;           // histerese da luz: "acende" acima disto
const int LDR_DESLIGA = 150;        //                   "apaga" abaixo disto
const unsigned long MS_LUZ    = 500;    // lê a luz a cada 0,5 s
const unsigned long MS_OBST   = 200;    // lê o obstáculo a cada 0,2 s
const unsigned long MS_DHT    = 2000;   // lê temperatura/umidade a cada 2 s
const unsigned long MS_QUARTO = 5000;   // envia tudo a cada 5 s

// ---------------- ESTADO ----------------
DHT dht(DHT_PIN, DHT_TIPO);
WebSocketsClient ws;
bool conectado = false;
bool luzAcesa  = false;
bool obstaculo = false;
float ultTemp = NAN, ultUmid = NAN;   // último valor BOM do DHT (mantém em falha)
int   ultLdr  = 0;
unsigned long tLuz = 0, tObst = 0, tDht = 0, tQuarto = 0;

void enviarDoc(const JsonDocument& doc) {
  if (!conectado) return;
  char buf[220];
  size_t n = serializeJson(doc, buf);
  ws.sendTXT(buf, n);
  Serial.print("-> "); Serial.println(buf);
}

void enviarQuarto() {
  JsonDocument d;
  d["tipo"] = "quarto";
  if (!isnan(ultTemp)) d["temperatura"] = ultTemp; else d["temperatura"] = nullptr;
  if (!isnan(ultUmid)) d["umidade"]     = ultUmid; else d["umidade"]     = nullptr;
  d["luz"]       = ultLdr;
  d["ligada"]    = luzAcesa;
  d["obstaculo"] = obstaculo;
  enviarDoc(d);
}

void enviarLuz() {
  JsonDocument d;
  d["tipo"]   = "luz";
  d["ligada"] = luzAcesa;
  d["valor"]  = ultLdr;
  enviarDoc(d);
}

void enviarOla() {
  JsonDocument d;
  d["tipo"]  = "ola";
  d["texto"] = "sensores do quarto";
  d["papel"] = "sensores";
  enviarDoc(d);
}

void aoEventoWs(WStype_t tipo, uint8_t* payload, size_t tam) {
  switch (tipo) {
    case WStype_CONNECTED:
      conectado = true;
      Serial.println("WebSocket conectado ao PC");
      enviarOla();
      enviarLuz();
      enviarQuarto();
      break;
    case WStype_DISCONNECTED:
      conectado = false;
      Serial.println("WebSocket caiu; tentando reconectar...");
      break;
    case WStype_TEXT:
      // Hoje a placa de sensores não reage a comandos. Quando o relé
      // entrar, é aqui que ela vai ler {"acao":...} e acionar.
      break;
    default:
      break;
  }
}

void setup() {
  Serial.begin(115200);
  delay(200);

  dht.begin();
  pinMode(LED_PIN, OUTPUT); digitalWrite(LED_PIN, HIGH);   // começa apagado
  pinMode(KY_OUT, INPUT);
  pinMode(KY_EN, OUTPUT);   digitalWrite(KY_EN, HIGH);     // liga o módulo KY-032
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);                          // LDR lido até ~3,3 V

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
  unsigned long ms = millis();

  // LUZ (0,5 s) com histerese. Se mudar, manda luz + quarto na hora e
  // acende/apaga o LED indicador. (Se o LED vier invertido, troque LOW/HIGH.)
  if (ms - tLuz >= MS_LUZ) {
    tLuz = ms;
    ultLdr = analogRead(LDR_PIN);
    bool antes = luzAcesa;
    if (!luzAcesa && ultLdr >= LDR_LIGA)   luzAcesa = true;
    else if (luzAcesa && ultLdr <= LDR_DESLIGA) luzAcesa = false;
    if (luzAcesa != antes) {
      digitalWrite(LED_PIN, luzAcesa ? LOW : HIGH);
      enviarLuz();
      enviarQuarto();
    }
  }

  // OBSTÁCULO (0,2 s): KY-032 OUT em LOW = tem obstáculo.
  if (ms - tObst >= MS_OBST) {
    tObst = ms;
    bool o = (digitalRead(KY_OUT) == LOW);
    if (o != obstaculo) {
      obstaculo = o;
      Serial.print("Obstaculo: "); Serial.println(o ? "SIM" : "NAO");
      enviarQuarto();
    }
  }

  // DHT22 (2 s): guarda só leitura válida (mantém a última boa em falha).
  if (ms - tDht >= MS_DHT) {
    tDht = ms;
    float t = dht.readTemperature();
    float u = dht.readHumidity();
    if (!isnan(t)) ultTemp = t;
    if (!isnan(u)) ultUmid = u;
  }

  // ENVIO PERIÓDICO (5 s): manda o quarto com todos os campos.
  if (ms - tQuarto >= MS_QUARTO) {
    tQuarto = ms;
    enviarQuarto();
  }
}
