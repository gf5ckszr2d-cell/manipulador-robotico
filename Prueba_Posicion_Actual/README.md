# Ultimo ensayo manual entregado

Compilado con Arduino-ESP32 3.3.12. El usuario reporto funcional la prueba
previa; verificar esta version en el montaje antes de extrapolar resultados.
No es un firmware integrado ni un controlador de vasos.

Arranca con la lectura absoluta real de cada encoder, sin asignar 170 y
sin movimiento automatico. La posicion acumula cambios (puede salir de
0..360); absoluto muestra la lectura de una vuelta.

Eje1 STEP25 DIR26 sensor21/22; eje2 STEP32 DIR33 sensor13/14.
Monitor115200 con Nueva linea. D/I eje1; R/L eje2; unos10 grados por orden.
POS/E muestra; PARO/S detiene pasos; INV1/INV2 invierte teclas;
Z1/Z2 recupera referencia real si se pierde lectura, sin ordenar movimiento.

Sin limites angulares. Requiere espacio libre para cada orden y corte
fisico de potencia accesible. PARO no corta corriente con ENABLE a GND.
Se mantienen paradas basicas por sensor, salto de lectura, falta de avance,
tiempo/pulsos maximos y retraso. No detecta todos los choques ni permite
asumir vueltas mecanicas completas. No usa camara, WiFi, bomba ni LQR.

Leer docs/CONTINUAR_CON_CODEX.md antes de la integracion siguiente.
