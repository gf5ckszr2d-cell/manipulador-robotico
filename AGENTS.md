# Contexto para continuar con Codex

Leer primero `docs/ESTADO_REAL.md`, `docs/CONEXIONES.md`,
`docs/CONTINUAR_CON_CODEX.md` y `docs/CONTROL_Y_VALIDACION.md`.

## Encargo del propietario

Este commit es un TRASPASO DE INFORMACION y avances para la amiga que tiene
fisicamente el robot. Ella continuara la implementacion con su Codex.
No interpretar la presencia de codigo como control final ya desarrollado.
El propietario aclaro: electronica conectada y mecanica funcional; falta
delimitar area, calibrar y desarrollar/validar el control integrado.

## Conexiones actuales que deben respetarse

- Eje 1: STEP25 / DIR26; encoder SDA21 / SCL22 (`Wire1`).
- Eje 2: STEP32 / DIR33; encoder SDA13 / SCL14 (`Wire`).
- AS5600 0x36 en dos buses, 3.3 V y GND; DIR del sensor a GND.
- ENABLE A4988 a GND: PARO software no corta corriente.
- Bomba prevista L298N ENA27; verificar en el montaje antes de activar.
- Ruta propuesta de camara: WiFi -> PC -> HTTP a WROOM, sin UART obligatorio.

IMPORTANTE: el firmware de calibracion original y el prototipo de vasos
recibido por ZIP siguen con el mapeo ANTIGUO (sensor 13/14 para eje1).
No se modifico su control en este traspaso, por pedido del propietario.
Adaptarlos antes de mover. `Prueba_Posicion_Actual` y la prueba diagnostica
actualizada usan la asociacion fisica correcta.

## Como trabajar al recibir el montaje

1. Inspeccionar entorno, archivos y puertos antes de preguntar lo que ya
   este disponible. COM4 fue el puerto de esta PC, no un dato universal.
2. Primeras lecturas con fuente 12 V apagada y bomba desconectada.
3. Medir lo pendiente en `docs/mediciones.example.json`, no inventar datos.
4. El usuario no confirmo una geometria de limites: 90/160 eran lecturas
   exploratorias; 170 era una referencia temporal luego descartada. No
   incorporarlos automaticamente como limites u objetivo inicial.
5. La prueba actual arranca con el angulo real, sin homing ni movimiento.
   Las pruebas sin limites NO son firmware de operacion de vasos.
6. La calibracion original usa memoria scara-v1, cuya asociacion de sensores
   corresponde al esquema antiguo. Corregir el mapeo y recalibrar o versionar
   memoria antes de reutilizar ceros/signos/limites. No asumir validez.
7. Conservar calibraciones locales de lente/mesa y fotos antes de cambios.
   No subir claves WiFi ni tokens. No copiar calibracion de otra geometria.
8. Separar etapas: lectura -> un pulso -> posicion por eje -> zona/recorrido ->
   dos ejes -> vision -> ciclo sin bomba -> bomba -> validacion completa.
9. Documentar cambios, unidades y pruebas reales. Compilacion, simulacion y
   validacion fisica son evidencias distintas.

## Control y objetivo

La idea del propietario es combinar pasos, encoders y camara. Pasos son
mando, NO un tercer sensor de posicion. AS5600 mide angulo; camara localiza
bases de vasos. Para servo visual falta medir tambien el efector/boquilla.
El control integrado debe elegirse, implementarse y validarse con el robot
presente. Los LQR/PID del repositorio son prototipos/modelos, no resultados
fisicos demostrados ni una obligacion de elegir ese controlador.

Confirmar con la operadora si "recoger el vaso" significa posicionar/servir
o agarrarlo fisicamente: no hay pinza/actuador de agarre documentado.
Para el curso, describir el control realmente usado y sus mediciones; no
atribuir al hardware resultados simulados ni controles no implementados.
