// DrinkBot - firmware de trabajo del WROOM-32D.
//
// Recibe por WiFi la posicion del vaso en mm (x = hacia el frente, y = hacia la IZQUIERDA del
// robot, origen en el eje del hombro), calcula la cinematica inversa y mueve los dos NEMA 17
// con el LQR discreto del banco (K = [16.1187 8.5911], Ts = 20 ms) cerrado con los AS5600.
//
// Diferencias con WROOM_32D_Calibracion: mueve los dos ejes a la vez, sigue un perfil quintico
// con prealimentacion y puede emitir varios pulsos por periodo. Usa la MISMA calibracion
// (cero, signo y limites guardados con GUARDAR 1 y GUARDAR 2), asi que primero se calibra con
// ese firmware y despues se carga este.
//
// Ordenes HTTP (navegador o programa de la PC):
//   /estado                         estado en JSON
//   /ir?x=165&y=66                  lleva la boquilla a (x, y) mm
//   /servir?x=165&y=66&ms=3000      ir, bajar, bomba ms milisegundos, subir
//   /jog?j=1&deg=5                  mueve una articulacion en grados (relativo)
//   /bomba?ms=500                   prueba la bomba
//   /carro?pos=arriba|abajo         solo si PIN_VALVULA esta conectado
//   /parar                          detiene todo y desarma
#include <Arduino.h>
#include <Preferences.h>
#include <WebServer.h>
#include <WiFi.h>
#include <ESPmDNS.h>
#include <Wire.h>
#include <math.h>

// ============================ CONFIGURA AQUI ============================
const char *WIFI_SSID = "TU_WIFI";           // la misma red de 2.4 GHz que la camara y la PC
const char *WIFI_PASS = "TU_CLAVE";
const char *NOMBRE = "drinkbot-robot";       // http://drinkbot-robot.local

// Grados de la articulacion por pulso: 360 / (200 pasos * micropasos * 4). Paso completo = 0.45.
const float GRADOS_POR_PULSO[2] = {0.45f, 0.45f};

// Relacion entre el angulo relativo calibrado (CERO) y el angulo de la cinematica:
//   theta = OFFSET + SENTIDO * relativo
// Si el CERO se guardo con el brazo estirado hacia el frente: OFFSET = 0.
// SENTIDO = +1 si el relativo crece girando hacia la IZQUIERDA del robot (antihorario visto
// desde arriba); si /jog?j=1&deg=5 gira hacia la derecha, pon -1 en ese eje.
const float OFFSET_GRADOS[2] = {0.0f, 0.0f};
const int SENTIDO[2] = {+1, +1};

const float L1 = 180.0f, L2 = 160.0f;        // mm entre ejes
const float V_MAX = 20.0f;                   // grados/s del perfil (subir con cuidado, max ~60)
const float A_MAX = 50.0f;                   // grados/s^2 del perfil
const float MARGEN = 3.0f;                   // grados de holgura a los limites calibrados

const int PIN_BOMBA = 27;                    // ENA del L298N (HIGH = bomba encendida)
const int PIN_VALVULA = -1;                  // electrovalvula del piston; -1 = no conectada
const bool VALVULA_HIGH_SUBE = true;
const unsigned long T_SUBIR_MS = 1500, T_BAJAR_MS = 1500, T_GOTEO_MS = 1500;
// ========================================================================

// --- Igual que WROOM_32D_Calibracion (misma memoria) ---
struct Ajustes {
  float cero, minimo, maximo;
  int signo;
  bool tieneCero, tieneMin, tieneMax;
};
struct Eje {
  TwoWire &bus;
  int step, dir;
  Ajustes cfg{};
  bool listo = false;
};
Eje ejes[] = {{Wire, 25, 26}, {Wire1, 32, 33}};
constexpr int ENC = 0x36;
constexpr const char *CLAVES[] = {"eje1", "eje2"};

// LQR discreto del banco (disenar_lqr.m)
constexpr float K_POS = 16.118712f, K_VEL = 8.591128f, TS = 0.020f;

Preferences memoria;
WebServer server(80);

