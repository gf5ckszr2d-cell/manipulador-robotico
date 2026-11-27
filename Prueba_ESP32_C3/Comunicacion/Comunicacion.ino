void setup() {
  Serial.begin(115200);
}

void loop() {
  if (Serial.available()) {
    String mensaje = Serial.readStringUntil('\n');
    mensaje.trim();
    if (mensaje.length()) {
      Serial.print("ESP32-C3 recibio: ");
      Serial.println(mensaje);
    }
  }
  delay(10);
}
