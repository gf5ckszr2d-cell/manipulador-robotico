#include <Arduino.h>
#include <Wire.h>

// ESP32 WROOM + A4988 + AS5600. Monitor serie: 115200 baudios.
constexpr uint8_t STEP_PIN = 25, DIR_PIN = 26;
constexpr uint8_t SDA_PIN = 13, SCL_PIN = 14, AS5600 = 0x36;
constexpr uint16_t PASOS_POR_ORDEN = 20;
constexpr uint32_t INTERVALO_US = 10000; // 100 pasos/s; sin microstepping.
constexpr bool DERECHA_HIGH = true; // Cambiar si los sentidos quedan invertidos.
uint16_t pendientes = 0;
uint32_t ultimoPaso = 0, ultimaLectura = 0;
bool ceroValido = false;
uint16_t cero = 0;

bool leerRegistros(uint8_t reg, uint8_t *datos, uint8_t cantidad) {
  Wire.beginTransmission(AS5600);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(AS5600, cantidad) != cantidad) return false;
  for (uint8_t i = 0; i < cantidad; ++i) datos[i] = Wire.read();
  return true;
}

bool mostrarEncoder(bool fijarCero = false) {
  uint8_t datos[3]; // STATUS, RAW ANGLE alto, RAW ANGLE bajo.
  if (!leerRegistros(0x0B, datos, 3)) {
    Serial.println("ERROR I2C: revisar AS5600, 3.3V, GND, SDA13 y SCL14.");
    ceroValido = false;
    return false;
  }
  bool detectado = datos[0] & 0x20;
  bool debil = datos[0] & 0x10;
  bool fuerte = datos[0] & 0x08;
  if (!detectado || debil || fuerte) {
    Serial.printf("IMAN: detectado=%d debil=%d fuerte=%d. Revisar posicion/distancia.\n",
                  detectado, debil, fuerte);
    ceroValido = false;
    return false;
  }
  uint16_t raw = ((datos[1] & 0x0F) << 8) | datos[2];
  if (fijarCero || !ceroValido) { cero = raw; ceroValido = true; }
  int delta = int(raw) - int(cero);
  if (delta > 2047) delta -= 4096;
  if (delta < -2048) delta += 4096;
  Serial.printf("RAW=%u | absoluto=%.2f grados | relativo=%.2f grados | iman OK\n",
                raw, raw * 360.0 / 4096.0, delta * 360.0 / 4096.0);
  return true;
}

void ayuda() {
  Serial.println("\ni = izquierda 20 pasos | d = derecha 20 pasos");
  Serial.println("s = parar | e = leer encoder | z = cero relativo | h = ayuda");
  Serial.println("Relativo: -180 a +180 grados, NO cuenta vueltas. No hay control de posicion.");
  Serial.println("ENABLE a GND: el motor queda energizado incluso al parar.");
}

void setup() {
  pinMode(STEP_PIN, OUTPUT);
  digitalWrite(STEP_PIN, LOW);
  pinMode(DIR_PIN, OUTPUT);
  digitalWrite(DIR_PIN, LOW);
  Serial.begin(115200);
  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(100000);
  Wire.setTimeOut(10);
  ayuda();
  mostrarEncoder();
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
    if (c == 's') { pendientes = 0; Serial.println("Parado."); }
    else if (c == 'i' || c == 'd') {
      if (pendientes) { Serial.println("Movimiento activo: espera o pulsa s."); continue; }
      if (!mostrarEncoder()) { Serial.println("Movimiento bloqueado: revisar encoder."); continue; }
      digitalWrite(DIR_PIN, (c == 'd') == DERECHA_HIGH ? HIGH : LOW);
      ultimoPaso = micros(); // Tiempo de establecimiento de DIR antes de STEP.
      pendientes = PASOS_POR_ORDEN;
      Serial.println(c == 'd' ? "Derecha: 20 pasos." : "Izquierda: 20 pasos.");
    }
    else if (c == 'e' || c == 'z') {
      if (pendientes) Serial.println("Espera a terminar o pulsa s antes de leer/poner cero.");
      else mostrarEncoder(c == 'z');
    }
    else if (c == 'h') ayuda();
  }
  if (pendientes && uint32_t(micros() - ultimoPaso) >= INTERVALO_US) {
    ultimoPaso = micros();
    digitalWrite(STEP_PIN, HIGH);
    delayMicroseconds(5);
    digitalWrite(STEP_PIN, LOW);
    if (--pendientes == 0) {
      Serial.println("Movimiento terminado.");
      mostrarEncoder();
      ultimaLectura = millis();
    }
  }
  if (!pendientes && uint32_t(millis() - ultimaLectura) >= 500) {
    ultimaLectura = millis();
    mostrarEncoder();
  }
}
