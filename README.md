# Manipulador Robótico

Código de banco para un SCARA neumático con dos motores paso a paso, cámara y bomba. Este repositorio incluye el material de programación y simulación.

## Para abrirlo en la laptop

- **WROOM-32D (placa elegida):** abrir la carpeta `Prueba_WROOM_32D` en VS Code con PlatformIO y seleccionar `wroom32d`. Prueba física verificada con un NEMA, STEP en GPIO 25 y DIR en GPIO 26. Usar D/I en el monitor a 115200. En esta PC fue COM5; el puerto de la laptop puede ser distinto.
- **ESP32-C3 anterior:** abrir `Prueba_ESP32_C3` para los perfiles `lazo_abierto`, `lazo_cerrado` y el emisor de prueba `cam_prueba`. Los dos perfiles nuevos y el ejemplo de cámara compilaron; su integración física sigue pendiente. El perfil cerrado de la C3 espera un TCA9548A.
- **Simulink:** abrir `Control_PID_Simulink/DrinkBot_PID_Basico.slx` desde MATLAB R2024b y pulsar Run. También se puede ejecutar `abrir_pid_drinkbot` desde esa carpeta. Es la simulación de dos PID con una planta aproximada. El modelo acoplado `Prueba_ESP32_C3/modelo_scara.m` es una función MATLAB separada y no carga automáticamente en el diagrama. No hay LQR ajustado al robot.
- `Calculo_Dinamica/resultados.json` conserva solo la muestra de inercia que necesita el script para regenerar el SLX.

**Prueba con dos encoders y LQR:** abre [WROOM_32D_Calibracion](WROOM_32D_Calibracion/README.md) para calibrar cero y límites por serie y probar el control experimental de un eje a la vez.

## Conexionado previsto para el WROOM-32D

### Driver 1 (A4988, NEMA 1)

| Pin | Conexión |
|---|---|
| STEP / DIR | GPIO 25 / GPIO 26 |
| VDD / GND lógico | 3V3 del WROOM / GND común |
| RESET y SLEEP | Unidos a 3V3 |
| EN | GND |
| MS1, MS2 y MS3 | Sin conectar, paso completo |
| VMOT / GND de potencia | Positivo / negativo de la fuente de motores |
| 1A–1B / 2A–2B | Primera / segunda bobina del NEMA 1 |

### Driver 2 (A4988, NEMA 2)

| Pin | Conexión |
|---|---|
| STEP / DIR | GPIO 32 / GPIO 33 |
| VDD / GND lógico | 3V3 del WROOM / GND común |
| RESET y SLEEP | Unidos a 3V3 |
| EN | GND |
| MS1, MS2 y MS3 | Sin conectar, paso completo |
| VMOT / GND de potencia | Positivo / negativo de la fuente de motores |
| 1A–1B / 2A–2B | Primera / segunda bobina del NEMA 2 |

Colocar un condensador electrolítico de al menos 47 µF junto a VMOT y GND de cada A4988. Con EN a GND los motores siguen energizados en reposo. Medir de nuevo VREF si cambió VDD. Apagar la fuente de potencia y desconectar el USB antes de cambiar conexiones. [Referencia del A4988](https://www.pololu.com/product/1182).

### Encoders AS5600

| Dispositivo | SDA | SCL | Alimentación |
|---|---|---|---|
| Encoder 1, I²C 0 | GPIO 13 | GPIO 14 | 3V3 y GND |
| Encoder 2, I²C 1 | GPIO 21 | GPIO 22 | 3V3 y GND |

Cada AS5600 tiene dirección 0x36. Mantener los buses separados y usar pull-ups a 3,3 V en ambos buses. Si los módulos no las incluyen, usar 4,7 kΩ por línea como punto de partida para cables cortos. OUT queda libre en ambos módulos. [Dos buses I²C del ESP32](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/i2c.html).

### Bomba (L298N, canal A)

| Pin | Conexión |
|---|---|
| ENA | GPIO 27, con el jumper de ENA retirado y 10 kΩ hacia GND |
| IN1 / IN2 | 3V3 / GND |
| OUT1 / OUT2 | Bomba DC, respetando polaridad |
| VS / GND | Fuente externa de la bomba / GND común |
| 5V | Dejar el borne libre si el regulador integrado está habilitado y la fuente está dentro del rango admitido por el módulo. Con regulador deshabilitado, alimentar la lógica según el pinout del módulo. |

El WROOM se alimenta por USB. Mantener GND común. [Datos eléctricos del L298](https://www.st.com/resource/en/datasheet/cd00000240.pdf).

### ESP32-CAM

| Enlace | Conexión |
|---|---|
| ESP-NOW | Sin cables de señal |
| UART, aviso de vaso | CAM U0T/TX a GPIO 16 RX del WROOM, más GND común |
| UART, retorno opcional | GPIO 17 TX del WROOM a CAM U0R/RX. Desconectar el retorno al programar la cámara. |

La prueba original del WROOM controla un solo NEMA. El proyecto de calibración usa los dos buses y permite probar el LQR por eje. Quedan pendientes la validación física del lazo cerrado, la integración de cámara y bomba y la prueba conjunta. Los tiempos de llenado y la secuencia neumática se calibrarán en el montaje.
