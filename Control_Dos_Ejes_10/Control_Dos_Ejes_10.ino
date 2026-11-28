#include <Arduino.h>
#include <Preferences.h>
#include <Wire.h>
#include <math.h>
#include <stdlib.h>

struct Ajustes {
  float cero, minimo, maximo;
  int signo;
  bool tieneCero, tieneMin, tieneMax;
};

struct Eje {
  TwoWire &bus;
  int step, dir;
  Ajustes cfg{};
  bool armado = false; bool signoConfirmado = false;
  float gradosPorPulso = 0;
};

Eje ejes[] = {{Wire1, 25, 26}, {Wire, 32, 33}}; // Encoders intercambiados respecto al firmware original.
constexpr int PIN_BOMBA = 27;
constexpr int ENC = 0x36;
constexpr float MARGEN = 3.0f; // Ajustar seg?n paso m?ximo real y montaje.
constexpr float UMBRAL_GIRO = 0.12f;
constexpr int PULSOS_JOG = 3;
constexpr const char *CLAVES[] = {"eje1", "eje2"};
Preferences memoria;
bool memoriaLista;

// LQR discreto de [ángulo, velocidad], entrada aceleración. Ver disenar_lqr.m.
constexpr float K_POS = 16.118712f;
constexpr float K_VEL = 8.591128f;
constexpr float TS = 0.020f;
constexpr float V_MAX = 12.0f;
constexpr float A_MAX = 50.0f;
struct Movimiento {
  int eje = -1;
  float objetivo, anterior, velocidad, mando, fase, referenciaPulso;
  int sentido, pulsosSinLectura;
  uint32_t inicio, ultima;
} lqr;

bool leerAbsoluto(Eje &eje, float &angulo);
float relativo(const Eje &eje, float absoluto);
bool limitesValidos(const Ajustes &c);
void informar(int n, Eje &eje);
void pulso(Eje &eje, int direccion);
void terminarLqr(const char *mensaje, bool fallo) {
  if (fallo && lqr.eje >= 0) ejes[lqr.eje].armado = false;
  lqr.eje = -1;
  Serial.println(mensaje);
}

bool leerAbsoluto(Eje &eje, float &angulo) {
  TwoWire &bus = eje.bus;
  bus.beginTransmission(ENC);
  bus.write(0x0B); // STATUS seguido por RAW ANGLE.
  if (bus.endTransmission(false) != 0 || bus.requestFrom(ENC, 3) != 3) return false;
  const int estado = bus.read();
  const int alto = bus.read();
  const int bajo = bus.read();
  if ((estado & 0x38) != 0x20) return false;
  angulo = ((alto & 0x0F) * 256 + bajo) * (360.0f / 4096);
  return true;
}

float relativo(const Eje &eje, float absoluto) {
  return remainderf(absoluto - eje.cfg.cero, 360.0f);
}

bool limitesValidos(const Ajustes &c) {
  return c.tieneCero && c.tieneMin && c.tieneMax && isfinite(c.cero) &&
         c.cero >= 0 && c.cero < 360 && (c.signo == 1 || c.signo == -1) &&
         c.minimo >= -170 && c.maximo <= 170 && c.maximo - c.minimo > 2 * MARGEN;
}

void informar(int n, Eje &eje) {
  float a;
  if (!leerAbsoluto(eje, a)) {
    eje.armado = false;
    Serial.printf("Eje %d: error de I2C o campo del iman. Desarmado.\n", n);
    return;
  }
  const Ajustes &c = eje.cfg;
  Serial.printf("Eje %d: absoluto %.2f grados", n, a);
  if (c.tieneCero) Serial.printf(" | relativo %.2f", relativo(eje, a));
  if (c.tieneMin) Serial.printf(" | min %.2f", c.minimo);
  if (c.tieneMax) Serial.printf(" | max %.2f", c.maximo);
  Serial.printf(" | signo %d | %s\n", c.signo, eje.armado ? "ARMADO" : "DESARMADO");
}

void pulso(Eje &eje, int direccion) {
  digitalWrite(eje.dir, direccion > 0 ? HIGH : LOW);
  delayMicroseconds(100);
  digitalWrite(eje.step, HIGH);
  delayMicroseconds(10);
  digitalWrite(eje.step, LOW);
  delay(30);
}

