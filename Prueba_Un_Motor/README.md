# Prueba de un motor y encoder

Arduino IDE: abrir Prueba_Un_Motor.ino, seleccionar ESP32 Dev Module y el puerto USB. Solo necesita Arduino para ESP32 y Wire, incluida con el core. PlatformIO: abrir esta carpeta y usar el entorno wroom32d.

Monitor serie a 115200 baudios. Enviar i o d para mover 20 pasos a 100 pasos/s; s para detener los pulsos; e para leer; z para poner el cero relativo en RAM; h para ayuda. Se aceptan mayusculas y cualquier terminacion de linea. El arranque no genera pasos. No se encolan movimientos durante un movimiento activo.

Pines: A4988 STEP=25, DIR=26, ENABLE=GND, RESET/SLEEP/VDD=3.3V. AS5600 SDA=13, SCL=14, VCC=3.3V, DIR=GND; OUT y PGO libres. Mantener masa comun entre ESP32, driver y negativo de fuente. Los pull-ups I2C deben ir a 3.3V. MS1/MS2/MS3 libres usan los pull-down internos del A4988: paso completo.

Antes de alimentar: ajustar el limite de corriente del A4988 para el motor y la resistencia de sensado de TU modulo; colocar un condensador electrolitico de al menos 47 uF, con tension nominal superior a la fuente, junto a VMOT/GND respetando polaridad. No conectar/desconectar bobinas con alimentacion. VMOT usa la fuente de motor, nunca el pin 3.3V del ESP32. Probar el motor sin carga y lejos de topes. ENABLE a GND mantiene corriente en reposo; s no corta la corriente ni es un paro de emergencia.

El AS5600 requiere un iman diametral centrado en el eje. El programa muestra RAW 0..4095, angulo absoluto y desplazamiento relativo -180..180 grados. No cuenta vueltas, no hace homing, ni PID ni deteccion de pasos perdidos. El cero se reinicia al arrancar o recuperar una lectura valida. Bloquea el inicio si el encoder no responde o el campo magnetico no es valido; no supervisa el sensor durante los 20 pasos. Para un motor de 200 pasos/vuelta conectado directamente, 20 pasos equivalen a 36 grados; depende del motor y transmision. Si el sentido fisico queda invertido, cambiar DERECHA_HIGH.

Referencias: https://www.pololu.com/product/1182 y https://github.com/Seeed-Studio/Seeed_Arduino_AS5600/blob/master/src/AS5600.h

No probado en hardware. Verificar compilacion con el core ESP32 instalado antes de cargar.
