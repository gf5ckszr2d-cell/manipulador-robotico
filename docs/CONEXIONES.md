# Conexiones y asignacion actual

Prioridad sobre esquemas viejos: la correccion del usuario asigna el sensor
21/22 al motor 25/26. Verificar moviendo UN eje a mano, sin fuente de motor,
si el mecanismo permite moverlo sin forzar.

| Funcion | WROOM | Estado |
|---|---|---|
| Eje 1 A4988 STEP / DIR | 25 / 26 | Confirmado por usuario |
| Eje 1 AS5600 SDA / SCL | 21 / 22 (`Wire1`) | Confirmado, corrige tabla anterior |
| Eje 2 A4988 STEP / DIR | 32 / 33 | Cableado declarado |
| Eje 2 AS5600 SDA / SCL | 13 / 14 (`Wire`) | Confirmado, corrige tabla anterior |
| Bomba L298N ENA | 27 | Esquema previsto; verificar antes de energizar |
| Finales de carrera | 18 / 19 en esquema antiguo | Sin verificar; no implementados |
| Valvula neumatica | Sin pin confirmado (`-1`) | No implementada fisicamente |

## Cada A4988

| Pin del driver | Conexion |
|---|---|
| VDD / GND logico | 3.3 V / GND comun |
| RESET / SLEEP | Ambos a 3.3 V |
| ENABLE | GND (siempre habilitado fisicamente) |
| MS1 / MS2 / MS3 | Libres segun esquema: paso completo; inspeccionar montaje |
| VMOT / GND potencia | Fuente externa nominal 12 V / negativo comun |
| 1A-1B | Una bobina del motor, identificar el par |
| 2A-2B | La otra bobina |

No alimentar motores desde USB ni 3.3 V. Ajustar limite de corriente a motor
y resistencia de sensado del modulo real. Condensador electrolitico de al
menos 47 uF junto a VMOT/GND con tension nominal adecuada. Apagar potencia
antes de cambiar bobinas. `PARO` solo suspende pulsos, no elimina corriente.
[Referencia del fabricante del carrier](https://www.pololu.com/product/1182).

## Cada AS5600

VCC a 3.3 V, GND comun, DIR a GND; OUT/PGO libres. Ambos son 0x36, por eso
se usan DOS buses, sin unir SDA/SCL entre ellos. Pull-ups a 3.3 V (no 5 V).
Iman diametral centrado, campo en rango. Lectura no valida bloquea movimiento.
`detectado=1, debil=1` significa campo insuficiente, no angulo valido.

## Bomba y L298N

Esquema recibido: ENA 27 con jumper ENA retirado y pull-down 10 kohm a GND;
IN1 3.3 V, IN2 GND; OUT1/OUT2 bomba; VS fuente de bomba y GND comun.
Confirmar tension/corriente y funcionamiento del regulador/jumper 5V_EN de
ESE modulo. No unir por suposicion el borne 5 V del L298N al WROOM.
Prueba inicial de robot con bomba desconectada. No se ha medido caudal ni
tiempo de llenado. [Datasheet L298](https://www.st.com/resource/en/datasheet/cd00000240.pdf).

## Camara y PC

La ruta integrada usa WiFi local: camara -> imagen en PC -> coordenadas por
HTTP al WROOM. No necesita cable de datos entre camara y WROOM ni ESP-NOW.
Ambas placas tienen alimentacion propia adecuada; no alimentar la camara
desde el pin 3.3 V del WROOM. Confirmar modelo y placa adaptadora/programador.
El modelo exacto de camara NO esta confirmado. El .ino recibido necesita
archivos del ejemplo oficial completo antes de compilarse. Puertos USB de
la camara y del WROOM pueden coexistir; identificar
cual es cual antes de cargar. No intercambiar RX/TX de programadores sin verificar
su nivel logico. La camara normalmente trabaja en WiFi 2.4 GHz; la PC necesita
acceso a la misma red local sin aislamiento entre clientes.
