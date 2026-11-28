#include <Arduino.h>
#include <Wire.h>
#include <math.h>
#include <ctype.h>
#include <string.h>

// Prueba de banco, sin limites angulares. Usa el angulo real al arrancar.
// Sin movimiento automatico. No usa LQR, WiFi, bomba ni memoria persistente.
struct Eje {
  TwoWire *bus;
  uint8_t step, dir;
  float anterior = 0, posicion = 0;
  bool referencia = false, valido = false, invertir = false;
};
Eje ejes[] = {{&Wire1, 25, 26}, {&Wire, 32, 33}};
int activo = -1, sentidoOrden = 1, sentidoMedido = 0;
float inicioPos = 0, ultimoAvance = 0;
uint32_t inicioMs = 0, ultimoPulso = 0, ultimoSensor = 0, ultimaPantalla = 0;
unsigned pulsos = 0, sinAvance = 0;
bool leer(Eje &e, float &angulo);
void mostrar();
void detener(const char *motivo);
void iniciar(int indice, int sentido);
void orden(char *linea);

bool leer(Eje &e, float &angulo) {
  TwoWire &bus = *e.bus;
  bus.beginTransmission(0x36); bus.write(0x0B);
  if (bus.endTransmission(false) != 0 || bus.requestFrom(uint8_t(0x36), uint8_t(3)) != 3) return false;
  const uint8_t estado = bus.read(), alto = bus.read(), bajo = bus.read();
  if ((estado & 0x38) != 0x20) return false;
  angulo = (((alto & 15) << 8) | bajo) * (360.0f / 4096.0f);
  return true;
}

void detener(const char *motivo) {
  activo = -1;
  for (Eje &e : ejes) digitalWrite(e.step, LOW);
  Serial.println(motivo);
}

void mostrar() {
  for (int i = 0; i < 2; ++i) {
    const Eje &e = ejes[i];
    if (!e.valido) Serial.printf("Eje %d: ERROR encoder/I2C/iman.\n", i + 1);
    else if (!e.referencia) Serial.printf("Eje %d: referencia perdida. Colocar seguro y enviar Z%d.\n", i + 1, i + 1);
    else Serial.printf("Eje %d: posicion=%.2f | absoluto=%.2f grados\n", i + 1, e.posicion, e.anterior);
  }
}

void iniciar(int indice, int sentido) {
  if (activo >= 0) { Serial.println("Movimiento activo. Espera o envia PARO."); return; }
  Eje &e = ejes[indice];
  if (!e.valido || !e.referencia) { Serial.println("Movimiento bloqueado: encoder o referencia no validos."); return; }
  activo = indice; sentidoOrden = sentido; sentidoMedido = 0;
  inicioPos = e.posicion; ultimoAvance = 0; pulsos = sinAvance = 0;
  inicioMs = millis(); ultimoPulso = micros();
  digitalWrite(e.dir, ((sentido > 0) != e.invertir) ? HIGH : LOW);
  Serial.printf("Eje %d: recorrido solicitado 10 grados. PARO para detener.\n", indice + 1);
}

void orden(char *linea) {
  for (char *p = linea; *p; ++p) *p = toupper((unsigned char)*p);
  if (!strcmp(linea, "PARO") || !strcmp(linea, "S")) { detener("Parado. Motores pueden seguir energizados."); return; }
  if (!strcmp(linea, "POS") || !strcmp(linea, "E")) { mostrar(); return; }
  if (activo >= 0) { Serial.println("Espera o envia PARO."); return; }
  if (!strcmp(linea, "D")) iniciar(0, 1);
  else if (!strcmp(linea, "I")) iniciar(0, -1);
  else if (!strcmp(linea, "R")) iniciar(1, 1);
  else if (!strcmp(linea, "L")) iniciar(1, -1);
  else if (!strcmp(linea, "INV1") || !strcmp(linea, "INV2")) {
    const int i = linea[3] - '1'; ejes[i].invertir = !ejes[i].invertir;
    Serial.printf("Sentido de teclas invertido para eje %d.\n", i + 1);
  } else if (!strcmp(linea, "Z1") || !strcmp(linea, "Z2")) {
    const int i = linea[1] - '1'; float a;
    if (leer(ejes[i], a)) {
      ejes[i].anterior = a; ejes[i].posicion = a;
      ejes[i].referencia = ejes[i].valido = true;
      Serial.printf("Eje %d: referencia recuperada desde el angulo real, sin movimiento.\n", i + 1);
    } else Serial.println("Encoder no valido.");
  } else Serial.println("D/I eje1 | R/L eje2 | PARO o S | POS o E | INV1/INV2 | Z1/Z2 recuperar lectura real");
}

