"""LQR discreto del banco (WROOM_32D_Calibracion/src/main.cpp y disenar_lqr.m).
Modelo por eje en grados: x = [angulo, velocidad], entrada aceleracion, Ts = 20 ms,
Q = diag(25, 4), R = 0.08 -> K = [16.1187, 8.5911]. El eje se simula como un motor paso a paso
que sigue los pulsos emitidos (salvo una perdida de pasos impuesta) y el AS5600 mide con 12 bits."""
import numpy as np
from scipy.linalg import solve_discrete_are
from modelo import fk, quintic

TS = 0.020
Ad = np.array([[1, TS], [0, 1.0]]); Bd = np.array([[TS**2/2], [TS]])
Qd, Rd = np.diag([25.0, 4.0]), np.array([[0.08]])
Pd = solve_discrete_are(Ad, Bd, Qd, Rd)
K_POS, K_VEL = np.linalg.solve(Rd + Bd.T @ Pd @ Bd, Bd.T @ Pd @ Ad).ravel()
Q_ENC = 360/4096

def paso(mu): return 360/(200*mu*4)

def go_firmware(objetivo=15.0, mu=1, perdida=-1.0, t_perdida=0.6, lazo='lqr', tf=8.0):
    """Orden GO de un eje tal como esta en el firmware (V_MAX 12 deg/s, A_MAX 50 deg/s^2,
    a lo sumo un pulso por ciclo, tolerancia max(0,3; 0,6 paso))."""
    d = paso(mu); q = 0.0; v = 0.0; mando = 0.0; fase = 0.0; ant = 0.0; hecho = False
    n_obj = round(objetivo/d); n = 0; hist = []
    for k in range(int(tf/0.001) + 1):
        t = k*0.001
        if abs(t - t_perdida) < 5e-4: q += perdida
        if k % 20 == 0:
            if lazo == 'abierto':
                if n < n_obj: q += d; n += 1
            elif not hecho:
                qm = round(q/Q_ENC)*Q_ENC
                v = 0.75*v + 0.25*(qm - ant)/TS; ant = qm
                e = objetivo - qm
                if abs(e) <= max(0.3, 0.6*d):
                    mando = fase = 0.0
                    if abs(v) < 1.0: hecho = True
                else:
                    a = np.clip(K_POS*e - K_VEL*v, -50, 50)
                    mando = np.clip(mando + a*TS, -12, 12)
                    fase += mando*TS/d
                    if abs(fase) >= 1:
                        s = np.sign(fase); q += s*d; fase = np.clip(fase - s, -1, 1)
        hist.append((t, q))
    h = np.array(hist)
    return dict(final=objetivo - q, hist=h, t_fin=next((t for t, x in h[::-1] if abs(x - h[-1, 1]) > 1e-9), 0))

def trayectoria(lazo, mu=1, perdida=np.array([-1.0, 0.0]), t_perdida=0.9, T=1.6, tf=2.4,
                qA=np.array([20.0, 75.0]), qB=np.array([65.0, 35.0]), v_max=60.0, a_max=200.0, vel='mando'):
    """A -> B con perfil quintico. 'lqr': misma K del banco con tres cambios para seguir la
    trayectoria: prealimentacion de la referencia, los dos ejes a la vez y pulsos repartidos
    dentro del periodo (acumulador de fase). La velocidad del estado es la velocidad mandada,
    porque la derivada filtrada del encoder llega con unos 60 ms de retraso.
    vel='encoder' usa la derivada filtrada del AS5600, como el firmware actual."""
    d = paso(mu); q = qA.copy(); v = np.zeros(2); mando = np.zeros(2); fase = np.zeros(2)
    ant = qA.copy(); E = []; hist = []
    n_emit = np.zeros(2)
    for k in range(int(tf/0.001) + 1):
        t = k*0.001
        qr, qdr, qddr = quintic(qA, qB, T, t)
        if abs(t - t_perdida) < 5e-4: q = q + perdida
        if lazo == 'abierto':
            obj = np.round((qr - qA)/d); dn = obj - n_emit; n_emit += dn; q = q + dn*d
        else:
            if k % 20 == 0:
                qm = np.round(q/Q_ENC)*Q_ENC
                v = 0.75*v + 0.25*(qm - ant)/TS; ant = qm
                e = qr - qm
                vv = v if vel == 'encoder' else mando
                a = np.clip(qddr + K_POS*e + K_VEL*(qdr - vv), -a_max, a_max)
                mando = np.clip(mando + a*TS, -v_max, v_max)
            fase += mando*0.001/d
            dn = np.trunc(fase); fase -= dn; q = q + dn*d
        err = np.linalg.norm(fk(np.radians(qr)) - fk(np.radians(q)))*1e3
        E.append(err); hist.append((t, err))
    E = np.array(E)
    return dict(rms=np.sqrt(np.mean(E**2)), max=E.max(), fin=E[-1], hist=np.array(hist))

if __name__ == '__main__':
    print(f'K = [{K_POS:.6f} {K_VEL:.6f}]')
    z = np.linalg.eigvals(Ad - Bd @ np.array([[K_POS, K_VEL]]))
    print('polos z =', np.round(z, 4), ' s =', np.round(np.log(z)/TS, 3))
    print('GO 15 deg, perdida de 1 deg a 0,6 s (firmware tal cual):')
    for lazo in ('abierto', 'lqr'):
        for mu in (1, 16):
            r = go_firmware(mu=mu, lazo=lazo)
            print(f'  {lazo:7s} 1/{mu:<2d}: error final {r["final"]:+.3f} deg = {abs(r["final"])*np.pi/180*340:.2f} mm a 340 mm, termina en {r["t_fin"]:.2f} s')
    print('Trayectoria A->B 1,6 s, perdida de 1 deg en el hombro a 0,9 s:')
    for mu in (1, 16):
        for lazo in ('abierto', 'lqr'):
            r = trayectoria(lazo, mu)
            print(f'  1/{mu:<2d} {lazo:7s}: RMS {r["rms"]:.3f} max {r["max"]:.3f} final {r["fin"]:.3f} mm')
        r = trayectoria('lqr', mu, vel='encoder')
        print(f'  1/{mu:<2d} lqr con velocidad del encoder: RMS {r["rms"]:.3f} max {r["max"]:.3f} final {r["fin"]:.3f} mm')
        r = trayectoria('lqr', mu, perdida=np.zeros(2))
        print(f'  1/{mu:<2d} lqr sin perdida: RMS {r["rms"]:.3f} max {r["max"]:.3f} final {r["fin"]:.3f} mm')