void actualizarLqr() {
  if (lqr.eje < 0) return;
  const uint32_t ahora = millis();
  const uint32_t transcurrido = ahora - lqr.ultima;
  if (transcurrido < 20) return;
  Eje &eje = ejes[lqr.eje];
  const Ajustes &c = eje.cfg;
  float absoluto;
  if (!eje.armado || ahora - lqr.inicio > 8000 || transcurrido > 80 ||
      !leerAbsoluto(eje, absoluto)) {
    terminarLqr("LQR detenido: encoder, temporizacion o tiempo maximo.", true);
    return;
  }
  lqr.ultima = ahora;
  const float dt = transcurrido * 0.001f;
  const float pos = relativo(eje, absoluto);
  if (pos < c.minimo || pos > c.maximo) {
    terminarLqr("LQR detenido: fuera de rango.", true);
    return;
  }
  lqr.velocidad = 0.75f * lqr.velocidad + 0.25f * (pos - lqr.anterior) / dt;
  lqr.anterior = pos;
  const float avance = lqr.sentido * (pos - lqr.referenciaPulso);
  if (lqr.pulsosSinLectura && avance < -UMBRAL_GIRO) {
    terminarLqr("LQR detenido: sentido invertido.", true);
    return;
  }
  if (avance >= UMBRAL_GIRO) {
    lqr.referenciaPulso = pos;
    lqr.pulsosSinLectura = 0;
  } else if (lqr.pulsosSinLectura >= 5) {
    terminarLqr("LQR detenido: el encoder no confirma giro.", true);
    return;
  }
  static uint32_t ultimaTelemetria = 0;
  if (ahora - ultimaTelemetria >= 250) {
    ultimaTelemetria = ahora;
    Serial.printf("Eje %d: pos %.2f | objetivo %.2f\n", lqr.eje + 1, pos, lqr.objetivo);
  }
  const float error = lqr.objetivo - pos;
  const float tolerancia = max(0.3f, 0.6f * eje.gradosPorPulso);
  if (fabsf(error) <= tolerancia) {
    lqr.mando = lqr.fase = 0;
    if (fabsf(lqr.velocidad) < 1.0f) terminarLqr("Objetivo LQR alcanzado. Envia POS para comprobarlo.", false);
    return;
  }
  const float aceleracion = constrain(K_POS * error - K_VEL * lqr.velocidad, -A_MAX, A_MAX);
  lqr.mando = constrain(lqr.mando + aceleracion * dt, -V_MAX, V_MAX);
  lqr.fase += lqr.mando * dt / eje.gradosPorPulso;
  if (fabsf(lqr.fase) < 1.0f) return;
  const int sentido = lqr.fase > 0 ? 1 : -1;
  if ((sentido > 0 && pos + MARGEN >= c.maximo) ||
      (sentido < 0 && pos - MARGEN <= c.minimo)) {
    terminarLqr("LQR detenido por margen del limite.", true);
    return;
  }
  if (sentido != lqr.sentido || !lqr.pulsosSinLectura) {
    lqr.sentido = sentido;
    lqr.referenciaPulso = pos;
    lqr.pulsosSinLectura = 0;
  }
  digitalWrite(eje.dir, sentido * c.signo > 0 ? HIGH : LOW);
  delayMicroseconds(100);
  digitalWrite(eje.step, HIGH);
  delayMicroseconds(10);
  digitalWrite(eje.step, LOW);
  ++lqr.pulsosSinLectura;
  // A lo sumo un pulso por ciclo y sin acumulación de pulsos atrasados.
  lqr.fase = constrain(lqr.fase - sentido, -1.0f, 1.0f);
}

void mover(int n, int direccion) {
  Eje &eje = ejes[n - 1];
  float absoluto;
  if (!eje.armado || !eje.signoConfirmado || eje.gradosPorPulso <= 0) {
    Serial.println("Requiere CERO, MIN, MAX, SIGNO, PASO y ARMAR de este eje."); return;
  }
  if (!leerAbsoluto(eje, absoluto)) {
    eje.armado = false; Serial.println("Encoder no valido. Eje desarmado."); return;
  }
  const float pos = relativo(eje, absoluto);
  const float destino = pos + direccion * 10.0f;
  if (pos < eje.cfg.minimo || pos > eje.cfg.maximo ||
      destino < eje.cfg.minimo + MARGEN || destino > eje.cfg.maximo - MARGEN) {
    Serial.println("Orden de 10 grados rechazada: excede limites o margen de 3 grados."); return;
  }
  lqr = Movimiento{};
  lqr.eje = n - 1;
  lqr.objetivo = destino;
  lqr.anterior = lqr.referenciaPulso = pos;
  lqr.inicio = lqr.ultima = millis();
  Serial.printf("Eje %d: %.2f -> %.2f grados relativos. PARO para detener.\n", n, pos, destino);
}
void ayuda() {
  Serial.println("POS | CERO n | MIN n [grados] | MAX n [grados]");
  Serial.println("PULSO n + o - (calibracion, un paso sin limites) | SIGNO n + o -");
  Serial.println("ARMAR n | PARO | GUARDAR n | D/I eje 1 (+10/-10 grados) | R/L eje 2 (+10/-10 grados) | AYUDA. n = 1 o 2.");
  Serial.println("PASO n grados_por_pulso (obligatorio). GO n objetivo (max 15 grados).");
  Serial.println("Eje1: STEP25 DIR26 SDA21 SCL22 | Eje2: STEP32 DIR33 SDA13 SCL14");
  Serial.println("D/R aumentan el angulo del encoder; I/L lo reducen. Verificar sentido fisico.");
}

