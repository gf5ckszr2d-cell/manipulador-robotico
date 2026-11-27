#include <Arduino.h>
#include <WiFi.h>
#include <Wire.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <freertos/queue.h>
#include <math.h>

struct Eje { int step; int dir; int signoEncoder; };
constexpr Eje EJES[] = {{0, 1, 1}, {4, 5, 1}};
constexpr int BOMBA = 6;
constexpr int PULSOS = 17;
constexpr int PASOS_POR_VUELTA = 200;
constexpr float REDUCCION[] = {1.0f, 1.0f}; // Motor : articulación; verificar físicamente.
constexpr float TOLERANCIA = 1.2f;
constexpr uint8_t CANAL_WIFI = 6;
constexpr uint32_t TIEMPO_BOMBA_MS = 500; // Ensayo breve, pendiente de calibrar.
constexpr uint32_t VIGENCIA_ARMADO_MS = 15000;
constexpr char PEDIDO[] = "SCARA:VASO:1";
QueueHandle_t solicitudes;
bool armada = false;
bool bombeando = false;
uint32_t armadoDesde;
uint32_t bombeoDesde;
float poseLlenado[2];

void recibir(const esp_now_recv_info_t *, const uint8_t *datos, int n) {
  if (n == sizeof(PEDIDO) - 1 && memcmp(datos, PEDIDO, n) == 0) {
    const uint32_t recibido = millis();
    xQueueOverwrite(solicitudes, &recibido);
  }
}

#if USAR_ENCODERS
bool leerAngulo(int eje, float &angulo) {
  Wire.beginTransmission(0x70);
  Wire.write(1 << eje);
  if (Wire.endTransmission() != 0) return false;
  Wire.beginTransmission(0x36);
  Wire.write(0x0B); // STATUS y RAW ANGLE, tres bytes consecutivos.
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(0x36, 3) != 3) return false;
  const int estado = Wire.read();
  const int alto = Wire.read();
  const int bajo = Wire.read();
  if ((estado & 0x38) != 0x20) return false; // Imán presente, sin alarma de campo.
  angulo = EJES[eje].signoEncoder * (((alto & 0x0F) << 8) | bajo) * (360.0f / 4096);
  return true;
}
#endif

void pulso(const Eje &eje, bool positivo, unsigned intervalo) {
  digitalWrite(eje.dir, positivo ? HIGH : LOW);
  delayMicroseconds(20);
  digitalWrite(eje.step, HIGH);
  delayMicroseconds(5);
  digitalWrite(eje.step, LOW);
  delay(intervalo);
}

bool mover(int idx, bool positivo) {
  const Eje &eje = EJES[idx];
#if USAR_ENCODERS
  float inicio;
  if (!leerAngulo(idx, inicio)) return false;
  const float gradosPorPulso = 360.0f / (PASOS_POR_VUELTA * REDUCCION[idx]);
  const float objetivo = inicio + (positivo ? 1 : -1) * PULSOS * gradosPorPulso;
  for (int i = 0; i <= PULSOS + 4; ++i) {
    float actual;
    if (!leerAngulo(idx, actual)) return false;
    const float avance = remainderf(actual - inicio, 360.0f);
    const float error = remainderf(objetivo - actual, 360.0f);
    if (fabsf(error) <= TOLERANCIA) return true;
    if ((positivo ? avance : -avance) < -TOLERANCIA || i == PULSOS + 4) return false;
    const float velocidad = constrain(8.0f * fabsf(error), 25.0f, 100.0f);
    pulso(eje, error > 0, max(1000u / (25u + 10u * i), (unsigned)(1000.0f / velocidad)));
  }
  return false;
#else
  for (int i = 0; i < PULSOS; ++i) {
    const int borde = min(i, PULSOS - 1 - i);
    pulso(eje, positivo, 20 - 2 * min(borde, 5));
  }
  return true;
#endif
}

bool poseValida(bool guardar) {
#if USAR_ENCODERS
  for (int i = 0; i < 2; ++i) {
    float actual;
    if (!leerAngulo(i, actual)) return false;
    if (guardar) poseLlenado[i] = actual;
    else if (fabsf(remainderf(actual - poseLlenado[i], 360.0f)) > TOLERANCIA) return false;
  }
#endif
  return true;
}

void apagarBomba() {
  digitalWrite(BOMBA, LOW);
  bombeando = false;
}

void setup() {
  pinMode(BOMBA, OUTPUT);
  apagarBomba();
  for (const Eje &eje : EJES) {
    pinMode(eje.step, OUTPUT);
    digitalWrite(eje.step, LOW);
    pinMode(eje.dir, OUTPUT);
  }
  Serial.begin(115200);
#if USAR_ENCODERS
  Wire.begin(3, 7, 100000);
  Wire.setTimeOut(10);
#endif
  solicitudes = xQueueCreate(1, sizeof(uint32_t));
  WiFi.mode(WIFI_STA);
  if (solicitudes && esp_wifi_set_channel(CANAL_WIFI, WIFI_SECOND_CHAN_NONE) == ESP_OK &&
      esp_now_init() == ESP_OK && esp_now_register_recv_cb(recibir) == ESP_OK) {
    Serial.print("MAC Wi-Fi C3: ");
    Serial.println(WiFi.macAddress());
  } else {
    Serial.println("ESP-NOW no iniciado. Control manual disponible.");
  }
  Serial.println("D/I: motor 1; R/L: motor 2; A: armar; B: prueba local; P: parar.");
}

void loop() {
  if (bombeando && millis() - bombeoDesde >= TIEMPO_BOMBA_MS) apagarBomba();
  if (armada && millis() - armadoDesde >= VIGENCIA_ARMADO_MS) armada = false;
  if (Serial.available()) {
    const int orden = toupper(Serial.read());
    if (orden == 'P') {
      armada = false;
      apagarBomba();
    } else if (orden == 'A' && !bombeando) {
      armada = poseValida(true);
      if (solicitudes) xQueueReset(solicitudes);
      armadoDesde = millis();
      Serial.println(armada ? "Armada para un llenado (15 s)." : "Encoders no disponibles.");
    } else if (!bombeando && (orden == 'D' || orden == 'I' || orden == 'R' || orden == 'L')) {
      armada = false;
      const int eje = orden == 'D' || orden == 'I' ? 0 : 1;
      Serial.println(mover(eje, orden == 'D' || orden == 'R') ?
                     "Movimiento terminado." : "Error de seguimiento o de encoder.");
    } else if (orden == 'B' && armada && solicitudes) {
      const uint32_t ahora = millis();
      xQueueOverwrite(solicitudes, &ahora);
    }
  }
  uint32_t recibido;
  if (solicitudes && xQueueReceive(solicitudes, &recibido, 0) == pdTRUE && armada &&
      millis() - recibido < VIGENCIA_ARMADO_MS) {
    armada = false;
    if (poseValida(false)) {
      bombeoDesde = millis();
      bombeando = true;
      digitalWrite(BOMBA, HIGH);
      Serial.println("Pulso de bomba iniciado.");
    } else {
      Serial.println("Llenado cancelado: revisar posicion o encoders.");
    }
  }
  delay(1);
}
