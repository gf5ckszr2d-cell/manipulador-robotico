"""Tabla IX: PD articular vs LQR (y par calculado como referencia)."""
import numpy as np
from modelo import *
from lqr import K as K_LQR

qA, qB = np.radians([20, 75]), np.radians([65, 35])
T, TF = 1.6, 2.4
MA = M(qA, MP_CTRL); w, z = 8.0, 1.0
KP_PD, KD_PD = np.diag(MA)*w**2, np.diag(MA)*2*z*w
KP, KD = w**2, 2*z*w

def simular(ley, pulso, Ts=1e-3, medir=None):
    x = np.concatenate([qA, [0, 0]]); E, tau_pk, hist = [], np.zeros(2), []
    n = int(round(TF/Ts))
    for k in range(n + 1):
        t = k*Ts
        qr, qdr, qddr = quintic(qA, qB, T, t)
        E.append(np.linalg.norm(fk(qr) - fk(x[:2]))*1e3)
        q_m, qd_m = (x[:2], x[2:]) if medir is None else medir(x, t)
        e, ed = qr - q_m, qdr - qd_m
        if ley == 'PD':
            tau = KP_PD*e + KD_PD*ed
        elif ley == 'LQR':
            tau = K_LQR @ np.concatenate([e, ed])          # u = -K (x - x_r)
        else:
            v = qddr + KD*ed + KP*e
            tau = M(q_m, MP_CTRL) @ v + Cqd(q_m, qd_m, MP_CTRL) + P['B']*qd_m
        tau = np.clip(tau, -P['tau_max'], P['tau_max'])
        tau_pk = np.maximum(tau_pk, np.abs(tau))
        hist.append((t, *x[:2], *qr, *tau, E[-1]))
        if k == n: break
        td = np.array([0.12, -0.06]) if (pulso and 0.8 <= t < 1.1 - 1e-12) else np.zeros(2)
        x = rk4(x, tau + td, Ts)
    E = np.array(E)
    return dict(rms=np.sqrt(np.mean(E**2)), max=E.max(), fin=E[-1], tau=tau_pk, hist=np.array(hist))

if __name__ == '__main__':
    print(f'M(A) = {MA[0,0]:.6f} {MA[0,1]:.6f} {MA[1,1]:.6f}; KpPD={KP_PD}, KdPD={KD_PD}')
    for pulso in (False, True):
        for ley in ('PD', 'LQR', 'PC'):
            r = simular(ley, pulso)
            print(f"{'con' if pulso else 'sin'} pulso {ley}: RMS {r['rms']:.3f}  max {r['max']:.3f}  final {r['fin']:.3f}  tau {r['tau'].round(3)}")
    for ley in ('PD', 'LQR'):
        print('Ts=0.5ms', ley, round(simular(ley, True, 5e-4)['rms'], 3))
