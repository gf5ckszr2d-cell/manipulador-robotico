# Idea de control y como convertirla en una implementacion

Esto es una propuesta para la siguiente persona que tenga el robot.
No afirma que ya exista control integrado validado.

## Tres fuentes con responsabilidades distintas

- **Pasos:** son el mando STEP/DIR. Contarlos permite predecir movimiento,
  pero no detecta por si solo perdida de pasos ni holgura. No es un sensor.
- **Encoder:** mide el angulo. Compararlo con la orden permite verificar
  avance y corregir posicion; necesita cero, signo y relacion mecanica.
- **Camara:** ubica vasos/bases. Para corregir el efector tambien debe verlo,
  con una marca identificable y geometria/altura calibradas.

Ruta inicial razonable: detectar destino -> validar zona/ruta -> cinematica
inversa -> trayectoria limitada -> control de ejes con AS5600 -> pulsos.
Eso es referencia visual y realimentacion articular. No es servo visual
mientras no se mida y corrija tambien la posicion del efector en imagen.

Elegir el control despues de medir el montaje. Puede iniciarse con una
ley de posicion sencilla y velocidades/aceleraciones limitadas. Los
LQR/PID incluidos son material de referencia, no una eleccion validada.
El prototipo LQR de vasos usa velocidad comandada, mientras la calibracion
estima velocidad del encoder: analizar esa diferencia antes de reutilizarlo.
LQR continuo de par en Python no equivale a control de un A4988 por pasos.

## Etapas y evidencias

| Etapa | Medir / comprobar |
|---|---|
| Sensores | Eje correcto, campo magnetico, ausencia de saltos/perdidas |
| Pulsos | Sentido, grados reales/pulso, micropasos/reduccion |
| Posicion por eje | Error final, sobrepaso, tiempo y parada |
| Ida/vuelta | Repetibilidad, holgura y sesgo |
| Area de uso | Limites, obstaculos, cables, rutas y altura |
| Vision | Error mm en varios puntos independientes |
| Coordinacion XY | Destino vs posicion real del efector |
| Bomba | Volumen vs tiempo, goteo y ausencia de vaso |
| Ciclo | Repeticiones y respuesta a fallos controlados |

Registrar objetivo, angulo, tiempo, pasos ordenados, error y condiciones
del ensayo. Las tolerancias dependen de vaso/boquilla/holguras y se deben
definir, no inventar. No corregir automaticamente discrepancias grandes
antes de diagnosticar topes, signo, iman, transmision o lectura.

## Compensacion y camara

Tabla multipunto requiere pares angulo real/encoder de una referencia
independiente. No calibrar el sensor contra si mismo. Si se usa camara,
calibrar primero su escala y plano y medir incertidumbre; separar ida y
vuelta para distinguir holgura de error repetible.

Servo visual final puede agregarse despues: detener, medir boquilla y vaso,
calcular error XY, corregir poco dentro de la zona, maximo de iteraciones
y timeout. Rechazar marca perdida o imagen vieja. No habilitar bomba hasta
confirmar llegada. Esta funcionalidad aun NO existe en los archivos recibidos.

## Presentacion del curso

Explicar el controlador realmente implementado, modelo, unidades, periodo,
saturaciones, pruebas y limites. Separar datos medidos de simulacion. No
atribuir al robot LQR/PID/fusion de sensores solo porque existan scripts;
un control sencillo demostrado es un resultado tecnico defendible.