bool leerAbsoluto(Eje &eje, float &angulo) {
  TwoWire &bus = eje.bus;
  bus.beginTransmission(ENC);
  bus.write(0x0B);  // STATUS seguido por RAW ANGLE
  if (bus.endTransmission(false) != 0 || bus.requestFrom(ENC, 3) != 3) return false;
  const int estado = bus.read(), alto = bus.read(), bajo = bus.read();
  if ((estado & 0x38) != 0x20) return false;  // iman presente y en rango
  angulo = ((alto & 0x0F) * 256 + bajo) * (360.0f / 4096);
  return true;
}
float relativo(const Eje &eje, float absoluto) { return remainderf(absoluto - eje.cfg.cero, 360.0f); }
bool limitesValidos(const Ajustes &c) {
  return c.tieneCero && c.tieneMin && c.tieneMax && isfinite(c.cero) && c.cero >= 0 && c.cero < 360 &&
         (c.signo == 1 || c.signo == -1) && c.minimo >= -170 && c.maximo <= 170 && c.maximo - c.minimo > 2 * MARGEN;
}
float relATheta(int i, float rel) { return OFFSET_GRADOS[i] + SENTIDO[i] * rel; }
float thetaARel(int i, float th) { return (th - OFFSET_GRADOS[i]) * SENTIDO[i]; }

// --- Estado del movimiento (en angulo relativo de cada eje, grados) ---
struct Mov {
  bool activo = false;
  float r0[2], r1[2], T = 0;       // perfil quintico de r0 a r1 en T segundos
  uint32_t t0 = 0, ultimaLectura = 0;
  float medido[2] = {0, 0}, mando[2] = {0, 0};
  uint32_t ultimoPulso[2] = {0, 0};
  int pulsosSinGiro[2] = {0, 0};
  float refGiro[2] = {0, 0};
} mov;

enum Fase { LISTO, SUBIENDO, MOVIENDO, BAJANDO, SIRVIENDO, GOTEANDO, RETIRANDO, FALLO };
const char *NOMBRES[] = {"listo", "subiendo", "moviendo", "bajando", "sirviendo", "goteando", "retirando", "fallo"};
Fase fase = LISTO;
unsigned long tFase = 0, dosisMs = 0;
bool servirAlLlegar = false;
float objetivo[2] = {0, 0};
String ultimoError = "";

void irFase(Fase f) { fase = f; tFase = millis(); }
void bomba(bool on) { digitalWrite(PIN_BOMBA, on ? HIGH : LOW); }
void carro(bool arriba) { if (PIN_VALVULA >= 0) digitalWrite(PIN_VALVULA, arriba == VALVULA_HIGH_SUBE ? HIGH : LOW); }

void fallo(const String &motivo) {
  mov.activo = false;
  mov.mando[0] = mov.mando[1] = 0;
  bomba(false);
  ejes[0].listo = ejes[1].listo = false;
  ultimoError = motivo;
  Serial.println("FALLO: " + motivo);
  irFase(FALLO);
}

bool leerRelativos(float r[2]) {
  for (int i = 0; i < 2; ++i) {
    float a;
    if (!leerAbsoluto(ejes[i], a)) return false;
    r[i] = relativo(ejes[i], a);
  }
  return true;
}

// Cinematica inversa en mm; elige la rama dentro de limites mas cercana a la postura actual
bool inversa(float x, float y, float rel[2]) {
  const float c2 = (x * x + y * y - L1 * L1 - L2 * L2) / (2 * L1 * L2);
  if (c2 > 1 || c2 < -1) { ultimoError = "fuera del alcance (20 a 340 mm)"; return false; }
  float actual[2];
  if (!leerRelativos(actual)) { ultimoError = "sin lectura de encoder"; return false; }
  float mejor = 1e9; bool ok = false;
  for (int s = -1; s <= 1; s += 2) {
    const float s2 = s * sqrtf(1 - c2 * c2);
    const float t2 = atan2f(s2, c2) * RAD_TO_DEG;
    const float t1 = (atan2f(y, x) - atan2f(L2 * s2, L1 + L2 * c2)) * RAD_TO_DEG;
    const float r[2] = {thetaARel(0, t1), thetaARel(1, t2)};
    bool dentro = true;
    for (int i = 0; i < 2; ++i)
      if (r[i] < ejes[i].cfg.minimo + MARGEN || r[i] > ejes[i].cfg.maximo - MARGEN) dentro = false;
    if (!dentro) continue;
    const float costo = fabsf(r[0] - actual[0]) + fabsf(r[1] - actual[1]);
    if (costo < mejor) { mejor = costo; rel[0] = r[0]; rel[1] = r[1]; ok = true; }
  }
  if (!ok) ultimoError = "ninguna rama dentro de los limites calibrados";
  return ok;
}