void ordenar(char *linea) {
  for (char *p = linea; *p; ++p) *p = toupper((unsigned char)*p);
  char *orden = strtok(linea, " \t");
  if (!orden) return;
  char *numero = strtok(nullptr, " \t");
  char *valor = strtok(nullptr, " \t");
  if (strtok(nullptr, " \t")) { ayuda(); return; }
  if (lqr.eje >= 0 && strcmp(orden, "PARO") && strcmp(orden, "POS")) {
    Serial.println("LQR en movimiento. Usa POS o PARO.");
    return;
  }
  if (!numero) {
    if (!strcmp(orden, "POS")) {
      informar(1, ejes[0]);
      informar(2, ejes[1]);
    } else if (!strcmp(orden, "PARO")) {
      lqr.eje = -1;
      for (Eje &eje : ejes) eje.armado = false;
      Serial.println("Ambos ejes desarmados.");
    } else if (!strcmp(orden, "D")) mover(1, 1);
    else if (!strcmp(orden, "I")) mover(1, -1);
    else if (!strcmp(orden, "R")) mover(2, 1);
    else if (!strcmp(orden, "L")) mover(2, -1);
    else ayuda();
    return;
  }
  if (strcmp(numero, "1") && strcmp(numero, "2")) { ayuda(); return; }
  const int n = numero[0] - '0';
  Eje &eje = ejes[n - 1];
  Ajustes &c = eje.cfg;
  const bool mas = valor && !strcmp(valor, "+");
  const bool menos = valor && !strcmp(valor, "-");
  if (!strcmp(orden, "GUARDAR") && !valor) {
    if (!memoriaLista || !limitesValidos(c) ||
        memoria.putBytes(CLAVES[n - 1], &c, sizeof(c)) != sizeof(c)) {
      Serial.println("No se guardo. Revisa cero, signo, limites y memoria.");
    } else Serial.println("Calibracion guardada. Siempre inicia desarmado.");
    return;
  }
  float actual;
  if (!leerAbsoluto(eje, actual)) {
    eje.armado = false;
    Serial.println("Sin angulo valido. Revisa conexion y posicion del iman.");
    return;
  }
  if ((!strcmp(orden, "PASO") || !strcmp(orden, "GO")) && valor) {
    char *fin;
    const float dato = strtof(valor, &fin);
    if (fin == valor || *fin || !isfinite(dato)) {
      Serial.println("Escribe un angulo numerico con punto decimal.");
      return;
    }
    if (!strcmp(orden, "PASO")) {
      if (dato < 0.1f || dato > 1.8f) {
        Serial.println("Paso fuera del rango de banco [0.1, 1.8] grados.");
        return;
      }
      eje.armado = false; eje.gradosPorPulso = dato;
      Serial.printf("Eje %d: %.3f grados de articulacion por pulso.\n", n, dato);
      return;
    }
    const float pos = relativo(eje, actual);
    if (!eje.armado || !eje.signoConfirmado || eje.gradosPorPulso <= 0 ||
        pos < c.minimo || pos > c.maximo ||
        dato < c.minimo + MARGEN || dato > c.maximo - MARGEN ||
        fabsf(dato - pos) > 15.0f) {
      Serial.println("GO rechazado: revisa armado, PASO, margen y recorrido maximo de 15 grados.");
      return;
    }
    lqr = Movimiento{};
    lqr.eje = n - 1;
    lqr.objetivo = dato;
    lqr.anterior = lqr.referenciaPulso = pos;
    lqr.inicio = lqr.ultima = millis();
    Serial.printf("LQR eje %d hacia %.2f grados.\n", n, dato);
    return;
  } else if (!strcmp(orden, "CERO") && !valor) {
    eje.armado = false;
    c.cero = actual;
    c.tieneCero = true;
    c.tieneMin = c.tieneMax = false; eje.signoConfirmado = false;
  } else if (!strcmp(orden, "PULSO") && (mas || menos)) {
    if (eje.armado) { Serial.println("Usa PARO antes del pulso de calibracion."); return; }
    pulso(eje, mas ? 1 : -1);
    float nuevo;
    if (leerAbsoluto(eje, nuevo)) {
      const float cambio = remainderf(nuevo - actual, 360.0f);
      Serial.printf("Cambio del encoder: %+.2f grados.\n", cambio);
      if (fabsf(cambio) >= UMBRAL_GIRO) {
        Serial.printf("Para este eje: SIGNO %d %c\n", n, (mas == (cambio > 0)) ? '+' : '-');
      } else Serial.println("Movimiento no confirmado. Revisa motor, transmision e iman.");
    } else Serial.println("Sin lectura despues del pulso.");
  } else if (!strcmp(orden, "SIGNO") && (mas || menos)) {
    eje.armado = false;
    c.signo = mas ? 1 : -1; eje.signoConfirmado = true;
  } else if (!strcmp(orden, "MIN") || !strcmp(orden, "MAX")) {
    if (!c.tieneCero) { Serial.println("Primero fija CERO."); return; }
    float limite = relativo(eje, actual);
    if (valor) {
      char *fin;
      limite = strtof(valor, &fin);
      if (fin == valor || *fin || !isfinite(limite)) {
        Serial.println("Escribe grados numericos, con punto decimal.");
        return;
      }
    }
    const bool minimo = orden[1] == 'I';
    if (limite < -170 || limite > 170 ||
        (minimo && c.tieneMax && c.maximo - limite <= 2 * MARGEN) ||
        (!minimo && c.tieneMin && limite - c.minimo <= 2 * MARGEN)) {
      Serial.println("Limite invalido. Usa [-170, 170] y mas de 6 grados entre extremos.");
      return;
    }
    eje.armado = false;
    if (minimo) { c.tieneMin = true; c.minimo = limite; }
    else { c.tieneMax = true; c.maximo = limite; }
  } else if (!strcmp(orden, "ARMAR") && !valor) {
    const float pos = relativo(eje, actual);
    eje.armado = limitesValidos(c) && eje.signoConfirmado && eje.gradosPorPulso > 0 && pos >= c.minimo && pos <= c.maximo;
    if (!eje.armado) Serial.println("Completa CERO, MIN, MAX, SIGNO y PASO; coloca el eje dentro del rango.");
  } else { ayuda(); return; }
  informar(n, eje);
}

