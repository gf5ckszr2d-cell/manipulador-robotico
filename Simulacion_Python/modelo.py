"""Modelo dinámico plano del SCARA DrinkBot (hombro y codo).
Parámetros de la Tabla VIII del informe. Unidades SI."""
import numpy as np

L1, L2 = 0.180, 0.160
P = dict(m1=0.55, m2=0.28, l1=0.115, l2=0.084, I1=0.00190, I2=0.00075,
         B=np.array([0.008, 0.005]), tau_max=np.array([0.45, 0.18]))
MP_CTRL, MP_PLANTA = 0.08, 0.12

def abc(mp):
    a = P['I1'] + P['I2'] + P['m1']*P['l1']**2 + P['m2']*(L1**2 + P['l2']**2) + mp*(L1**2 + L2**2)
    b = L1*(P['m2']*P['l2'] + mp*L2)
    c = P['I2'] + P['m2']*P['l2']**2 + mp*L2**2
    return a, b, c

def M(q, mp):
    a, b, c = abc(mp); g = np.cos(q[1])
    return np.array([[a + 2*b*g, c + b*g], [c + b*g, c]])

def Cqd(q, qd, mp):
    _, b, _ = abc(mp); h = b*np.sin(q[1])
    return np.array([-h*(2*qd[0]*qd[1] + qd[1]**2), h*qd[0]**2])

def fk(q):
    return np.array([L1*np.cos(q[0]) + L2*np.cos(q[0]+q[1]),
                     L1*np.sin(q[0]) + L2*np.sin(q[0]+q[1])])

def ik(x, y, sigma=+1):
    c2 = (x*x + y*y - L1**2 - L2**2)/(2*L1*L2)
    if abs(c2) > 1: raise ValueError('fuera del anillo de trabajo')
    s2 = sigma*np.sqrt(1 - c2*c2)
    t2 = np.arctan2(s2, c2)
    t1 = np.arctan2(y, x) - np.arctan2(L2*s2, L1 + L2*c2)
    return np.array([t1, t2])

def jac(q):
    s1, c1 = np.sin(q[0]), np.cos(q[0]); s12, c12 = np.sin(q[0]+q[1]), np.cos(q[0]+q[1])
    return np.array([[-L1*s1 - L2*s12, -L2*s12], [L1*c1 + L2*c12, L2*c12]])

def quintic(q0, qf, T, t):
    u = np.clip(t/T, 0, 1); d = qf - q0
    s = 10*u**3 - 15*u**4 + 6*u**5
    sd = (30*u**2 - 60*u**3 + 30*u**4)/T if t < T else 0.0
    sdd = (60*u - 180*u**2 + 120*u**3)/T**2 if t < T else 0.0
    return q0 + d*s, d*sd, d*sdd

def planta(x, tau, mp=MP_PLANTA):
    q, qd = x[:2], x[2:]
    qdd = np.linalg.solve(M(q, mp), tau - Cqd(q, qd, mp) - P['B']*qd)
    return np.concatenate([qd, qdd])

def rk4(x, tau, h):
    k1 = planta(x, tau); k2 = planta(x + h/2*k1, tau)
    k3 = planta(x + h/2*k2, tau); k4 = planta(x + h*k3, tau)
    return x + h/6*(k1 + 2*k2 + 2*k3 + k4)