bool iniciarMovimiento(const float destino[2]) {
  if (!ejes[0].listo || !ejes[1].listo) { ultimoError = "ejes sin calibrar o desarmados"; return false; }
  float r0[2];
  if (!leerRelativos(r0)) { ultimoError = "sin lectura de encoder"; return false; }
  float T = 0.2f;
  for (int i = 0; i < 2; ++i) {
    const float d = fabsf(destino[i] - r0[i]);
    T = max(T, max(1.875f * d / V_MAX, sqrtf(5.7735f * d / A_MAX)));   // cotas del informe
    mov.r0[i] = r0[i]; mov.r1[i] = destino[i];
    mov.medido[i] = r0[i]; mov.mando[i] = 0; mov.pulsosSinGiro[i] = 0; mov.refGiro[i] = r0[i];
  }
  mov.T = T; mov.t0 = mov.ultimaLectura = millis(); mov.activo = true;
  return true;
}

void pulso(int i, int sentido) {  // sentido = +1 aumenta el angulo relativo
  Eje &e = ejes[i];
  digitalWrite(e.dir, sentido * e.cfg.signo > 0 ? HIGH : LOW);
  delayMicroseconds(5);
  digitalWrite(e.step, HIGH);
  delayMicroseconds(5);
  digitalWrite(e.step, LOW);
}

// Lazo de control: cada 20 ms LQR con prealimentacion; entre medias, pulsos a la velocidad mandada
void actualizarMovimiento() {
  if (!mov.activo) return;
  const uint32_t ahora = millis();
  if (ahora - mov.ultimaLectura >= 20) {
    const float dt = (ahora - mov.ultimaLectura) * 0.001f;
    mov.ultimaLectura = ahora;
    float r[2];
    if (!leerRelativos(r)) { fallo("sin lectura de encoder durante el movimiento"); return; }
    const float t = (ahora - mov.t0) * 0.001f;
    const float u = constrain(t / mov.T, 0.0f, 1.0f);
    const float s = u * u * u * (10 - 15 * u + 6 * u * u);
    const float sd = (t < mov.T) ? 30 * u * u * (1 - u) * (1 - u) / mov.T : 0;
    const float sdd = (t < mov.T) ? 60 * u * (1 - u) * (1 - 2 * u) / (mov.T * mov.T) : 0;
    bool listos = t >= mov.T;
    for (int i = 0; i < 2; ++i) {
      const Ajustes &c = ejes[i].cfg;
      if (r[i] < c.minimo || r[i] > c.maximo) { fallo("eje " + String(i + 1) + " fuera de los limites"); return; }
      const float d = mov.r1[i] - mov.r0[i];
      const float qr = mov.r0[i] + d * s, qdr = d * sd, qddr = d * sdd;
      const float e = qr - r[i];
      const float a = qddr + K_POS * e + K_VEL * (qdr - mov.mando[i]);
      mov.mando[i] = constrain(mov.mando[i] + a * dt, -1.5f * V_MAX, 1.5f * V_MAX);
      const float tol = max(0.3f, 0.6f * GRADOS_POR_PULSO[i]);
      if (t >= mov.T && fabsf(e) <= tol) mov.mando[i] = 0;
      if (fabsf(mov.r1[i] - r[i]) > tol) listos = false;
      // el encoder debe confirmar el giro
      if (fabsf(r[i] - mov.refGiro[i]) >= 0.12f) { mov.refGiro[i] = r[i]; mov.pulsosSinGiro[i] = 0; }
      else if (mov.pulsosSinGiro[i] > 8) { fallo("el encoder del eje " + String(i + 1) + " no confirma el giro"); return; }
    }
    if (listos) { mov.activo = false; mov.mando[0] = mov.mando[1] = 0; return; }
    if (t > mov.T + 3.0f) { fallo("no llego a tiempo"); return; }
  }
  const uint32_t us = micros();
  for (int i = 0; i < 2; ++i) {
    const float w = mov.mando[i];
    if (fabsf(w) < 0.05f) continue;
    const uint32_t periodo = (uint32_t)(GRADOS_POR_PULSO[i] / fabsf(w) * 1e6f);
    if (us - mov.ultimoPulso[i] >= periodo) {
      mov.ultimoPulso[i] = us;
      pulso(i, w > 0 ? 1 : -1);
      ++mov.pulsosSinGiro[i];
    }
  }
}

