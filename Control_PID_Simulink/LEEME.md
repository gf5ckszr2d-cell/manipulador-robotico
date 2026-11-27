# DrinkBot: PID basico en MATLAB y Simulink R2024b

Abrir `DrinkBot_PID_Basico.slx` y pulsar **Run**. Abrir los Scope `Posicion_grados_1` y `Posicion_grados_2`: comparan objetivo y respuesta en grados. Tambien se puede ejecutar `abrir_pid_drinkbot.m`, que abre el modelo, simula y muestra la grafica guardada. Requiere MATLAB y Simulink; el SLX guarda sus parametros en su propio Model Workspace. El script creador usa Control System Toolbox para reajustar si esta disponible y, en su ausencia, reutiliza las ganancias ya comprobadas de `ganancias_PID.csv`.

Dos lazos independientes de posicion angular: referencia en grados -> conversion a radianes -> error -> PID -> par limitado -> planta -> posicion realimentada. La referencia virtual cambia de 0 a 20 grados (eje 1) y 15 grados (eje 2) a los 0.5 s. A los 8 s se aplica una carga opuesta constante para comprobar la correccion integral. Simulacion de 20 s.

La planta de cada articulacion es `G(s)=1/(J*s^2+B*s)`, desde par en la salida del reductor (N m) hasta posicion (rad). Se usa la diagonal de la matriz M de `../Calculo_Dinamica/resultados.json` para q2=0: J1=0.0215521273 y J2=0.00208594947 kg m2. Son estimaciones del CAD anterior con masas y parametros de impresion aproximados; no mediciones de la planta ni una actualizacion al montaje auditado del 30 de octubre.

Friccion viscosa B1=0.01, B2=0.002 N m s/rad y limites de par de salida +/-0.2 y +/-0.04 N m son supuestos didacticos editables. No constituyen datos del motor ni valores listos para cargar al robot. La reduccion 4:1 ya esta contemplada en el calculo mecanico de origen para las inercias modeladas; no se introduce otra ganancia 4 en esta planta de salida. Faltan la inercia de rotor medida y la dinamica electrica del accionamiento.

Los PID continuos tienen derivada filtrada, saturacion interna y anti-windup por clamping. Se ajustan con `pidtune` a un ancho de banda objetivo de 3 rad/s. Valores efectivos en `ganancias_PID.csv`. Implementacion de anti-windup: https://www.mathworks.com/help/simulink/slref/anti-windup-control-using-a-pid-controller.html

El modelo simplifica los ejes por separado y omite los terminos de acoplamiento (M12 no es cero), Coriolis, holguras, friccion seca, retardos, muestreo y sensores. La gravedad produce carga estructural pero no par gravitatorio sobre los ejes verticales ideales de este modelo horizontal. Base fija y sin piston. Los escalones son ensayos virtuales y no validan trayectorias ni limites de colision.

La vision suministrara posteriormente las referencias articulares, despues de calibracion e inversa cinematica. Aqui se reemplaza por escalones. La posicion realimentada es ideal en simulacion. Para cerrar este PID sobre motores paso a paso reales hay que definir sensores de posicion y accionamiento compatibles: una orden de par simulada no es una senal STEP/DIR.

Archivos: `respuesta_PID.png/.fig`, `diagrama_PID.png`, `ganancias_PID.csv`, `resultados_simulacion.mat` y `verificacion_PID.json`. Se comprueba respuesta nominal finita, error final menor de 0.2 grados, cumplimiento del limite de par y sensibilidad al cambiar la inercia a 0.5 y 1.5 veces su valor nominal. Esas pruebas solo validan la simulacion aproximada. Para reconstruir: ejecutar `crear_pid_drinkbot.m`.

Siguiente etapa experimental: medir angulo y tiempo, caracterizar friccion/retardo y respuesta con cargas conocidas, revisar el acoplamiento, reemplazar J/B y reajustar las ganancias. El modelo queda como punto de partida funcional para ese trabajo.
