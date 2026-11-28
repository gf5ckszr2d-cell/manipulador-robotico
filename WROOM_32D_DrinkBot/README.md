# Prototipo de vasos recibido por ZIP

Se conserva el codigo recibido para que la amiga continue la implementacion.
**No es un controlador final ni validado sobre el robot.** Leer primero
[el traspaso](../docs/CONTINUAR_CON_CODEX.md) y [estado real](../docs/ESTADO_REAL.md).

El codigo todavia asocia eje1 con encoder13/14 y eje2 con21/22: es lo
contrario al montaje actual confirmado. Adaptar antes de cargar/mover.
Longitudes180/160 mm, reduccion4:1, 0.45 grados/pulso y limites no estan
confirmados. Usa memoria scara-v1 del firmware de calibracion original;
recalibrar/versionar al corregir el mapeo.

Abrir esta carpeta en PlatformIO, entorno wroom32d_drinkbot. Configuracion
WiFi y parametros arriba de src/main.cpp. No subir credenciales reales.
No se cambia la ley de control en este commit informativo.

Funciones propuestas por el archivo: cinematica inversa, perfil quintico,
LQR de banco por eje, HTTP y secuencia de bomba/carro. Falta validar y
corregir puntos de ESTADO_REAL, en especial armado, sensor/sentido/tiempos,
zona/colisiones y ensayo de bomba con ms=0. El tiempo0 aun activa salida
brevemente y el control usa velocidad comandada. PIN_VALVULA=-1 omite carro.

La API recibida usa /estado, /jog, /ir, /servir, /bomba, /carro, /parar,
/armar. No ejecutar acciones HTTP como si fueran documentos de consulta.
Parar pulsos no corta corriente de drivers con ENABLE a GND.
No hay agarre documentado, servo visual ni deteccion continua de vaso.