void actualizarCiclo() {
  const unsigned long dt = millis() - tFase;
  const bool hayValvula = PIN_VALVULA >= 0;
  switch (fase) {
    case SUBIENDO:
      if (!hayValvula || dt >= T_SUBIR_MS) {
        if (iniciarMovimiento(objetivo)) irFase(MOVIENDO); else fallo(ultimoError);
      }
      break;
    case MOVIENDO:
      if (!mov.activo) {
        if (servirAlLlegar) { carro(false); irFase(BAJANDO); } else irFase(LISTO);
      }
      break;
    case BAJANDO:
      if (!hayValvula || dt >= T_BAJAR_MS) { bomba(true); irFase(SIRVIENDO); }
      break;
    case SIRVIENDO:
      if (dt >= dosisMs) { bomba(false); irFase(GOTEANDO); }
      break;
    case GOTEANDO:
      if (dt >= T_GOTEO_MS) { carro(true); irFase(RETIRANDO); }
      break;
    case RETIRANDO:
      if (!hayValvula || dt >= T_SUBIR_MS) irFase(LISTO);
      break;
    default: break;
  }
}

// ----------------------------- HTTP -----------------------------
void responder(int codigo, const String &json) {
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.send(codigo, "application/json", json);
}

String estadoJson() {
  float r[2] = {NAN, NAN};
  const bool ok = leerRelativos(r);
  const float t1 = relATheta(0, r[0]), t2 = relATheta(1, r[1]);
  const float a1 = t1 * DEG_TO_RAD, a2 = t2 * DEG_TO_RAD;
  String s = "{\"fase\":\"" + String(NOMBRES[fase]) + "\",\"ocupado\":" + String(fase != LISTO && fase != FALLO ? "true" : "false");
  s += ",\"encoders\":" + String(ok ? "true" : "false");
  s += ",\"calibrado\":" + String(ejes[0].listo && ejes[1].listo ? "true" : "false");
  if (ok) {
    s += ",\"t1\":" + String(t1, 2) + ",\"t2\":" + String(t2, 2);
    s += ",\"x\":" + String(L1 * cosf(a1) + L2 * cosf(a1 + a2), 1) + ",\"y\":" + String(L1 * sinf(a1) + L2 * sinf(a1 + a2), 1);
  }
  s += ",\"error\":\"" + ultimoError + "\"}";
  return s;
}

bool ocupado() {
  if (fase != LISTO && fase != FALLO) { responder(409, "{\"ok\":false,\"error\":\"ocupado: " + String(NOMBRES[fase]) + "\"}"); return true; }
  return false;
}

void ordenIr(bool servir) {
  if (ocupado()) return;
  if (!server.hasArg("x") || !server.hasArg("y")) { responder(400, "{\"ok\":false,\"error\":\"faltan x e y\"}"); return; }
  ultimoError = "";
  float rel[2];
  if (!inversa(server.arg("x").toFloat(), server.arg("y").toFloat(), rel)) {
    responder(422, "{\"ok\":false,\"error\":\"" + ultimoError + "\"}"); return;
  }
  objetivo[0] = rel[0]; objetivo[1] = rel[1];
  servirAlLlegar = servir;
  dosisMs = server.hasArg("ms") ? constrain(server.arg("ms").toInt(), 0, 30000) : 3000;
  carro(true);
  irFase(SUBIENDO);
  responder(200, "{\"ok\":true,\"t1\":" + String(relATheta(0, rel[0]), 2) + ",\"t2\":" + String(relATheta(1, rel[1]), 2) + "}");
}

