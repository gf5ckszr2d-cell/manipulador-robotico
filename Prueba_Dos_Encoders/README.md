# Solo lectura de dos AS5600

Mantener la fuente de 12 V apagada. Alimentar el WROOM por USB y ambos sensores a 3.3 V con GND comun. No requiere camara, motores ni WiFi.

| Conexion | Encoder 1 | Encoder 2 |
|---|---|---|
| VCC | 3.3 V | 3.3 V |
| GND | GND | GND |
| SDA | GPIO 21 | GPIO 13 |
| SCL | GPIO 22 | GPIO 14 |
| DIR | GND | GND |
| OUT / PGO | Sin conectar | Sin conectar |

Los sensores usan la misma direccion 0x36 en dos buses separados. Los pull-ups I2C deben ir a 3.3 V. No unir SDA/SCL de los dos sensores en un mismo bus.

Arduino IDE: abrir Prueba_Dos_Encoders.ino, seleccionar ESP32 Dev Module y el puerto del WROOM (anteriormente COM4). Cargar el programa. Monitor serie a 115200 baudios y pulsar EN/RESET para ver la cabecera.

PlatformIO: abrir esta carpeta y compilar/cargar el entorno wroom32d.

Muestra los dos encoders cada 500 ms; e solicita otra lectura. RAW va de 0 a 4095 y el angulo de 0 a menos de 360 grados. Al cruzar el cero vuelve a comenzar: no cuenta vueltas. Girar a mano cada iman/eje por separado y comprobar que cambia el encoder correspondiente. No forzar mecanismos ni transmisiones.

ERROR I2C indica falta de comunicacion. IMAN NO VALIDO muestra los indicadores de campo magnetico y no presenta el angulo como valido. Cada sensor se lee independientemente aunque el otro falle.

No genera pasos ni activa la bomba. Mantiene STEP/DIR 25/26 y 32/33 y salida de bomba 27 en LOW. No escribe registros del AS5600 ni borra o modifica la calibracion guardada por el firmware de calibracion.

Este diagnostico se actualizo para nombrar los sensores segun la asociacion
fisica corregida. Confirmar ambas lecturas con el montaje presente.