void setup() {
  digitalWrite(27, LOW); pinMode(27, OUTPUT);
  for (Eje &e : ejes) {
    digitalWrite(e.step, LOW); pinMode(e.step, OUTPUT);
    digitalWrite(e.dir, LOW); pinMode(e.dir, OUTPUT);
  }
  Serial.begin(115200);
  Wire.begin(13, 14, 100000); Wire1.begin(21, 22, 100000);
  Wire.setTimeOut(10); Wire1.setTimeOut(10);
  for (Eje &e : ejes) {
    float a; e.valido = leer(e, a);
    if (e.valido) { e.anterior = a; e.posicion = a; e.referencia = true; }
  }
  Serial.println("\nPRUEBA LIBRE: posicion inicial real; SIN limites angulares; arranque sin movimiento.");
  Serial.println("Eje1 STEP25 DIR26 encoder21/22 | Eje2 STEP32 DIR33 encoder13/14");
  Serial.println("D/I eje1 | R/L eje2 | PARO o S | POS o E | INV1/INV2 | Z1/Z2");
  mostrar(); ultimoSensor = millis();
}

void loop() {
  // Primero atiende PARO. Cada orden se envia con Enter/Nueva linea.
  static char linea[32]; static size_t usados = 0; static bool larga = false;
  while (Serial.available()) {
    const char c = Serial.read();
    if (c == '\r' || c == '\n') {
      if (larga) Serial.println("Orden demasiado larga; descartada.");
      else if (usados) { linea[usados] = 0; orden(linea); }
      usados = 0; larga = false;
    } else if (c >= 32 && !larga) {
      if (usados + 1 < sizeof(linea)) linea[usados++] = c; else larga = true;
    }
  }
  const uint32_t ahora = millis();
  if (ahora - ultimoSensor >= 20) {
    if (activo >= 0 && ahora - ultimoSensor > 100) detener("FALLO: retraso de lectura.");
    ultimoSensor = ahora;
    for (int i = 0; i < 2; ++i) {
      Eje &e = ejes[i]; float a;
      e.valido = leer(e, a);
      if (!e.valido) {
        e.referencia = false;
        if (activo == i) detener("FALLO: encoder sin lectura valida.");
        continue;
      }
      if (e.referencia) {
        const float delta = remainderf(a - e.anterior, 360.0f);
        if (fabsf(delta) > 15) {
          e.referencia = false;
          if (activo == i) detener("FALLO: salto de encoder.");
        } else e.posicion += delta;
      }
      e.anterior = a;
    }
    if (activo >= 0) {
      const float cambio = ejes[activo].posicion - inicioPos;
      if (!sentidoMedido && fabsf(cambio) >= 0.12f) sentidoMedido = cambio > 0 ? 1 : -1;
      const float avance = sentidoMedido * cambio;
      if (avance < ultimoAvance - 0.3f) detener("FALLO: movimiento contrario al observado.");
      else if (avance >= 9.7f) { detener("Recorrido terminado (aprox. 10 grados)."); mostrar(); }
      else if (avance - ultimoAvance >= 0.12f) { ultimoAvance = avance; sinAvance = 0; }
    }
  }
  if (activo >= 0) {
    if (ahora - inicioMs >= 8000 || pulsos >= 160 || sinAvance >= 8) {
      detener("FALLO: tiempo/pulsos maximos o encoder no confirma avance.");
    } else if (uint32_t(micros() - ultimoPulso) >= 50000) {
      // Solo 20 pulsos/s. Sin acumulacion de pulsos atrasados.
      ultimoPulso = micros();
      digitalWrite(ejes[activo].step, HIGH); delayMicroseconds(5);
      digitalWrite(ejes[activo].step, LOW); ++pulsos; ++sinAvance;
    }
  }
  if (ahora - ultimaPantalla >= 500) { ultimaPantalla = ahora; mostrar(); }
}
