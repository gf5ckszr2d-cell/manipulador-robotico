"""Validación cruzada con Robotics Toolbox for Python (Corke y Haviland, 2021).
Construye el modelo DH P-R-R del informe y compara FK, IK y jacobiano
con las expresiones analíticas propias (modelo.py)."""
import numpy as np
import roboticstoolbox as rtb
from spatialmath import SE3
from modelo import fk, ik, jac, L1, L2

h1, h2, hT = 0.2804, 0.0404, -0.140
robot = rtb.DHRobot([
    rtb.PrismaticDH(theta=0, a=0, alpha=0, qlim=[0, 0.080]),
    rtb.RevoluteDH(d=h1, a=L1, alpha=0),
    rtb.RevoluteDH(d=h2, a=L2, alpha=0)],
    tool=SE3.Tz(hT), name='DrinkBot')

if __name__ == '__main__':
    print(robot)
    filas = []
    for nombre, (x, y) in {'A': (0.15520, 0.22095), 'B': (0.04829, 0.32070)}.items():
        for s in (+1, -1):
            qa = ik(x, y, s); q = np.r_[0.040, qa]
            T = robot.fkine(q)
            Jr = robot.jacob0(q)[:2, 1:]
            dJ = np.abs(Jr - jac(qa)).max()
            w = robot.manipulability(q, axes='trans')
            filas.append((nombre, s, *np.degrees(qa), *(T.t*1e3), dJ, abs(np.linalg.det(jac(qa)))))
    print('est rama  th1[deg]  th2[deg]  x[mm]  y[mm]  z[mm]  max|J_rtb-J|  det Jxy')
    for f in filas:
        print(f'{f[0]:>3} {f[1]:+d} {f[2]:9.3f} {f[3]:9.3f} {f[4]:8.2f} {f[5]:7.2f} {f[6]:7.2f} {f[7]:.1e} {f[8]:.5f}')
    # IK numérica de la toolbox desde una semilla cercana a cada rama
    for s, seed in ((+1, [0.04, 0.3, 1.2]), (-1, [0.04, 1.5, -1.2])):
        Td = SE3(0.15520, 0.22095, 0.2208)
        sol = robot.ikine_LM(Td, q0=seed, mask=[1, 1, 1, 0, 0, 0])
        print('ikine_LM rama', s, np.round([sol.q[0]*1e3, *np.degrees(sol.q[1:])], 3), 'exito', sol.success)
    J = jac(ik(0.15520, 0.22095, +1))
    print('valores singulares J_xy(A):', np.linalg.svd(J, compute_uv=False).round(5))
