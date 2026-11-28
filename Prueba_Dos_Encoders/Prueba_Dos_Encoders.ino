#include <Arduino.h>
#include <Wire.h>

// Solo lectura. No genera pulsos STEP, no usa WiFi ni guarda calibracion.
// Eje 1: SDA 21, SCL 22. Eje 2: SDA 13, SCL 14 (correccion fisica).
// Ambos: VCC 3.3 V, GND comun, DIR a GND; OUT y PGO libres.
constexpr uint8_t AS5600_ADDR = 0x36;
constexpr uint32_t PERIODO_MS = 500;
uint32_t ultimaLectura = 0;

bool leerEncoder(TwoWire &bus, uint8_t &estado, uint16_t &raw) {
  bus.beginTransmission(AS5600_ADDR);
  bus.write(0x0B); // STATUS seguido por RAW ANGLE alto y bajo.
  if (bus.endTransmission(false) != 0) return false;
  if (bus.requestFrom(AS5600_ADDR, uint8_t(3)) != 3) return false;
  estado = bus.read();
  const uint8_t alto = bus.read();
  const uint8_t bajo = bus.read();
  raw = (uint16_t(alto & 0x0F) << 8) | bajo;
  return true;
}

void mostrarEncoder(TwoWire &bus, unsigned numero, unsigned sda, unsigned scl) {
  uint8_t estado;
  uint16_t raw;
  Serial.printf("Encoder %u (SDA %u / SCL %u): ", numero, sda, scl);
  if (!leerEncoder(bus, estado, raw)) {
    Serial.println("ERROR I2C. Revisar cables y alimentacion 3.3 V.");
    return;
  }
  const bool detectado = (estado & 0x20) != 0;
  const bool debil = (estado & 0x10) != 0;
  const bool fuerte = (estado & 0x08) != 0;
  if (!detectado || debil || fuerte) {
    Serial.printf("IMAN NO VALIDO: detectado=%d debil=%d fuerte=%d.\n",
                  detectado, debil, fuerte);
    return;
  }
  Serial.printf("RAW=%u | angulo=%.2f grados | iman OK\n", raw, raw * 360.0 / 4096.0);
}

void mostrarAmbos() {
  mostrarEncoder(Wire1, 1, 21, 22);
  mostrarEncoder(Wire, 2, 13, 14);
  Serial.println();
}

void setup() {
  // Mantener las salidas de los actuadores en LOW, sin generar pulsos.
  const uint8_t salidas[] = {25, 26, 32, 33, 27};
  for (uint8_t pin : salidas) {
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
  }
  Serial.begin(115200);
  Wire.begin(13, 14, 100000);
  Wire1.begin(21, 22, 100000);
  Wire.setTimeOut(20);
  Wire1.setTimeOut(20);
  Serial.println("\nPRUEBA DOS ENCODERS - SOLO LECTURA - 115200 baudios");
  Serial.println("Lectura automatica cada 500 ms. Envia e para leer ambos.");
  Serial.println("Mantener fuente de 12 V apagada. Alimentacion por USB y sensores a 3.3 V.");
  mostrarAmbos();
  ultimaLectura = millis();
}

void loop() {
  bool solicitada = false;
  while (Serial.available()) {
    const char c = Serial.read();
    if (c == 'e' || c == 'E') solicitada = true;
  }
  if (solicitada || uint32_t(millis() - ultimaLectura) >= PERIODO_MS) {
    mostrarAmbos();
    ultimaLectura = millis();
  }
}