void armarDesdeMemoria() {
  if (!memoria.begin("scara-v1", true)) { ultimoError = "sin memoria de calibracion"; return; }
  for (int i = 0; i < 2; ++i) {
    Ajustes g{};
    if (memoria.getBytesLength(CLAVES[i]) == sizeof(g) && memoria.getBytes(CLAVES[i], &g, sizeof(g)) == sizeof(g) && limitesValidos(g)) {
      ejes[i].cfg = g;
      float a;
      ejes[i].listo = leerAbsoluto(ejes[i], a);
    }
  }
  memoria.end();
  if (!ejes[0].listo || !ejes[1].listo) ultimoError = "falta calibrar (GUARDAR 1 y 2) o un encoder no responde";
}

void setup() {
  Serial.begin(115200);
  digitalWrite(PIN_BOMBA, LOW);
  pinMode(PIN_BOMBA, OUTPUT);
  if (PIN_VALVULA >= 0) { pinMode(PIN_VALVULA, OUTPUT); carro(true); }
  for (Eje &e : ejes) { digitalWrite(e.step, LOW); pinMode(e.step, OUTPUT); pinMode(e.dir, OUTPUT); }
  Wire.begin(13, 14, 100000);
  Wire1.begin(21, 22, 100000);
  Wire.setTimeOut(20);
  Wire1.setTimeOut(20);
  armarDesdeMemoria();
  Serial.printf("Calibracion: eje1 %s, eje2 %s\n", ejes[0].listo ? "OK" : "FALTA", ejes[1].listo ? "OK" : "FALTA");

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.print("Conectando a WiFi");
  while (WiFi.status() != WL_CONNECTED) { delay(400); Serial.print("."); }
  Serial.printf("\nRobot listo en http://%s  (o http://%s.local)\n", WiFi.localIP().toString().c_str(), NOMBRE);
  MDNS.begin(NOMBRE);
  MDNS.addService("http", "tcp", 80);

  server.on("/estado", [] { responder(200, estadoJson()); });
  server.on("/ir", [] { ordenIr(false); });
  server.on("/servir", [] { ordenIr(true); });
  server.on("/jog", [] {
    if (ocupado()) return;
    const int i = server.arg("j") == "2" ? 1 : 0;
    float r[2];
    if (!leerRelativos(r)) { responder(500, "{\"ok\":false,\"error\":\"sin lectura de encoder\"}"); return; }
    const float d = constrain(server.arg("deg").toFloat(), -15.0f, 15.0f) * SENTIDO[i];  // grados de theta
    float destino[2] = {r[0], r[1]};
    destino[i] = constrain(r[i] + d, ejes[i].cfg.minimo + MARGEN, ejes[i].cfg.maximo - MARGEN);
    servirAlLlegar = false;
    if (!iniciarMovimiento(destino)) { responder(422, "{\"ok\":false,\"error\":\"" + ultimoError + "\"}"); return; }
    irFase(MOVIENDO);
    responder(200, "{\"ok\":true}");
  });
  server.on("/bomba", [] {
    if (ocupado()) return;
    dosisMs = constrain(server.arg("ms").toInt(), 0, 10000);
    bomba(true);
    irFase(SIRVIENDO);
    responder(200, "{\"ok\":true}");
  });
  server.on("/carro", [] {
    if (ocupado()) return;
    if (PIN_VALVULA < 0) { responder(400, "{\"ok\":false,\"error\":\"valvula no conectada\"}"); return; }
    carro(server.arg("pos") != "abajo");
    responder(200, "{\"ok\":true}");
  });
  server.on("/parar", [] {
    fallo("parada manual");
    responder(200, "{\"ok\":true}");
  });
  server.on("/armar", [] {          // tras un FALLO: vuelve a leer la calibracion y los encoders
    if (fase != FALLO && fase != LISTO) { ocupado(); return; }
    ultimoError = "";
    armarDesdeMemoria();
    irFase(LISTO);
    responder(200, estadoJson());
  });
  server.begin();
}

void loop() {
  server.handleClient();
  actualizarMovimiento();
  actualizarCiclo();
}
