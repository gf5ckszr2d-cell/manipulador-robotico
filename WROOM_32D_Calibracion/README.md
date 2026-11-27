# Calibración del WROOM-32D por monitor serie

Abrir esta carpeta en VS Code con PlatformIO y seleccionar el entorno
`wroom32d_calibracion`. Cargar por el puerto del WROOM (COM5 en la PC de
pruebas). Si la carga automática falla, mantener BOOT, pulsar y soltar EN,
soltar BOOT e iniciar la carga de nuevo. Abrir el monitor a 115200 baudios.
Enviar cada orden con Enter. Usar punto decimal en los ángulos.

Conexiones definidas en el [README principal](../README.md#conexionado-previsto-para-el-wroom-32d).
Eje 1: STEP/DIR 25/26 y SDA/SCL 13/14.
Eje 2: STEP/DIR 32/33 y SDA/SCL 21/22. Los dos AS5600 van directos, cada uno a su bus.
El programa deja GPIO 27 en bajo para mantener apagada la bomba.

## Calibrar un eje

1. Con la potencia de los motores apagada, enviar `POS` y mover a mano cada
   articulación si el mecanismo lo permite. Verificar que cambie el encoder
   correspondiente y que no haya mensajes de I²C o de imán.
2. Colocar el eje 1 en la pose de referencia y enviar `CERO 1`. Elegir un
   cero dentro del recorrido para evitar que el ángulo relativo cruce ±180°.
3. Guardar cada extremo dejando holgura física. Por ejemplo, `MIN 1 -25`
   y `MAX 1 30` son solo ejemplos en grados relativos. También se puede
   llevar el eje a un extremo admisible y escribir `MIN 1` o `MAX 1`
   sin un número adicional para capturar el ángulo medido.
4. Con el eje libre para moverse y la potencia encendida, enviar
   `PULSO 1 +` para dar un solo paso de prueba. Si no se detecta, confirmar
   la transmisión y el imán antes de repetir. Aplicar el `SIGNO 1 +` o
   `SIGNO 1 -` que informe el monitor. Este pulso de calibración se hace
   con el eje desarmado y sin protección de límites.
5. Situar el eje dentro de su rango y enviar `ARMAR 1`. Probar `D` e `I`.
   Enviar `GUARDAR 1` para guardar la calibración del eje en memoria.
6. Repetir con el eje 2 y probar `R` y `L`. Para desarmar ambos, enviar
   `PARO`. Al encender la placa se recuperan límites guardados y los ejes
   siempre quedan desarmados.

Cada orden manual emite hasta tres pulsos y compara la lectura antes y
después de cada uno. Los límites se aplican con un margen de 3° del lado
al que se mueve. Confirmar que el máximo avance real por pulso es menor
que ese margen. El firmware usa límites por eje y no calcula colisiones
entre eslabones. PARO impide nuevos movimientos. Con EN conectado a GND
los drivers siguen energizados y conservan el par de retención.

## Prueba LQR de banco

Después de verificar los dos encoders y los límites, probar un eje cada vez.

1. Obtener el avance de la articulación por pulso: 360 dividido por los
   pasos por vuelta del motor, los micropasos y la reducción motor:articulación.
   Confirmarlo con el encoder. Por ejemplo, un motor de 200 pasos con relación
   4:1 y paso completo da 0,45 grados por pulso. Ese valor no identifica
   tu montaje.
2. Enviar `PASO 1 0.45` con el valor real. Repetir para el eje 2. El valor se
   introduce después de cada reinicio; GUARDAR conserva el cero, sentido y límites.
3. Enviar `POS`, luego `ARMAR 1` y por último `GO 1 5` si 5 grados es un
   objetivo cercano y queda dentro de tus límites. GO usa grados absolutos
   respecto al cero calibrado y permite hasta 15 grados por orden.
4. Verificar la posición final con POS. PARO cancela una orden y desarma
   los dos ejes. Con EN a GND, el controlador mantiene las bobinas energizadas.
5. Repetir con `ARMAR 2` y `GO 2 <ángulo>` cuando el eje 1 haya terminado.

`disenar_lqr.m` reproduce las ganancias con Control System Toolbox. El
modelo es cinemático por eje y usa aceleración como entrada. En la placa,
la velocidad se estima con el AS5600, el mando se limita y se convierte
en pulsos STEP/DIR. Las ganancias son de banco. Falta verificar seguimiento,
rango y colisiones en el robot, y ajustar el control si hay holgura,
pérdida de pasos o comportamiento distinto bajo carga. Esta versión
mantiene la bomba apagada y no integra la cámara ni el eje neumático.

Desde PlatformIO CLI, si el puerto de la máquina es COM5:

    pio run -e wroom32d_calibracion
    pio run -e wroom32d_calibracion -t upload --upload-port COM5
    pio device monitor --port COM5 --baud 115200
