# Estado real del proyecto y avances

Traspaso del 27 de noviembre de 2026. El propietario pidio centralizar
informacion y archivos para que su amiga continue con Codex junto al robot;
no desarrollar aqui un controlador final.

## Situacion confirmada por el propietario

Electronica conectada y funcional, mecanica funcional. Falta delimitar el
area de uso, medir/calibrar y desarrollar/validar el control con todos los
elementos. No hay ciclo integrado camara-movimiento-bomba comprobado.

## Avances de esta conversacion

- Se clono el repositorio original. Windows reconocia CP2102 sin controlador
  (codigo 28); se instalo el controlador CP210x firmado y aparecio COM4 OK.
- Se prepararon pruebas de un motor, dos encoders y movimientos cortos.
  El usuario reporto funcional el codigo previo de movimiento.
- Inicialmente el AS5600 mostraba campo magnetico insuficiente. Despues el
  usuario indico que funciona. La captura de dos sensores mostro el primero
  OK y el segundo con campo debil: verificar ambos nuevamente en el montaje.
- Se aclaro la asociacion fisica: eje1 motor25/26 usa sensor21/22; eje2
  motor32/33 usa sensor13/14. Este dato prevalece sobre tablas antiguas.
- La ultima prueba entregada, `Prueba_Posicion_Actual`, inicia mostrando el
  angulo real y permite unos 10 grados por orden. Fue compilada con core
  esp32 3.3.12. No tiene limites angulares y no debe operar vasos.
- Se descartaron ceros artificiales de 170. Las lecturas 90/160 no se
  confirmaron como limites validos en un sistema de coordenadas definido.

## Archivos del ZIP de la amiga

Se recibieron `WROOM_32D_DrinkBot`, `Vision_PC` y `Simulacion_Python` desde
`manipulador-robotico_actualizado`. Se incorporan como material de referencia.
Se conservan los programas recibidos; NO se implementaron en este commit
las mejoras de control que necesita el montaje. Solo se sustituyeron las
credenciales de WiFi de la copia de camara por marcadores TU_WIFI/TU_CLAVE.

El firmware de vasos y el de calibracion original conservan el mapeo viejo.
Los readmes del traspaso explican el conflicto. Que un ZIP contenga LQR,
cinematica o interfaz HTTP no demuestra que funcione en el robot.

## Problemas identificados para la siguiente implementacion

1. Corregir mapeo en calibracion e integracion y validar memoria persistente.
2. Longitudes 180/160 mm y 0.45 grados/pulso (reduccion 4:1) son supuestos
   del codigo recibido, no mediciones confirmadas.
3. El prototipo de vasos usa velocidad comandada en el termino de velocidad
   del LQR, no una velocidad medida/estimada del encoder. Elegir control
   apropiado y validarlo, en vez de asumir que ese archivo lo resuelve.
4. Tiempo de bomba 0 en el firmware recibido aun activa brevemente la salida.
   La interfaz de PC inicia su campo de dosis en 3 segundos. Corregir ensayo
   seco antes de conectar bomba para pruebas de movimiento.
5. El prototipo puede armar desde memoria al inicio. Falta definir armado
   explicito, rechazo de parametros invalidos, supervision de tiempos,
   sentidos, sensores y recuperacion de fallos. No confiar en "se detiene solo".
6. La camara detecta bases ArUco, no verifica donde termino la boquilla.
   Falta servo visual si se decide usarlo y una referencia visible del efector.
7. `Vision_PC/CameraWebServer.ino` es una copia suelta: faltan board_config.h,
   camera_pins.h, camera_index.h y app_httpd.cpp del ejemplo correspondiente.
   No compila sola. Completar desde el ejemplo oficial para el core elegido,
   o conservar el firmware de camara ya funcional si es compatible.
8. Faltan poligono/obstaculos/rutas validos. Alcance geometrico y limites
   articulares no comprueban colisiones ni protegen mangueras/cables.
9. GPIO18/19 aparecieron como finales de carrera en un esquema; no hay
   confirmacion de cableado/polaridad ni soporte activo que deba suponerse.
   Valvula neumatica sin pin confirmado; agarre de vaso no documentado.

## Evidencia que falta obtener

Mediciones reales de dimensiones/transmision, signos/ceros/limites, zona,
camara/plano, error/repetibilidad por eje y XY, bomba/caudal/tiempos, y
pruebas de parada y ciclo completo. Registrar con fecha y condiciones.
No hay tabla de compensacion multipunto ni control integrado validado.
