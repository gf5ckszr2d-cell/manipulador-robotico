# Simulaciones recibidas con el ZIP

Modelos y comparaciones en Python, conservados para estudio. No son datos
medidos del robot. Masas, inercia, friccion, reduccion 4:1, longitudes
180/160 mm y perturbaciones son supuestos del material recibido; verificar
contra el montaje antes de usarlos como evidencia de diseno.

Instalar requirements.txt en un entorno virtual. Ejecutar desde esta carpeta,
por ejemplo `python lqr_banco.py`. Los scripts rtb requieren opcionalmente
roboticstoolbox-python. No hacen falta para operar camara o firmware.

`lqr.py` estudia un controlador continuo de par sobre una planta dinamica;
el firmware con A4988 recibe pasos y no controla par de esa forma.
`lqr_banco.py` estudia el modelo cinematico de banco: tampoco demuestra
que el montaje cumpla sus supuestos. No atribuir sus errores/tiempos al
hardware sin un ensayo real. Ver docs/CONTROL_Y_VALIDACION.md.
