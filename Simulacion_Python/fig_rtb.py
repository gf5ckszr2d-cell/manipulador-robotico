"""Figura 3D del modelo DH evaluado con Robotics Toolbox (fkine_all) en la estación A, ambas ramas."""
import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validacion_rtb import robot
from modelo import ik
MAG, PUR, DK = '#C2185B', '#6A2FA0', '#17141C'
plt.rcParams.update({'font.family': 'serif', 'font.size': 8})
fig = plt.figure(figsize=(3.4, 3.0)); ax = fig.add_subplot(projection='3d')
for s, col, lab in ((+1, MAG, 'rama +'), (-1, PUR, 'rama −')):
    q = np.r_[0.040, ik(0.15520, 0.22095, s)]
    P = np.array([T.t for T in robot.fkine_all(q)])*1e3      # base, carro, hombro, codo
    tool = robot.fkine(q).t*1e3
    raw = np.vstack([P, tool]); pts = [raw[0]]
    for a, b in zip(raw[:-1], raw[1:]):      # DH: primero Tz(d), luego Tx(a)
        pts += [np.array([a[0], a[1], b[2]]), b]
    pts = np.array(pts)
    ax.plot(pts[:, 0], pts[:, 1], pts[:, 2], '-o', color=col, lw=2.5, ms=3.5, mfc='white', label=lab)
ax.plot([0, 0], [0, 0], [0, 400], color='#999', lw=1, ls='--')
ax.text(-10, 40, 395, 'eje vertical', fontsize=7)
ax.scatter([155.20], [220.95], [220.8], color=DK, s=18); ax.text(165, 230, 200, 'A', fontsize=8)
ax.set_xlabel('x (mm)'); ax.set_ylabel('y (mm)'); ax.set_zlabel('z (mm)')
ax.set_xlim(-20, 340); ax.set_ylim(-20, 340); ax.set_zlim(0, 400); ax.set_box_aspect((1, 1, 1.05))
ax.view_init(elev=22, azim=-62); ax.legend(loc='upper right', fontsize=7, frameon=False)
fig.savefig('../informe/figuras/fig7_rtb.pdf', bbox_inches='tight'); print('ok')
