# Manipulador Robótico

Código de banco para un SCARA neumático con dos motores paso a paso, cámara y bomba. Este repositorio incluye el material de programación y simulación.

## Para abrirlo en la laptop

- **WROOM-32D (placa elegida):** abrir la carpeta `Prueba_WROOM_32D` en VS Code con PlatformIO y seleccionar `wroom32d`. Prueba física verificada con un NEMA, STEP en GPIO 25 y DIR en GPIO 26. Usar D/I en el monitor a 115200. En esta PC fue COM5; el puerto de la laptop puede ser distinto.
- **ESP32-C3 anterior:** abrir `Prueba_ESP32_C3` para los perfiles `lazo_abierto`, `lazo_cerrado` y el emisor de prueba `cam_prueba`. Los dos perfiles nuevos y el ejemplo de cámara compilaron; su integración física sigue pendiente. El perfil cerrado de la C3 espera un TCA9548A.
- **Simulink:** abrir `Control_PID_Simulink/DrinkBot_PID_Basico.slx` desde MATLAB R2024b y pulsar Run. También se puede ejecutar `abrir_pid_drinkbot` desde esa carpeta. Es la simulación de dos PID con una planta aproximada. El modelo acoplado `Prueba_ESP32_C3/modelo_scara.m` es una función MATLAB separada y no carga automáticamente en el diagrama. No hay LQR ajustado al robot.
- `Calculo_Dinamica/resultados.json` conserva solo la muestra de inercia que necesita el script para regenerar el SLX.

## Conexionado previsto para el WROOM-32D

| Dispositivo | GPIO / señal |
|---|---|
| NEMA 1 / A4988 | GPIO 25 STEP, GPIO 26 DIR |
| NEMA 2 / A4988 | GPIO 32 STEP, GPIO 33 DIR |
| Bomba / L298N | GPIO 27 ENA, quitar jumper ENA |
| AS5600 eje 1 / I²C 0 | GPIO 13 SDA, GPIO 14 SCL |
| AS5600 eje 2 / I²C 1 | GPIO 21 SDA, GPIO 22 SCL |
| ESP32-CAM por ESP-NOW | Sin GPIO de señal |
| ESP32-CAM por UART alternativo | CAM TX → WROOM GPIO 16 RX. CAM RX ← WROOM GPIO 17 TX opcional. GND común |

Cada AS5600 (0x36) va en su bus, con pull-ups a 3,3 V y tierra común. En el WROOM no hace falta multiplexor. Mantener el retorno UART desconectado al programar la CAM. Este pinout es la propuesta de integración; el firmware actual del WROOM solo implementa el primer NEMA. Faltan la adaptación de dos buses al WROOM, la integración con el detector real de la cámara y la prueba del conjunto.

Para cada A4988 alimentar VDD a 3,3 V, unir las tierras, mantener RESET/SLEEP en alto y conectar cada bobina a su par de salidas. VMOT va a la fuente del motor, con condensador cerca del driver. Dejar MS1–MS3 libres para paso completo. EN a GND mantiene el motor energizado. Ajustar corriente y cablear siempre con ambas fuentes apagadas; nunca desconectar bobinas con el driver alimentado.

Para el L298N usar IN1 a 3,3 V e IN2 a GND, la bomba entre OUT1 y OUT2 y la fuente de potencia correspondiente. Colocar 10 kΩ de ENA a GND. El tiempo definitivo de llenado y la secuencia neumática quedan pendientes de la prueba física.