void setup() {
  digitalWrite(PIN_BOMBA, LOW);
  pinMode(PIN_BOMBA, OUTPUT);
  for (Eje &eje : ejes) {
    digitalWrite(eje.step, LOW);
    pinMode(eje.step, OUTPUT);
    pinMode(eje.dir, OUTPUT);
  }
  Serial.begin(115200);
  Wire.begin(13, 14, 100000);
  Wire1.begin(21, 22, 100000);
  Wire.setTimeOut(20);
  Wire1.setTimeOut(20);
  memoriaLista = memoria.begin("jog10-cruzado");
  if (memoriaLista) {
    for (int i = 0; i < 2; ++i) {
      Ajustes guardados{};
      if (memoria.getBytesLength(CLAVES[i]) == sizeof(guardados) &&
          memoria.getBytes(CLAVES[i], &guardados, sizeof(guardados)) == sizeof(guardados) &&
          limitesValidos(guardados)) ejes[i].cfg = guardados;
    }
  }
  ayuda();
}

void loop() {
  static char linea[64];
  static size_t usados = 0;
  static bool excedida = false;
  actualizarLqr();
  static uint32_t ultimaPos = 0;
  if (lqr.eje < 0 && millis() - ultimaPos >= 1000 && !Serial.available()) {
    ultimaPos = millis(); informar(1, ejes[0]); informar(2, ejes[1]);
  }
  if (!Serial.available()) { delay(1); return; }
  const int ch = Serial.read();
  if (ch == '\n' || ch == '\r') {
    if (excedida) Serial.println("Orden demasiado larga.");
    else if (usados) {
      linea[usados] = '\0';
      ordenar(linea);
    }
    usados = 0;
    excedida = false;
  } else if ((ch == 8 || ch == 127) && usados && !excedida) {
    --usados;
  } else if (ch >= 32 && !excedida) {
    if (usados + 1 < sizeof(linea)) linea[usados++] = ch;
    else excedida = true;
  }
}
