constexpr int STEP = 25;
constexpr int DIR = 26;
constexpr int PULSOS = 17;

void setup() {
  pinMode(STEP, OUTPUT);
  digitalWrite(STEP, LOW);
  pinMode(DIR, OUTPUT);
  Serial.begin(115200);
  Serial.println("D: derecha; I: izquierda");
}

void loop() {
  if (!Serial.available()) return;
  const int comando = Serial.read();
  const bool derecha = comando == 'D' || comando == 'd';
  if (!derecha && comando != 'I' && comando != 'i') return;
  digitalWrite(DIR, derecha ? HIGH : LOW);
  delayMicroseconds(100);
  for (int i = 0; i < PULSOS; ++i) {
    digitalWrite(STEP, HIGH);
    delayMicroseconds(5000);
    digitalWrite(STEP, LOW);
    delayMicroseconds(5000);
  }
  Serial.println(derecha ? "Derecha: 17 pasos" : "Izquierda: 17 pasos");
}
