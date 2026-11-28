"""Lazo cerrado con encoders magnéticos AS5600 (12 bits) a la salida de cada reductor.
Caso 1: efecto de la cuantización del AS5600 sobre PD y LQR (actuador de par).
Caso 2: motores paso a paso reales (A4988 a paso completo o 1/16): lazo abierto vs. lazo exterior de velocidad con AS5600
        ante una pérdida de pasos ilustrativa en el hombro."""
import numpy as np
from modelo import fk, quintic
from tabla_ix import simular, qA, qB, T, TF

Q_AS5600 = 2*np.pi/4096            # rad por cuenta (12 bits)
MU_BANCO = 1                       # A4988 del banco: MS1-MS3 sin conectar -> paso completo
def dth(mu): return np.radians(360/(200*mu*4))   # rad por pulso en la salida (N = 4)

def medidor_as5600(tau_f=0.010, Ts=1e-3):
    est = {'q': None, 'v': np.zeros(2)}
    a = np.exp(-Ts/tau_f)
    def medir(x, t):
        qm = np.round(x[:2]/Q_AS5600)*Q_AS5600
        if est['q'] is not None:
            est['v'] = a*est['v'] + (1 - a)*(qm - est['q'])/Ts
        est['q'] = qm
        return qm, est['v'].copy()
    return medir

def pasos(lazo, mu=MU_BANCO, Ts=1e-3, Ke=20.0, w_max=np.radians(105), perdida=np.radians([-1.0, 0.0]), t_perdida=0.9):
    """Modelo cinemático del eje por pasos: el eje sigue los pulsos emitidos salvo una
    pérdida súbita de posición (choque, tirón de manguera). f_max en pulsos/s."""
    q = qA.copy(); n_emit = np.zeros(2); acc = np.zeros(2); E = []; hist = []
    DTH_PASO = dth(mu); vmax = w_max          # 105 deg/s = 3750 pulsos/s con 1/16
    for k in range(int(round(TF/Ts)) + 1):
        t = k*Ts
        qr, qdr, _ = quintic(qA, qB, T, t)
        if abs(t - t_perdida) < Ts/2: q = q + perdida
        E.append(np.linalg.norm(fk(qr) - fk(q))*1e3)
        if lazo == 'abierto':
            objetivo = np.round((qr - qA)/DTH_PASO)            # ec. (25)
            dn = objetivo - n_emit
        else:
            qm = np.round(q/Q_AS5600)*Q_AS5600                 # lectura AS5600
            e = qr - qm
            e = np.where(np.abs(e) < 0.5*DTH_PASO, 0.0, e)      # banda muerta de medio paso: evita oscilar entre pasos
            v = np.clip(qdr + Ke*e, -vmax, vmax)               # lazo exterior de velocidad
            acc += v*Ts/DTH_PASO                               # acumulador de fase de pulsos
            dn = np.round(acc); acc -= dn
        n_emit += dn; q = q + dn*DTH_PASO
        hist.append((t, E[-1]))
    E = np.array(E)
    return dict(rms=np.sqrt(np.mean(E**2)), max=E.max(), fin=E[-1], hist=np.array(hist))

if __name__ == '__main__':
    print(f'Resolución AS5600: {np.degrees(Q_AS5600):.4f} deg/cuenta -> {Q_AS5600*0.34*1e3:.3f} mm a 340 mm')
    print('Caso 1 (sin pulso / con pulso), medición ideal vs AS5600:')
    for pulso in (False, True):
        for ley in ('PD', 'LQR'):
            a, b = simular(ley, pulso), simular(ley, pulso, medir=medidor_as5600())
            print(f"  {'con' if pulso else 'sin'} pulso {ley}: RMS {a['rms']:.3f} -> {b['rms']:.3f}  max {a['max']:.3f} -> {b['max']:.3f}  final {a['fin']:.3f} -> {b['fin']:.3f}")
    print('Caso 2, pasos con pérdida de 1 deg en el hombro a t = 0,9 s:')
    for mu in (1, 16):
        for lazo in ('abierto', 'cerrado'):
            r = pasos(lazo, mu)
            print(f'  1/{mu} {lazo}: RMS {r["rms"]:.3f}  max {r["max"]:.3f}  final {r["fin"]:.3f} mm')
        r0 = pasos('cerrado', mu, perdida=np.zeros(2))
        print(f'  1/{mu} cerrado sin pérdida: RMS {r0["rms"]:.3f} max {r0["max"]:.3f} final {r0["fin"]:.3f}')
