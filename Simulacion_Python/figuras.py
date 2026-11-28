"""Genera las figuras del informe (PDF vectorial) en ../informe/figuras."""
import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Wedge, Rectangle, Circle, FancyBboxPatch
from modelo import fk, ik, L1, L2
from tabla_ix import simular
from lqr_banco import trayectoria as tray_banco
OUT = '../informe/figuras/'
MAG, PUR, CRI, GRY, DK = '#C2185B', '#6A2FA0', '#A61B35', '#8A8494', '#17141C'
plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman', 'Nimbus Roman', 'DejaVu Serif'],
                     'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.edgecolor': '#444', 'axes.linewidth': .7, 'savefig.bbox': 'tight', 'savefig.dpi': 300,
                     'axes.formatter.use_locale': False})
def coma(ax):
    import matplotlib.ticker as tk
    f = tk.FuncFormatter(lambda v, p: (f'{v:g}').replace('.', ','))
    ax.xaxis.set_major_formatter(f); ax.yaxis.set_major_formatter(f)

A, B = np.array([155.20, 220.95]), np.array([48.29, 320.70])

# Fig. 3: dos ramas
fig, ax = plt.subplots(figsize=(3.4, 3.0))
for s, col, lab in ((+1, MAG, 'Rama positiva (20,00°, +75,00°)'), (-1, PUR, 'Rama negativa (89,83°, −75,00°)')):
    q = ik(*A/1e3, s); e = 1e3*L1*np.array([np.cos(q[0]), np.sin(q[0])])
    ax.plot([0, e[0], A[0]], [0, e[1], A[1]], '-o', color=col, lw=3, ms=5, mfc='white', label=lab, solid_capstyle='round')
ax.plot(*A, 'o', color=DK, ms=7); ax.annotate('Estación A\n(155,20; 220,95) mm', A, (A[0]+18, A[1]-5), fontsize=8)
ax.plot(0, 0, 'ks', ms=6); ax.text(6, -22, 'O (hombro)', fontsize=8)
ax.set_xlabel('x (mm)'); ax.set_ylabel('y (mm)'); ax.set_aspect('equal'); ax.set_xlim(-40, 360); ax.set_ylim(-40, 300)
ax.legend(fontsize=7, loc='upper right', frameon=False); coma(ax)
fig.savefig(OUT + 'fig3_ramas.pdf'); plt.close(fig)

# Fig. 4: anillo y manipulabilidad
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.0, 2.7), gridspec_kw={'width_ratios': [1, 1.25]})
a1.add_patch(Wedge((0, 0), 340, 0, 360, width=320, color=MAG, alpha=.12))
a1.add_patch(Wedge((0, 0), 340, 180, 360, width=320, color=GRY, alpha=.30, hatch='///', lw=0))
for r in (20, 340): a1.add_patch(Circle((0, 0), r, fill=False, color=MAG, lw=1))
for P_, n in ((A, 'A'), (B, 'B')): a1.plot(*P_, 'o', color=DK); a1.text(P_[0]+12, P_[1], n)
a1.text(-120, -200, 'zona por verificar\nfrente al tablero', fontsize=7, ha='center')
a1.set_xlim(-360, 360); a1.set_ylim(-360, 360); a1.set_aspect('equal'); a1.set_xlabel('x (mm)'); a1.set_ylabel('y (mm)')
a1.set_title('Anillo horizontal 20–340 mm', fontsize=9); coma(a1)
th = np.linspace(0, 180, 361); a2.plot(th, np.abs(np.sin(np.radians(th))), color=MAG, lw=2)
for t2, n in ((75, 'A'), (35, 'B')): a2.plot(t2, np.sin(np.radians(t2)), 'o', color=DK); a2.text(t2+4, np.sin(np.radians(t2))-.07, n)
a2.set_xlabel('Ángulo del codo θ₂ (°)'); a2.set_ylabel('w$_{xy}$ / (L$_1$L$_2$)'); a2.set_xlim(0, 180); a2.set_ylim(0, 1.08)
a2.set_xticks([0, 45, 90, 135, 180]); a2.set_title('Manipulabilidad relativa', fontsize=9); coma(a2)
fig.tight_layout(); fig.savefig(OUT + 'fig4_espacio.pdf'); plt.close(fig)

# Fig. 5: perfil quíntico
u = np.linspace(0, 1, 401)
fig, ax = plt.subplots(figsize=(3.4, 2.2))
ax.plot(u, 10*u**3 - 15*u**4 + 6*u**5, color=PUR, lw=2, label='Posición normalizada s(u)')
ax.plot(u, 30*u**2*(1-u)**2, color=MAG, lw=2, label='T × velocidad')
ax.axhline(1, color=GRY, ls='--', lw=.8); ax.text(.02, 1.04, 'media', color=GRY, fontsize=7)
ax.set_xlabel('Tiempo normalizado t/T'); ax.legend(fontsize=7, frameon=False, loc='upper left'); ax.set_ylim(0, 2.05); coma(ax)
fig.savefig(OUT + 'fig5_perfiles.pdf'); plt.close(fig)

# Fig. 6: error con pulso
fig, ax = plt.subplots(figsize=(3.4, 2.2))
for ley, col in (('PD', PUR), ('LQR', MAG)):
    h = simular(ley, True)['hist']; ax.plot(h[:, 0], h[:, -1], color=col, lw=1.6, label=ley)
ax.axvspan(0.8, 1.1, color=CRI, alpha=.10); ax.text(0.83, 12.4, 'pulso', color=CRI, fontsize=7)
ax.set_xlabel('Tiempo (s)'); ax.set_ylabel('Error en el plano (mm)'); ax.set_xlim(0, 2.4); ax.legend(fontsize=7, frameon=False); coma(ax)
fig.savefig(OUT + 'fig6_error.pdf'); plt.close(fig)

# Fig. 8: pasos lazo abierto vs AS5600
fig, ax = plt.subplots(figsize=(3.4, 2.2))
for lazo, col, lab in (('abierto', CRI, 'Lazo abierto (solo pulsos)'), ('lqr', MAG, 'LQR del banco con AS5600')):
    h = tray_banco(lazo)['hist']; k = 25                  # promedio móvil de 25 ms (solo para la vista)
    ax.plot(h[:, 0], h[:, 1], color=col, lw=0.5, alpha=.25)
    ax.plot(h[:, 0], np.convolve(np.pad(h[:, 1], k//2, mode='edge'), np.ones(k)/k, mode='valid')[:len(h)], color=col, lw=1.6, label=lab)
ax.axvline(0.9, color=GRY, ls=':', lw=1); ax.text(0.95, 7.3, 'pérdida de 1° en el hombro', fontsize=7, color=GRY)
ax.set_xlabel('Tiempo (s)'); ax.set_ylabel('Error en el plano (mm)'); ax.set_xlim(0, 2.4); ax.set_ylim(0, 8.5)
ax.legend(frameon=False, loc='lower center', bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=6.5); coma(ax)
fig.savefig(OUT + 'fig8_as5600.pdf'); plt.close(fig)
print('ok')
