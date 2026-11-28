# Continuar en la PC que tiene fisicamente el robot

## Mensaje para pegar en Codex despues de clonar

> Lee AGENTS.md y docs/ESTADO_REAL.md, CONEXIONES.md, CONTROL_Y_VALIDACION.md
> y esta guia. Tengo el robot fisico: electronica conectada y mecanica
> funcionales, pero falta delimitar area, calibrar y desarrollar el control
> integrado. El commit anterior es informacion y avances para continuar,
> no un firmware final. Ayudame a revisar entorno/puertos, descargar lo
> necesario, medir y programar por etapas. Eje1 STEP25 DIR26 encoder21/22;
> eje2 STEP32 DIR33 encoder13/14. Primero sin 12V y bomba desconectada.
> Quiero pasos como mando, encoders como realimentacion y camara para ubicar
> vasos. No supongas dimensiones, limites ni compensaciones. Conserva mis
> calibraciones locales y registra lo que se pruebe de verdad.

## 1. Clonar y descargar herramientas

```powershell
git clone https://github.com/gf5ckszr2d-cell/manipulador-robotico.git
cd manipulador-robotico
```

Repositorio privado: usar una cuenta autorizada; no poner tokens en archivos.

| Descarga oficial | Uso |
|---|---|
| [Git Windows](https://git-scm.com/downloads/win) | Clonar y guardar avances |
| [Arduino IDE](https://support.arduino.cc/hc/en-us/articles/360019833020-Download-and-install-Arduino-IDE) | Programar pruebas .ino |
| [Core ESP32 de Espressif](https://docs.espressif.com/projects/arduino-esp32/en/latest/installing.html) | Seleccion de placa y compilacion |
| [Silicon Labs CP210x VCP](https://www.silabs.com/software-and-tools/usb-to-uart-bridge-vcp-drivers) | Puerto del WROOM con CP2102 |
| [Python Windows](https://www.python.org/downloads/windows/) | Aplicacion de vision |
| [PlatformIO para VS Code](https://platformio.org/install/ide?install=vscode) | Proyectos con platformio.ini |

En Arduino instalar **esp32 by Espressif Systems**, seleccionar **ESP32 Dev
Module** para WROOM. Las pruebas anteriores se compilaron con core 3.3.12.
Cada PC tiene puertos distintos: no asumir COM4/COM5. Identificar WROOM y
camara conectando uno por vez. Cable USB debe transmitir datos.

CP210x viene en ZIP: extraer y actualizar controlador con Administrador de
dispositivos, o instalar silabser.inf como administrador. Si la camara usa
otro puente, identificar modelo y descargar su driver del fabricante.
Codigo 28 significa controlador faltante. No descargar drivers aleatorios.

Para firmwares WROOM originales usar PlatformIO abriendo la subcarpeta
correcta: `WROOM_32D_Calibracion` o `WROOM_32D_DrinkBot`. Cada una tiene su
entorno; las pruebas .ino pueden abrirse directamente en Arduino IDE.
La compilacion no prueba el comportamiento fisico.

## 2. Lecturas y mapeo, sin 12 V

Fuente de motores apagada y bomba desconectada. Cargar
`Prueba_Dos_Encoders/Prueba_Dos_Encoders.ino`. Monitor a 115200. Esta prueba
diagnostica llama eje1 al sensor21/22 y eje2 al sensor13/14.
Verificar ambos con iman OK y cambiando el sensor de la articulacion
correcta. Mover a mano solo si es posible sin forzar el mecanismo.

`Prueba_Posicion_Actual` es el ultimo ensayo de movimiento: arranca con
angulo real, D/I eje1, R/L eje2, unos 10 grados, PARO. No tiene limites
angulares. No usar para operar vasos ni probar cerca de topes.
`Prueba_Libre_170`, `Control_Dos_Ejes_10` y `Prueba_Un_Motor` se conservan
como historial de pruebas con otras referencias/alcances.

## 3. Medir y definir la zona

Completar una copia de `mediciones.example.json` con quien tiene el robot.
No hay limites finales guardados en Git para esta geometria.

- Medir hombro-codo, codo-punto de servicio y offset de boquilla.
- Identificar pasos/vuelta, micropasos, reduccion y ubicacion del encoder.
  Formula: grados de articulacion/pulso = 360/(pasos_vuelta*micropasos*reduccion).
- Definir cero geometrico, sentido del encoder vs articulacion, signo de
  DIR, min/max seguros. No confundir angulo absoluto AS5600 con relativo.
- Registrar poligono permitido, tablero/base/camara como obstaculos,
  holgura, mangueras/cables y altura del efector.
- Comprobar rutas completas, no solo destinos alcanzables. Limites por eje
  no garantizan ausencia de colision entre eslabones o con el tablero.

Los 180/160 mm, reduccion 4:1 y 0.45 grados/pulso del ZIP son EJEMPLOS.
Las lecturas exploratorias 90/160 y offset170 no son limites confirmados.

## 4. Adaptar y calibrar antes de integrar

**El codigo original de calibracion y vasos usa sensores invertidos respecto
al montaje actual.** Cambiar el mapeo y verificarlo antes de energizar.
Ambos usan struct Ajustes y memoria scara-v1: no reutilizar calibraciones
viejas a ciegas despues de cambiar la asociacion. Recalibrar/versionar.

En calibracion, monitor 115200 con Nueva linea. Comandos existentes:
`POS`, `CERO n`, `MIN n [valor]`, `MAX n [valor]`, `SIGNO n +|-`,
`PULSO n +|-`, `PASO n valor`, `ARMAR n`, `GUARDAR n`, `PARO`.
Leer su README y el codigo antes de usarlos.

Primero cero y limites con fuente apagada cuando sea posible. Verificar
signo con un solo pulso lejos de topes y potencia habilitada:
**PULSO es una excepcion de calibracion sin limites**. Introducir avance
real por pulso, probar corto, guardar y registrar. No mover hasta un tope
para "ver donde se para". ENABLE a GND mantiene corriente despues de PARO.

## 5. Camara y vision

Si la camara ya transmite, conservar ese firmware y comprobar compatibilidad
antes de reprogramarla. El .ino del ZIP esta incompleto; si hace falta
reconstruirlo, usar el ejemplo CameraWebServer completo del core Espressif
(Archivo > Ejemplos > ESP32 > Camera), seleccionar el modelo fisico correcto
en board_config.h y trasladar ajustes de imagen/mDNS del archivo recibido.
No asumir AI Thinker sin identificar la placa. Verificar fuente/PSRAM y
adaptador antes de puentear IO0 o conectar UART.

La ruta propuesta usa LAN: camara -> imagen a PC -> HTTP de PC a WROOM.
No requiere cable de datos CAM-WROOM. ESP32 suele necesitar 2.4 GHz; PC
debe tener acceso al mismo LAN, sin aislamiento de clientes. Usar IP manual
si drinkbot-cam.local no resuelve. Identificar IP de cada placa por monitor.

Preparar Python (se recomienda 3.11/3.12 para compatibilidad de dependencias):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r Vision_PC/requirements.txt
.\.venv\Scripts\python.exe Vision_PC/drinkbot_vision.py
```

Usar version realmente instalada si no es 3.12. El .bat original usa
pythonw del sistema; si se usa .venv, preferir el comando explicito anterior.
No mezclar opencv-python y opencv-contrib-python: ArUco usa contrib.

Conservar `calibracion_camara.npz`, `mesa_calibracion.json` y fotos `calib/`
de la PC que ya se uso. No vienen garantizados en el repositorio. Cambiar
lente/resolucion/posicion puede invalidar calibracion. Medir error en puntos
independientes antes de enviar coordenadas al robot.

Vision espera bases con ArUco **DICT_4X4_50**, no cualquier vaso:
VASO1 IDs10/11; VASO2 IDs12/13; marcadores40mm y centros +/-75mm del centro
de vaso. El PDF de bases mencionado por el programa NO venia en el ZIP;
obtener las bases originales o recrearlas respetando orientacion y escala
que usa `esquinas_locales`. El tablero de lente 9x6 incluido es OTRO objeto.

Origen XY en hombro: X hacia frente, Y izquierda del robot. El codigo
vision tambien supone L1/L2=180/160: ajustar a medidas reales en ambos lados.
Una homografia del plano de bases no sirve automaticamente para una
boquilla a distinta altura: corregir paralaje/geometria si se la sigue.

## 6. Terminar control, bomba y ciclo

Revisar los pendientes de ESTADO_REAL antes de cargar el prototipo de vasos.
Elegir/implementar controlador con el robot presente y registrar pruebas.
Los archivos recibidos no resuelven por si solos esos pendientes.

Orden sugerido: un eje y objetivo corto -> ambos ejes/ruta libre -> vision
y coordenadas verificadas -> posicionamiento sobre base con bomba
fisicamente desconectada -> bomba aparte -> ciclo completo.

El firmware recibido aun activa brevemente bomba con ms=0: corregir antes
de usarlo como ensayo seco. Su GUI inicia dosis en 3s, no en cero. Verificar
jumper ENA, fuente, polaridad, caudal y goteo. No hay sensor de nivel/flujo
ni confirmacion continua de vaso presente. PIN_VALVULA=-1 omite carro.

La API tiene /estado, /jog, /ir, /servir, /bomba, /parar y /armar. Acciones
por GET sin autenticacion: solo LAN de banco, no exponer a Internet y no
abrir enlaces de movimiento durante una inspeccion de solo lectura.
Confiar en /parar no sustituye un corte fisico de potencia accesible.

Confirmar si el objetivo es servir sobre vaso o agarrarlo: el repositorio
no documenta pinza ni secuencia de agarre. Dejar cada validacion fechada.
