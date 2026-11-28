"""Plano de adecuación propuesto: estación DrinkBot sobre una barra de servicio (vista en planta, mm)."""
import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Wedge, FancyArrowPatch
MAG, PUR, CRI, GRY, DK = '#C2185B', '#6A2FA0', '#A61B35', '#8A8494', '#17141C'
plt.rcParams.update({'font.family': 'serif', 'font.size': 7})
fig, ax = plt.subplots(figsize=(7.0, 3.6))
def rect(x, y, w, h, fc='none', ec=DK, lw=.8, ls='-', a=1, z=1):
    ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw, ls=ls, alpha=a, zorder=z))
def cota(x0, y0, x1, y1, txt, off=(0, 0)):
    ax.annotate('', (x0, y0), (x1, y1), arrowprops=dict(arrowstyle='<->', lw=.6, color=GRY))
    ax.text((x0+x1)/2+off[0], (y0+y1)/2+off[1], txt, ha='center', va='center', fontsize=6.5, color='#555',
            bbox=dict(fc='white', ec='none', pad=.5))
# barra de servicio 1500 x 600
rect(0, 0, 1500, 600, fc='#F6F3F8', ec=DK, lw=1.2)
ax.text(20, 570, 'BARRA DE SERVICIO (1500 × 600)', fontsize=7, weight='bold')
# tablero vertical del robot y base
rect(560, 520, 380, 30, fc=DK); ax.text(750, 535, 'tablero vertical + guías', ha='center', va='center', fontsize=6, color='white')
O = np.array([750, 500])
ax.add_patch(Wedge(O, 340, 180, 360, width=0, ec=MAG, lw=.8, fc='none'))  # placeholder
ax.add_patch(Wedge(O, 340, 180, 360, width=320, fc=MAG, alpha=.10, ec=MAG, lw=.8))
ax.add_patch(Wedge(O, 440, 180, 360, width=0, fc='none', ec=CRI, lw=1, ls='--'))
ax.text(40, 150, 'zona de seguridad\n(alcance + 100 mm)', color=CRI, fontsize=6)
ax.plot(*O, 'ks', ms=4); ax.text(O[0]-60, O[1]-40, 'hombro', fontsize=6)
# estaciones de vaso
st = [(-250, -180), (-90, -280), (90, -280), (250, -180)]
for i, (dx, dy) in enumerate(st, 1):
    c = O + [dx, dy]; ax.add_patch(Circle(c, 40, fc='white', ec=PUR, lw=1.2, zorder=3))
    ax.text(*c, f'E{i}', ha='center', va='center', fontsize=6.5, color=PUR, zorder=4)
cota(O[0]-250, 40, O[0]+250, 40, '500 (entre E1 y E4)')
cota(O[0], O[1], O[0]+340*np.cos(np.radians(-35)), O[1]+340*np.sin(np.radians(-35)), 'R 340', off=(0, 0))
# cámara
rect(O[0]-40, 260, 80, 70, fc='none', ec=PUR, ls=':'); ax.text(O[0], 295, 'ESP32-CAM\n(soporte C)', ha='center', va='center', fontsize=6, color=PUR)
# insumos
rect(30, 330, 240, 180, fc='white'); ax.text(150, 420, 'Depósitos de\nbebida y bomba\nperistáltica', ha='center', va='center', fontsize=5.8)
rect(1230, 330, 240, 180, fc='white'); ax.text(1350, 420, 'Tablero eléctrico\nESP32, drivers\nfuente 24/12 V', ha='center', va='center', fontsize=5.8)
rect(1230, 60, 240, 180, fc='white', ls='--'); ax.text(1350, 150, 'Bajo la barra:\ncompresor, FRL\nválvula 5/2', ha='center', va='center', fontsize=5.8)
# flujos
for (a, b, col) in (((270, 420), (560, 480), PUR), ((1230, 420), (940, 480), DK), ((1230, 150), (945, 530), GRY)):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle='-|>', mutation_scale=7, lw=.7, color=col, connectionstyle='arc3,rad=0.25' if col == GRY else 'arc3'))
# operador
rect(0, -260, 1500, 200, fc='#FFFFFF', ec=GRY, ls='--'); ax.text(750, -160, 'ZONA DEL OPERADOR / CLIENTE (retira el vaso; pide desde el celular)', ha='center', color='#555')
cota(-40, 0, -40, 600, '600', off=(-18, 0)); cota(0, 640, 1500, 640, '1500')
ax.set_xlim(-90, 1540); ax.set_ylim(-280, 680); ax.set_aspect('equal'); ax.axis('off')
fig.savefig('../informe/figuras/fig9_planta.pdf', bbox_inches='tight'); print('ok')
