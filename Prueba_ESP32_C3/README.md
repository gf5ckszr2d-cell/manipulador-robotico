# SCARA de prueba

## Plataforma y cableado

| Señal | GPIO C3 |
|---|---:|
| Motor 1 STEP / DIR | 0 / 1 |
| Motor 2 STEP / DIR | 4 / 5 |
| Bomba, ENA del L298N sin jumper | 6 |
| TCA9548A SDA / SCL | 3 / 7 |

El TCA9548A usa 0x70 (A0/A1/A2 a GND). Conectar los dos AS5600 (0x36) por separado a los pares SD0/SC0 y SD1/SC1. Alimentar los módulos compatibles con 3,3 V según su pinout, compartir GND y verificar pull-ups a 3,3 V en cada segmento. Usar un imán diametral centrado en cada articulación. Para la bomba usar resistencia de 10 kΩ de ENA a GND y confirmar alimentación, diodos del módulo y polaridad. No están implementados los finales de carrera ni la válvula neumática.

## Compilar y usar

En PlatformIO, elegir el entorno y pulsar Upload con el monitor cerrado, o ejecutar uno de estos comandos en PowerShell desde esta carpeta:

    pio run -e lazo_abierto -t upload --upload-port COM4
    pio run -e lazo_cerrado -t upload --upload-port COM4

Monitor a 115200. D/I: motor 1. R/L: motor 2. El lazo abierto aplica 17 pulsos con rampa. El cerrado mide el giro relativo y usa corrección proporcional limitada al objetivo, con un presupuesto máximo de 21 pulsos. Si falta un encoder, la lectura falla, el imán está fuera de rango o el eje no llega, informa un error. Verificar el signo de cada encoder al montar: si R o D reduce la lectura del sensor, ajustar signoEncoder a -1 para ese eje. Cambiar REDUCCION y PASOS_POR_VUELTA según el montaje. Con los valores de banco (200 pasos/vuelta, paso completo, 1:1) son aproximadamente 30,6°; no asumir ese ángulo en un eje con reductor. Mantener despejado el recorrido de prueba.

Posicionar la boquilla manualmente con los comandos y enviar A para armar un único disparo durante 15 s. B dispara una prueba local de 500 ms si está armada. P cancela y apaga. Mover un eje desarma la bomba. En cerrado se guardan y vuelven a verificar los dos ángulos al disparar. En abierto la confirmación es manual. El tiempo es de banco, no una dosis calibrada.

## Cámara

Abrir CAM_Prueba/CAM_Prueba.ino y poner en MAC_C3 la MAC Wi-Fi que imprime el monitor de la C3 al reiniciar. Ambos usan ESP-NOW por canal 6, sin router. El ejemplo usa V en su propio monitor para simular una detección y mandar un aviso de vaso a la C3. Compilar para la placa CAM real (cam_prueba corresponde a AI Thinker ESP32-CAM). El ejemplo sirve para probar el enlace; no reemplaza el detector. En el código existente integrar iniciarEnlaceSCARA() y avisarVaso(). Llamar avisarVaso una vez por vaso nuevo; su retorno indica aceptación del envío local, no llenado. Si el detector ya usa Wi-Fi con un router, ambas placas deben compartir el canal del router y hay que adaptar la inicialización, sin forzar un canal incompatible. La prueba recibe el aviso sin autenticar mientras el operador tiene el sistema armado; para funcionamiento desatendido configurar pares autenticados y confirmar posición/vaso antes de cada dosis.

## Modelo

modelo_scara.m calcula cinemática directa, matriz de inercia acoplada, Coriolis, fricción viscosa y linealización en reposo para los dos ejes horizontales. Usar p.m = [0.40 0.11] kg únicamente si 510 g y 110 g se midieron con el mismo criterio de montaje. Medir p.L, p.r, p.J desde CAD y masas verificadas, e identificar p.B con datos del banco. La entrada del modelo dinámico es par articular, no frecuencia STEP. Para ajustar LQR al A4988, registrar pasos/segundo y ángulo/tiempo para identificar un modelo de mando de velocidad a ángulo y validar sus ganancias con distintas posturas. El eje neumático vertical se modela y prueba aparte.
