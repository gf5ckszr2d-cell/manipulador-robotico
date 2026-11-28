"""Diseño del LQR (regla de Bryson) sobre el modelo linealizado del brazo.
Mismos criterios del diseño LQG del equipo: error de posición 0,05 rad, velocidad 2 rad/s,
par de referencia 0,3 N m. Linealización en q2* = 0 (brazos alineados, máxima inercia)."""
import numpy as np
from scipy.linalg import solve_continuous_are
from modelo import M, P, MP_CTRL

def lineal(q2=0.0, mp=MP_CTRL):
    Mi = np.linalg.inv(M(np.array([0.0, q2]), mp))
    A = np.block([[np.zeros((2, 2)), np.eye(2)], [np.zeros((2, 2)), -Mi @ np.diag(P['B'])]])
    B = np.vstack([np.zeros((2, 2)), Mi])
    return A, B

Q = np.diag([1/0.05**2]*2 + [1/2.0**2]*2)
R = np.diag([1/0.3**2]*2)
A, B = lineal()
Pr = solve_continuous_are(A, B, Q, R)
K = np.linalg.solve(R, B.T @ Pr)
polos = np.linalg.eigvals(A - B @ K)

if __name__ == '__main__':
    np.set_printoptions(precision=4, suppress=True)
    print('M0 =\n', M(np.zeros(2), MP_CTRL))
    print('A =\n', A); print('B =\n', B)
    print('Q =', np.diag(Q), ' R =', np.diag(R))
    print('K =\n', K)
    print('polos =', np.round(polos, 2))
    lam = polos[np.argmin(np.abs(polos.real))]
    wn = abs(lam); print('dominante: wn =', round(wn, 2), ' zeta =', round(-lam.real/wn, 3))
    for q2 in (0, np.radians(35), np.radians(75), np.radians(117), np.radians(170)):
        Aq, Bq = lineal(q2)
        print(f'q2={np.degrees(q2):5.0f} deg: polos {np.round(np.linalg.eigvals(Aq-Bq@K),2)}')
