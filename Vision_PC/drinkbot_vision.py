"""DrinkBot Vision - ventana con botones para la ESP32-CAM.

Se abre con doble clic en INICIAR_DrinkBot.bat.
- Busca la camara sola (no hay que escribir la IP).
- Usa el video continuo de la camara (puerto 81), no fotos sueltas.
- Ver camara, calibrar la lente (con captura automatica) y calcular.
"""
import glob
import os
import socket
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ---------------- Configuracion ----------------
NOMBRE_RED = "drinkbot-cam.local"   # nombre fijo que anuncia la camara
ESQUINAS = (9, 6)                   # esquinas internas del tablero
CUADRO_MM = 25.0                    # no afecta la calibracion de la lente
META_FOTOS = 20                     # fotos de tablero a tomar
MIN_FOTOS = 12
CARPETA_CALIB = "calib"
ARCHIVO_CALIB = "calibracion_camara.npz"
ARCHIVO_IP = "camara_ip.txt"        # ultima IP encontrada (se guarda sola)
# ------------------------------------------------

BASE = Path(__file__).resolve().parent
os.chdir(BASE)


# ======================= Busqueda de la camara =======================
_sesion = None


def http():
    """Sesion HTTP que ignora proxies del sistema (la camara esta en la red local)."""
    global _sesion
    if _sesion is None:
        import requests
        _sesion = requests.Session()
        _sesion.trust_env = False
    return _sesion


def probar_ip(ip, espera=0.8):
    """(True, '') si en esa IP esta la ESP32-CAM; si no, (False, motivo)."""
    try:
        r = http().get(f"http://{ip}/status", timeout=espera)
        if r.ok and "framesize" in r.text:
            return True, ""
        r = http().get(f"http://{ip}/capture", timeout=espera * 2)
        if r.ok and r.content[:2] == b"\xff\xd8":
            return True, ""
        return False, f"responde, pero no parece la camara (codigo {r.status_code})"
    except Exception as e:
        nombre = type(e).__name__
        if "Timeout" in nombre:
            return False, "no responde (tiempo agotado): la PC no llega a esa IP"
        if "Connection" in nombre:
            return False, "conexion rechazada o sin ruta: IP equivocada o camara apagada"
        return False, f"{nombre}: {e}"


def es_camara(ip, espera=0.8):
    return probar_ip(ip, espera)[0]


def resolver_nombre(nombre, limite=2.5):
    """Resuelve drinkbot-cam.local sin quedarse colgado."""
    res = {}

    def tarea():
        try:
            res["ip"] = socket.gethostbyname(nombre)
        except Exception:
            pass

    t = threading.Thread(target=tarea, daemon=True)
    t.start()
    t.join(limite)
    return res.get("ip")


def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except Exception:
        return None
    finally:
        s.close()


def ips_locales():
    """Todas las IPv4 de la PC (WiFi, Ethernet, adaptadores virtuales...)."""
    ips = []
    principal = ip_local()
    if principal:
        ips.append(principal)
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.append(info[4][0])
    except Exception:
        pass
    vistas = []
    for ip in ips:
        if ip not in vistas and not ip.startswith(("127.", "169.254.")):
            vistas.append(ip)
    return vistas


def escanear_red(aviso=print):
    mias = ips_locales()
    if not mias:
        aviso("La PC no esta conectada a ninguna red.")
        return None
    redes = []
    for ip in mias:
        pref = ip.rsplit(".", 1)[0]
        if pref not in redes:
            redes.append(pref)
    for pref in redes:
        aviso(f"Revisando la red {pref}.x ...")
        candidatos = [f"{pref}.{i}" for i in range(1, 255) if f"{pref}.{i}" not in mias]
        with ThreadPoolExecutor(max_workers=64) as ex:
            for ip, ok in zip(candidatos, ex.map(lambda ip: es_camara(ip, 1.5), candidatos)):
                if ok:
                    return ip
    return None


def buscar_camara(aviso=print):
    """Orden: ultima IP guardada -> nombre drinkbot-cam.local -> revisar la red."""
    if os.path.exists(ARCHIVO_IP):
        ip = Path(ARCHIVO_IP).read_text().strip()
        aviso(f"Probando la ultima IP ({ip})...")
        if ip and es_camara(ip):
            return ip
    aviso(f"Buscando {NOMBRE_RED} ...")
    ip = resolver_nombre(NOMBRE_RED)
    if ip and es_camara(ip):
        Path(ARCHIVO_IP).write_text(ip)
        return ip
    ip = escanear_red(aviso)
    if ip:
        Path(ARCHIVO_IP).write_text(ip)
    return ip


# ======================= Video continuo =======================
class Camara:
    """Lee el video MJPEG de http://IP:81/stream en segundo plano."""

    def __init__(self, ip):
        self.ip = ip
        self.frame = None
        self.n = 0
        self.tiempos = []
        self.lock = threading.Lock()
        self.activa = False

    def iniciar(self):
        self.activa = True
        threading.Thread(target=self._leer, daemon=True).start()
        return self

    def detener(self):
        self.activa = False

    def _leer(self):
        import cv2
        import numpy as np
        while self.activa:
            try:
                r = http().get(f"http://{self.ip}:81/stream", stream=True, timeout=(3, 5))
                buf = b""
                for trozo in r.iter_content(8192):
                    if not self.activa:
                        break
                    buf += trozo
                    a = buf.find(b"\xff\xd8")
                    b = buf.find(b"\xff\xd9", a + 2) if a != -1 else -1
                    if a != -1 and b != -1:
                        jpg, buf = buf[a:b + 2], buf[b + 2:]
                        img = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
                        if img is not None:
                            ahora = time.time()
                            with self.lock:
                                self.frame = img
                                self.n += 1
                                self.tiempos = [t for t in self.tiempos if ahora - t < 2] + [ahora]
                    elif len(buf) > 2_000_000:
                        buf = b""
                r.close()
            except Exception:
                time.sleep(1)

    def leer(self):
        """Devuelve (numero_de_cuadro, imagen) o (n, None)."""
        with self.lock:
            return self.n, None if self.frame is None else self.frame.copy()

    def fps(self):
        with self.lock:
            t = self.tiempos
            return (len(t) - 1) / (t[-1] - t[0]) if len(t) > 1 and t[-1] > t[0] else 0.0


# ======================= Calibracion =======================
def detectar_tablero(gris, rapido=False):
    import cv2
    if rapido:
        ok, esq = cv2.findChessboardCorners(
            gris, ESQUINAS, cv2.CALIB_CB_ADAPTIVE_THRESH
            | cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_FAST_CHECK)
        return esq if ok else None
    ok, esq = cv2.findChessboardCornersSB(
        gris, ESQUINAS, cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_EXHAUSTIVE
        | cv2.CALIB_CB_ACCURACY)
    if ok:
        return esq
    ok, esq = cv2.findChessboardCorners(
        gris, ESQUINAS, cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE)
    if not ok:
        return None
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)
    return cv2.cornerSubPix(gris, esq, (5, 5), (-1, -1), crit)


def calcular_calibracion(aviso=print):
    """Calcula K y distorsion con las fotos de la carpeta calib. Devuelve el RMS o None."""
    import cv2
    import numpy as np
    fotos = sorted(glob.glob(os.path.join(CARPETA_CALIB, "*.jpg")))
    if len(fotos) < MIN_FOTOS:
        aviso(f"Hay {len(fotos)} fotos. Se necesitan al menos {MIN_FOTOS}.")
        return None

    objp = np.zeros((ESQUINAS[0] * ESQUINAS[1], 3), np.float32)
    objp[:, :2] = np.mgrid[0:ESQUINAS[0], 0:ESQUINAS[1]].T.reshape(-1, 2) * CUADRO_MM
    p3, p2, usadas, tam = [], [], [], None
    for f in fotos:
        gris = cv2.imread(f, cv2.IMREAD_GRAYSCALE)
        if gris is None:
            continue
        tam = gris.shape[::-1]
        esq = detectar_tablero(gris)
        if esq is not None:
            p3.append(objp)
            p2.append(esq)
            usadas.append(f)
    if len(usadas) < MIN_FOTOS:
        aviso(f"Solo {len(usadas)} fotos validas. Toma mas.")
        return None

    aviso(f"Calculando con {len(usadas)} fotos...")
    # Modelo simple (k1, k2, sin tangencial ni k3): mas estable con la camara fija mirando abajo
    flags = cv2.CALIB_ZERO_TANGENT_DIST | cv2.CALIB_FIX_K3
    rms, K, dist, rv, tv = cv2.calibrateCamera(p3, p2, tam, None, None, flags=flags)

    # Revision de sentido fisico: un RMS bajo no basta si los valores son absurdos
    w, h = tam
    problemas = []
    if not (0.4 * w < K[0, 2] < 0.6 * w and 0.35 * h < K[1, 2] < 0.65 * h):
        problemas.append(f"centro optico lejos del centro de la imagen (cx={K[0,2]:.0f}, cy={K[1,2]:.0f})")
    if not (0.5 * w < K[0, 0] < 2.5 * w) or abs(K[0, 0] / K[1, 1] - 1) > 0.1:
        problemas.append(f"distancia focal fuera de rango (fx={K[0,0]:.0f}, fy={K[1,1]:.0f})")
    if np.abs(dist.ravel()[:2]).max() > 2:
        problemas.append("distorsion exagerada")
    angulos = [np.degrees(np.arccos(abs(cv2.Rodrigues(r)[0][2, 2]))) for r in rv]
    inclinadas = sum(a > 20 for a in angulos)
    if inclinadas < 5:
        problemas.append(f"solo {inclinadas} fotos con el tablero inclinado mas de 20 grados (se necesitan 5 o mas)")
    errores = []
    for i in range(len(usadas)):
        proy, _ = cv2.projectPoints(p3[i], rv[i], tv[i], K, dist)
        d = p2[i].reshape(-1, 2) - proy.reshape(-1, 2)
        errores.append(float(np.sqrt((d ** 2).sum(axis=1).mean())))
    np.savez(ARCHIVO_CALIB, K=K, dist=dist, ancho=tam[0], alto=tam[1], rms=rms)

    nivel = "excelente" if rms < 0.5 else "bueno" if rms < 1.0 else "ALTO"
    aviso(f"Error RMS: {rms:.3f} px ({nivel}) | fotos inclinadas: {inclinadas}/{len(usadas)}")
    if problemas:
        aviso("CALIBRACION NO CONFIABLE: " + "; ".join(problemas) + ".")
        aviso("Borra las fotos y repite inclinando el tablero 30-45 grados hacia cada lado.")
    elif rms >= 1.0:
        aviso("Error alto: repite las fotos.")
    else:
        aviso("Calibracion valida.")
    aviso(f"fx={K[0,0]:.1f}  fy={K[1,1]:.1f}  cx={K[0,2]:.1f}  cy={K[1,2]:.1f}")
    aviso("Distorsion k1 k2 p1 p2 k3: " + "  ".join(f"{v:.4f}" for v in dist.ravel()))
    if rms >= 0.5:
        peores = sorted(zip(errores, usadas), reverse=True)[:3]
        aviso("Fotos con mas error: " + ", ".join(
            f"{os.path.basename(f)} ({e:.2f})" for e, f in peores))

    img = cv2.imread(usadas[0])
    K2, _ = cv2.getOptimalNewCameraMatrix(K, dist, tam, 0)
    lado = np.hstack([img, cv2.undistort(img, K, dist, None, K2)])
    cv2.putText(lado, "original", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
    cv2.putText(lado, "corregida", (tam[0] + 10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 200, 0), 2)
    cv2.imwrite("comparacion_distorsion.jpg", lado)
    aviso("Guardado: calibracion_camara.npz y comparacion_distorsion.jpg")
    return rms


def cargar_calibracion():
    import numpy as np
    if not os.path.exists(ARCHIVO_CALIB):
        return None
    d = np.load(ARCHIVO_CALIB)
    return d["K"], d["dist"], float(d["rms"])


# ======================= Ventanas de video =======================
def ventana_abierta(nombre):
    import cv2
    try:
        return cv2.getWindowProperty(nombre, cv2.WND_PROP_VISIBLE) >= 1
    except Exception:
        return False


def ver_camara(cam, aviso=print):
    import cv2
    nombre = "DrinkBot - Camara  (u = corregir lente, s = foto, q = salir)"
    calib = cargar_calibracion()
    corregir, mapas, ultimo = False, None, -1
    crudo = corregida = None
    os.makedirs("fotos", exist_ok=True)
    cv2.namedWindow(nombre)
    while True:
        n, img = cam.leer()
        if img is not None and n != ultimo:
            ultimo, crudo, corregida = n, img, None
            vista = img
            if corregir and calib:
                if mapas is None:
                    h, w = img.shape[:2]
                    K, dist, _ = calib
                    K2, _ = cv2.getOptimalNewCameraMatrix(K, dist, (w, h), 0)
                    mapas = cv2.initUndistortRectifyMap(K, dist, None, K2, (w, h), cv2.CV_16SC2)
                corregida = cv2.remap(img, mapas[0], mapas[1], cv2.INTER_LINEAR)
                vista = corregida
            vista = vista.copy()
            h, w = vista.shape[:2]
            txt = f"{w}x{h}  {cam.fps():.1f} fps" + ("  | lente corregida" if corregir else "")
            cv2.putText(vista, txt, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.imshow(nombre, vista)
        k = cv2.waitKey(15) & 0xFF
        if k == ord("q") or not ventana_abierta(nombre):
            break
        if k == ord("u"):
            if calib:
                corregir = not corregir
                ultimo = -1
            else:
                aviso("Todavia no hay calibracion. Calibra la lente primero.")
        if k == ord("s") and crudo is not None:
            f = os.path.join("fotos", f"foto_{int(time.time() * 1000)}.jpg")
            cv2.imwrite(f, corregida if corregida is not None else crudo)
            aviso(f"Foto guardada en {f}")
    cv2.destroyAllWindows()


def tomar_fotos_tablero(cam, aviso=print):
    """Captura automatica: guarda cuando el tablero esta quieto y en una posicion nueva."""
    import cv2
    import numpy as np
    os.makedirs(CARPETA_CALIB, exist_ok=True)
    nombre = "DrinkBot - Calibracion  (a = auto on/off, s = foto, q = terminar)"
    auto, previas, guardadas, ultimo, pedir = True, None, [], -1, False
    t_ultima = 0.0
    cv2.namedWindow(nombre)
    while True:
        n, img = cam.leer()
        k = cv2.waitKey(15) & 0xFF
        if k == ord("q") or not ventana_abierta(nombre):
            break
        if k == ord("a"):
            auto = not auto
        pedir = pedir or k == ord("s")
        if img is None or n == ultimo:
            continue
        ultimo = n
        gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        esq = detectar_tablero(gris, rapido=True)
        vista = img.copy()
        total = len(glob.glob(os.path.join(CARPETA_CALIB, "*.jpg")))

        guardar = False
        if esq is not None:
            cv2.drawChessboardCorners(vista, ESQUINAS, esq, True)
            pts = esq.reshape(-1, 2)
            quieto = previas is not None and np.abs(pts - previas).mean() < 2.5
            nueva = all(np.abs(pts - g).mean() > 40 for g in guardadas)
            if auto and quieto and nueva and time.time() - t_ultima > 1.0:
                guardar = True
            if pedir:
                guardar = True
            previas = pts
        else:
            previas = None
            if pedir:
                aviso("No se guardo: el tablero no se ve completo.")
        pedir = False

        if guardar:
            f = os.path.join(CARPETA_CALIB, f"tablero_{int(time.time() * 1000)}.jpg")
            cv2.imwrite(f, img)
            guardadas.append(esq.reshape(-1, 2))
            t_ultima = time.time()
            total += 1
            aviso(f"Foto {total} guardada")
            cv2.rectangle(vista, (0, 0), (vista.shape[1] - 1, vista.shape[0] - 1), (0, 255, 0), 12)

        if esq is None:
            estado, color = "tablero no detectado", (0, 0, 255)
        elif auto:
            estado, color = "tablero OK - quieto para foto automatica", (0, 200, 0)
        else:
            estado, color = "tablero OK - presiona s", (0, 200, 0)
        cv2.putText(vista, f"{estado} | fotos {total}/{META_FOTOS} | auto {'ON' if auto else 'OFF'}",
                    (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        cv2.imshow(nombre, vista)
        if total >= META_FOTOS:
            aviso(f"Ya tienes {META_FOTOS} fotos. Ahora presiona 'Calcular calibracion'.")
            cv2.waitKey(800)
            break
    cv2.destroyAllWindows()


# ======================= Mesa: de pixeles a milimetros del robot =======================
# Bases impresas (Bases_vasos_ArUco.pdf): 2 marcadores de 40 mm a +-75 mm del centro del vaso.
# Ejes del robot: x = hacia el frente (alejandose del tablero), y = hacia la IZQUIERDA del
# robot (mirando desde el robot hacia los vasos), origen = eje del hombro.
BASES = {"VASO 1": (10, 11), "VASO 2": (12, 13)}
MARCADOR_MM, OFFSET_MM = 40.0, 75.0
L1_MM, L2_MM = 180.0, 160.0
ARCHIVO_MESA = "mesa_calibracion.json"
ARCHIVO_VASOS = "vasos.json"


def esquinas_locales(arriba):
    """Esquinas TL, TR, BR, BL del marcador en el marco de la base (mm).
    Xb = hacia la parte de arriba de la hoja, Yb = hacia la izquierda de la hoja."""
    import numpy as np
    c = OFFSET_MM if arriba else -OFFSET_MM
    m = MARCADOR_MM / 2
    return np.array([[c + m, m], [c + m, -m], [c - m, -m], [c - m, m]], np.float64)


def detectar_marcadores(img, calib):
    """{id: 4 esquinas en pixeles ideales (sin distorsion de lente)}."""
    import cv2
    import numpy as np
    D = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    det = cv2.aruco.ArucoDetector(D, cv2.aruco.DetectorParameters())
    esq, ids, _ = det.detectMarkers(img)
    out = {}
    if ids is None:
        return out
    for c, i in zip(esq, ids.ravel()):
        pts = c.reshape(-1, 1, 2).astype(np.float64)
        if calib:
            K, dist, _ = calib
            pts = cv2.undistortPoints(pts, K, dist, P=K)
        out[int(i)] = pts.reshape(4, 2)
    return out


def cargar_mesa():
    import json
    import numpy as np
    if not os.path.exists(ARCHIVO_MESA):
        return None
    d = json.loads(Path(ARCHIVO_MESA).read_text())
    return np.array(d["H"], np.float64)


def pix_a_mm(H, pts):
    import cv2
    import numpy as np
    return cv2.perspectiveTransform(np.asarray(pts, np.float64).reshape(-1, 1, 2), H).reshape(-1, 2)


def inversa(x, y):
    """(theta1, theta2) en grados para las dos ramas, o None si esta fuera del alcance."""
    import math
    r2 = x * x + y * y
    c2 = (r2 - L1_MM ** 2 - L2_MM ** 2) / (2 * L1_MM * L2_MM)
    if abs(c2) > 1:
        return None
    sol = []
    for sg in (1, -1):
        s2 = sg * math.sqrt(1 - c2 * c2)
        t2 = math.atan2(s2, c2)
        t1 = math.atan2(y, x) - math.atan2(L2_MM * s2, L1_MM + L2_MM * c2)
        sol.append((math.degrees(t1), math.degrees(t2)))
    return sol


def calibrar_mesa(cam, aviso, vaso, frente_mm, izq_mm):
    """Usa una base alineada con el robot y medida con regla para hallar pixel -> mm del robot."""
    import json
    import cv2
    import numpy as np
    calib = cargar_calibracion()
    if not calib:
        aviso("Primero calibra la lente (pasos 1 y 2).")
        return
    ida, idb = BASES[vaso]
    aviso(f"Calibrando mesa con {vaso}: centro en x={frente_mm:.0f} mm (frente), "
          f"y={izq_mm:+.0f} mm (+ = izquierda del robot). Mantenla quieta...")
    acum = {ida: [], idb: []}
    ultimo, t0 = -1, time.time()
    while time.time() - t0 < 3.0:
        n, img = cam.leer()
        if img is None or n == ultimo:
            time.sleep(0.02)
            continue
        ultimo = n
        m = detectar_marcadores(img, calib)
        for i in (ida, idb):
            if i in m:
                acum[i].append(m[i])
    if not acum[ida] or not acum[idb]:
        aviso(f"No se vieron los dos marcadores de {vaso} (ID {ida} y {idb}). "
              "Revisa que la base se vea completa en 'Ver camara'.")
        return
    img_pts = np.vstack([np.mean(acum[ida], 0), np.mean(acum[idb], 0)])
    base_pts = np.vstack([esquinas_locales(True), esquinas_locales(False)])
    robot_pts = base_pts + np.array([frente_mm, izq_mm])     # base alineada: Xb = x, Yb = y
    H, _ = cv2.findHomography(img_pts, robot_pts, 0)
    err = np.linalg.norm(pix_a_mm(H, img_pts) - robot_pts, axis=1)
    ca, cb = img_pts[:4].mean(0), img_pts[4:].mean(0)
    sep = np.linalg.norm(pix_a_mm(H, [ca])[0] - pix_a_mm(H, [cb])[0])
    px_mm = np.linalg.norm(ca - cb) / (2 * OFFSET_MM)
    Path(ARCHIVO_MESA).write_text(json.dumps({
        "H": H.tolist(), "vaso": vaso, "frente_mm": frente_mm, "izquierda_mm": izq_mm,
        "px_por_mm": px_mm, "fecha": time.strftime("%Y-%m-%d %H:%M")}, indent=2))
    aviso(f"Mesa calibrada: {px_mm:.2f} px/mm ({1 / px_mm:.2f} mm por pixel), "
          f"error en las esquinas {err.mean():.2f} mm (max {err.max():.2f}).")
    if abs(sep - 2 * OFFSET_MM) > 3:
        aviso(f"Ojo: los marcadores salen a {sep:.1f} mm entre si (deberian ser 150).")
    aviso("Guardado en mesa_calibracion.json. Ahora usa '4. Ver vasos'.")


def calcular_vasos(img, calib, H):
    """Lista de bases vistas en la imagen con su centro en mm del robot."""
    import numpy as np
    m = detectar_marcadores(img, calib)
    vasos = []
    for vaso, (ida, idb) in BASES.items():
        centros = []
        for i, arriba in ((ida, True), (idb, False)):
            if i not in m:
                continue
            c = pix_a_mm(H, m[i])                        # 4 esquinas en mm del robot
            eje = (c[0] + c[1]) / 2 - (c[3] + c[2]) / 2  # de abajo hacia arriba de la hoja
            eje /= np.linalg.norm(eje)
            centros.append(c.mean(0) - eje * OFFSET_MM * (1 if arriba else -1))
        if not centros:
            continue
        x, y = np.mean(centros, 0)
        sol = inversa(x, y)
        vasos.append({"vaso": vaso, "x_mm": round(float(x), 1), "y_mm": round(float(y), 1),
                      "r_mm": round(float(np.hypot(x, y)), 1), "alcanzable": sol is not None,
                      "theta1_deg": round(sol[0][0], 2) if sol else None,
                      "theta2_deg": round(sol[0][1], 2) if sol else None})
    return vasos


def ver_vasos(cam, aviso=print):
    """Muestra cada base detectada con su posicion en mm respecto al hombro y los angulos."""
    import json
    import cv2
    import numpy as np
    calib, H = cargar_calibracion(), cargar_mesa()
    if not calib or H is None:
        aviso("Falta calibrar la lente o la mesa (pasos 1-3).")
        return
    Hinv = np.linalg.inv(H)
    K, dist, _ = calib
    nombre = "DrinkBot - Vasos  (s = foto, q = salir)"
    cv2.namedWindow(nombre)
    ultimo, t_json = -1, 0.0
    os.makedirs("fotos", exist_ok=True)

    def a_pantalla(p_mm):
        """mm del robot -> pixel de la imagen original (con distorsion) para dibujar."""
        q = pix_a_mm(Hinv, p_mm).reshape(-1, 1, 2)
        nrm = cv2.undistortPoints(q, K, np.zeros(5))                 # a coordenadas normalizadas
        p3 = cv2.convertPointsToHomogeneous(nrm).reshape(-1, 3)
        img_pts, _ = cv2.projectPoints(p3, np.zeros(3), np.zeros(3), K, dist)
        return img_pts.reshape(-1, 2)

    while True:
        n, img = cam.leer()
        k = cv2.waitKey(15) & 0xFF
        if k == ord("q") or not ventana_abierta(nombre):
            break
        if img is None or n == ultimo:
            continue
        ultimo = n
        vista = img.copy()
        vasos = calcular_vasos(img, calib, H)
        for v in vasos:
            vaso, x, y, r = v["vaso"], v["x_mm"], v["y_mm"], v["r_mm"]
            sol = inversa(x, y)
            px = a_pantalla([[x, y]])[0].astype(int)
            color = (0, 220, 0) if sol else (0, 0, 255)
            cv2.drawMarker(vista, tuple(int(v) for v in px), color, cv2.MARKER_CROSS, 30, 3)
            txt = f"{vaso}: x={x:.0f} y={y:+.0f} mm  r={r:.0f}"
            txt2 = (f"th1={sol[0][0]:.1f}  th2={sol[0][1]:.1f} deg" if sol else "FUERA DE ALCANCE")
            cv2.putText(vista, txt, (int(px[0]) + 18, int(px[1]) - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
            cv2.putText(vista, txt2, (int(px[0]) + 18, int(px[1]) + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
        o = a_pantalla([[0, 0], [60, 0], [0, 60]])
        if np.all(np.isfinite(o)):
            o = o.astype(int)
            cv2.arrowedLine(vista, tuple(o[0]), tuple(o[1]), (60, 60, 255), 2)
            cv2.arrowedLine(vista, tuple(o[0]), tuple(o[2]), (255, 120, 60), 2)
            cv2.putText(vista, "hombro", tuple(o[0] + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        cv2.putText(vista, f"vasos: {len(vasos)}   (x rojo = frente, y azul = izquierda)",
                    (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        cv2.imshow(nombre, vista)
        if time.time() - t_json > 0.5:
            Path(ARCHIVO_VASOS).write_text(json.dumps({"t": time.time(), "vasos": vasos}, indent=1))
            t_json = time.time()
        if k == ord("s"):
            f = os.path.join("fotos", f"vasos_{int(time.time() * 1000)}.jpg")
            cv2.imwrite(f, vista)
            aviso(f"Foto guardada en {f}")
            for v in vasos:
                aviso(f"  {v['vaso']}: x={v['x_mm']} y={v['y_mm']} mm, r={v['r_mm']} mm, "
                      f"th1={v['theta1_deg']} th2={v['theta2_deg']}")
    cv2.destroyAllWindows()


# ======================= Robot: enviar la posicion al ESP32 de los motores =======================
ROBOT = {"ip": "drinkbot-robot.local", "dosis_ms": 3000}
_servir_lock = threading.Lock()
ESTADO_WEB = {"mensaje": "listo", "vasos": []}


def robot_get(ruta, espera=3, **params):
    r = http().get(f"http://{ROBOT['ip']}/{ruta}", params=params, timeout=espera)
    try:
        return r.json()
    except Exception:
        return {"ok": False, "error": f"respuesta {r.status_code}"}


def esperar_robot(limite=60):
    t0 = time.time()
    while time.time() - t0 < limite:
        time.sleep(0.4)
        try:
            e = robot_get("estado")
        except Exception:
            continue
        if not e.get("ocupado"):
            if e.get("fase") == "fallo":
                raise RuntimeError(f"el robot se detuvo: {e.get('error')}")
            return True
    return False


def vasos_actuales(cam):
    """Detecta las bases en el cuadro mas reciente de la camara."""
    calib, H = cargar_calibracion(), cargar_mesa()
    if not calib or H is None:
        raise RuntimeError("falta calibrar la lente o la mesa")
    n, img = cam.leer()
    if img is None:
        raise RuntimeError("la camara no esta enviando imagen")
    return calcular_vasos(img, calib, H)


def servir(cam, cuales, aviso=print):
    """cuales: lista de nombres ('VASO 1', 'VASO 2') o None para todos los que se vean."""
    if not _servir_lock.acquire(blocking=False):
        aviso("El robot ya esta sirviendo.")
        return
    try:
        vasos = vasos_actuales(cam)
        ESTADO_WEB["vasos"] = vasos
        if cuales:
            vasos = [v for v in vasos if v["vaso"] in cuales]
        if not vasos:
            aviso("No veo esa base en la camara.")
            ESTADO_WEB["mensaje"] = "no se ve la base"
            return
        for v in vasos:
            if not v["alcanzable"]:
                aviso(f"{v['vaso']} esta fuera del alcance (r = {v['r_mm']} mm).")
                continue
            ESTADO_WEB["mensaje"] = f"sirviendo {v['vaso']}"
            aviso(f"Enviando {v['vaso']} al robot: x={v['x_mm']} y={v['y_mm']} mm")
            r = robot_get("servir", x=v["x_mm"], y=v["y_mm"], ms=ROBOT["dosis_ms"])
            if not r.get("ok"):
                aviso(f"El robot respondio: {r.get('error')}")
                continue
            aviso(f"  angulos: hombro {r.get('t1')}  codo {r.get('t2')}")
            if not esperar_robot():
                aviso("El robot no termino a tiempo.")
                break
        aviso("Listo.")
        ESTADO_WEB["mensaje"] = "listo"
    except Exception as e:
        aviso(f"No se pudo hablar con el robot en {ROBOT['ip']}: {e}")
        ESTADO_WEB["mensaje"] = "sin conexion con el robot"
    finally:
        _servir_lock.release()


PAGINA_CEL = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>DrinkBot</title>
<style>body{margin:0;font-family:system-ui,sans-serif;background:#0f0d12;color:#f2eef6;padding:20px}
h1{font-size:28px;margin:0 0 4px}p{color:#b4aebe}button{display:block;width:100%;margin:12px 0;padding:22px;
font-size:22px;font-weight:700;border:0;border-radius:16px;color:#fff;background:#b0156e}
button.t{background:#6a2fa0}button.x{background:#a61b35}#e{font-size:18px;color:#ff6bb5;min-height:24px}
li{margin:4px 0}</style></head><body><h1>DrinkBot</h1><p id="e">...</p>
<button onclick="s('VASO 1')">Servir vaso 1</button><button onclick="s('VASO 2')">Servir vaso 2</button>
<button class="t" onclick="s('')">Servir todos</button><button class="x" onclick="fetch('/api/parar')">Parar</button>
<p>Vasos que ve la camara:</p><ul id="v"></ul>
<script>function s(v){fetch('/api/servir?vaso='+encodeURIComponent(v))}
async function a(){try{const r=await (await fetch('/api/estado')).json();document.getElementById('e').textContent=r.mensaje;
document.getElementById('v').innerHTML=r.vasos.map(v=>'<li>'+v.vaso+': '+v.x_mm+', '+v.y_mm+' mm'+(v.alcanzable?'':' (fuera de alcance)')+'</li>').join('')||'<li>ninguno</li>'}catch(e){}}
setInterval(a,1000);a()</script></body></html>"""


def iniciar_web(obtener_cam, aviso, puerto=8080):
    """Pagina para el celular: http://IP-DE-LA-PC:8080"""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import urlparse, parse_qs
    import json

    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _enviar(self, cuerpo, tipo="application/json"):
            datos = cuerpo.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", tipo + "; charset=utf-8")
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            cam = obtener_cam()
            if u.path == "/":
                return self._enviar(PAGINA_CEL, "text/html")
            if u.path == "/api/estado":
                if cam and not _servir_lock.locked():
                    try:
                        ESTADO_WEB["vasos"] = vasos_actuales(cam)
                    except Exception as e:
                        ESTADO_WEB["mensaje"] = str(e)
                return self._enviar(json.dumps(ESTADO_WEB))
            if u.path == "/api/servir":
                if not cam:
                    return self._enviar('{"ok":false,"error":"sin camara"}')
                v = q.get("vaso", [""])[0]
                threading.Thread(target=servir, args=(cam, [v] if v else None, aviso), daemon=True).start()
                return self._enviar('{"ok":true}')
            if u.path == "/api/parar":
                try:
                    robot_get("parar")
                except Exception:
                    pass
                return self._enviar('{"ok":true}')
            self.send_response(404)
            self.end_headers()

    srv = ThreadingHTTPServer(("0.0.0.0", puerto), Manejador)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    aviso(f"Pagina para el celular: http://{ip_local()}:{puerto}  (mismo WiFi)")
    return srv


# ======================= Ventana principal =======================
def main():
    import tkinter as tk
    from tkinter import messagebox

    faltan = []
    for mod, pip in (("cv2", "opencv-contrib-python"), ("numpy", "numpy"), ("requests", "requests")):
        try:
            __import__(mod)
        except ImportError:
            faltan.append(pip)
    if faltan:
        tk.Tk().withdraw()
        messagebox.showerror("Faltan librerias",
                             "Instala en una pantalla negra (cmd):\n\npip install " + " ".join(faltan))
        return

    estado = {"cam": None, "ocupado": False}
    raiz = tk.Tk()
    raiz.title("DrinkBot Vision")
    raiz.geometry("1000x640")
    raiz.configure(bg="#111111")

    tk.Label(raiz, text="DrinkBot Vision", fg="#e0e0e0", bg="#111111",
             font=("Segoe UI", 16, "bold")).pack(pady=(12, 2))
    lbl_cam = tk.Label(raiz, text="Camara: buscando...", fg="#c0c0c0", bg="#111111",
                       font=("Segoe UI", 10))
    lbl_cam.pack()
    lbl_cal = tk.Label(raiz, text="", fg="#c0c0c0", bg="#111111", font=("Segoe UI", 10))
    lbl_cal.pack(pady=(0, 8))

    registro = tk.Text(raiz, height=8, bg="#1e1e1e", fg="#d0d0d0", relief="flat",
                       font=("Consolas", 9))

    def aviso(msg):
        def poner():
            registro.insert("end", msg + "\n")
            registro.see("end")
        raiz.after(0, poner)
        print(msg)

    def actualizar_calib():
        c = cargar_calibracion()
        lbl_cal.config(text=f"Calibracion de lente: lista (RMS {c[2]:.3f} px)" if c
                       else "Calibracion de lente: pendiente")

    def conectar():
        def tarea():
            raiz.after(0, lambda: lbl_cam.config(text="Camara: buscando...", fg="#c0c0c0"))
            ip = buscar_camara(aviso)
            if ip:
                if estado["cam"]:
                    estado["cam"].detener()
                estado["cam"] = Camara(ip).iniciar()
                aviso(f"Camara encontrada en {ip}")
                raiz.after(0, lambda: lbl_cam.config(text=f"Camara: conectada ({ip})", fg="#5fd38d"))
            else:
                aviso("No se encontro la camara. Revisa que este encendida y que la PC "
                      "este en el mismo WiFi/hotspot. Si sabes la IP, escribela abajo en "
                      "'IP manual' y presiona 'Usar'.")
                raiz.after(0, lambda: lbl_cam.config(text="Camara: no encontrada", fg="#e05a6a"))
        threading.Thread(target=tarea, daemon=True).start()

    def con_camara(funcion):
        def envoltura():
            if estado["ocupado"]:
                return
            if not estado["cam"]:
                messagebox.showwarning("Sin camara", "Primero hay que encontrar la camara.")
                return
            estado["ocupado"] = True
            try:
                funcion(estado["cam"], aviso)
            except Exception as e:
                aviso(f"Error: {e}")
            finally:
                estado["ocupado"] = False
        return envoltura

    def calcular():
        rms = calcular_calibracion(aviso)
        actualizar_calib()
        if rms is not None and hasattr(os, "startfile"):
            os.startfile("comparacion_distorsion.jpg")

    def borrar_fotos():
        fotos = glob.glob(os.path.join(CARPETA_CALIB, "*.jpg"))
        if fotos and messagebox.askyesno("Borrar", f"Borrar las {len(fotos)} fotos del tablero?"):
            for f in fotos:
                os.remove(f)
            aviso("Fotos del tablero borradas.")

    def abrir_carpeta():
        if hasattr(os, "startfile"):
            os.startfile(str(BASE))

    estilo = dict(width=34, bg="#8b1a8b", fg="white", activebackground="#b0207a",
                  activeforeground="white", relief="flat", font=("Segoe UI", 10, "bold"), pady=4)
    chico = dict(estilo, width=16, bg="#444444", activebackground="#666666")
    columnas = tk.Frame(raiz, bg="#111111")
    columnas.pack()
    marco = tk.Frame(columnas, bg="#111111")
    marco.pack(side="left", anchor="n", padx=8)
    marco2 = tk.Frame(columnas, bg="#111111")
    marco2.pack(side="left", anchor="n", padx=8)
    tk.Button(marco, text="Ver camara", command=con_camara(ver_camara), **estilo).pack(pady=3)
    tk.Button(marco, text="1. Tomar fotos del tablero",
              command=con_camara(tomar_fotos_tablero), **estilo).pack(pady=3)
    tk.Button(marco, text="2. Calcular calibracion", command=calcular, **estilo).pack(pady=3)

    # --- Calibracion de la mesa ---
    mesa = tk.Frame(marco2, bg="#1a1a1a", padx=6, pady=4)
    mesa.pack(pady=(6, 3), fill="x")
    etq = dict(fg="#c0c0c0", bg="#1a1a1a", font=("Segoe UI", 9))
    tk.Label(mesa, text="Base medida con regla:", **etq).grid(row=0, column=0, sticky="w")
    var_vaso = tk.StringVar(value="VASO 2")
    tk.OptionMenu(mesa, var_vaso, *BASES.keys()).grid(row=0, column=1, columnspan=2, sticky="w")
    tk.Label(mesa, text="Al frente desde la marca del borde (cm):", **etq).grid(row=1, column=0, sticky="w")
    e_frente = tk.Entry(mesa, width=7); e_frente.grid(row=1, column=1, sticky="w")
    tk.Label(mesa, text="Borde -> eje del hombro (cm):", **etq).grid(row=2, column=0, sticky="w")
    e_borde = tk.Entry(mesa, width=7); e_borde.insert(0, "6.5"); e_borde.grid(row=2, column=1, sticky="w")
    tk.Label(mesa, text="Al costado (cm):", **etq).grid(row=3, column=0, sticky="w")
    e_lado = tk.Entry(mesa, width=7); e_lado.grid(row=3, column=1, sticky="w")
    var_lado = tk.StringVar(value="derecha")
    tk.OptionMenu(mesa, var_lado, "derecha", "izquierda").grid(row=3, column=2, sticky="w")
    tk.Label(mesa, text="(lado visto MIRANDO HACIA EL ROBOT)", **etq).grid(row=4, column=0, columnspan=3, sticky="w")

    def num(e):
        return float(e.get().strip().replace(",", "."))

    def calibrar_mesa_btn(cam, aviso):
        try:
            frente = (num(e_frente) + num(e_borde)) * 10
            lado = num(e_lado) * 10
        except ValueError:
            aviso("Escribe las medidas en cm (por ejemplo 10 y 6.6).")
            return
        # mirando hacia el robot, tu derecha es la izquierda del robot (y positiva)
        izq = lado if var_lado.get() == "derecha" else -lado
        calibrar_mesa(cam, aviso, var_vaso.get(), frente, izq)

    tk.Button(marco2, text="3. Calibrar mesa", command=con_camara(calibrar_mesa_btn), **estilo).pack(pady=3)
    tk.Button(marco2, text="4. Ver vasos", command=con_camara(ver_vasos), **estilo).pack(pady=3)

    # --- Robot ---
    fr = tk.Frame(marco2, bg="#1a1a1a", padx=6, pady=4)
    fr.pack(pady=(6, 3), fill="x")
    tk.Label(fr, text="Robot (IP o nombre):", **etq).grid(row=0, column=0, sticky="w")
    e_robot = tk.Entry(fr, width=20); e_robot.insert(0, ROBOT["ip"]); e_robot.grid(row=0, column=1, sticky="w")
    tk.Label(fr, text="Tiempo de bomba (s):", **etq).grid(row=1, column=0, sticky="w")
    e_dosis = tk.Entry(fr, width=7); e_dosis.insert(0, "3"); e_dosis.grid(row=1, column=1, sticky="w")

    def leer_robot():
        ROBOT["ip"] = e_robot.get().strip().replace("http://", "").strip("/") or ROBOT["ip"]
        try:
            ROBOT["dosis_ms"] = int(float(e_dosis.get().replace(",", ".")) * 1000)
        except ValueError:
            pass

    def en_hilo(funcion):
        def f():
            leer_robot()
            threading.Thread(target=funcion, daemon=True).start()
        return f

    def probar_robot():
        try:
            e = robot_get("estado")
            aviso(f"Robot OK: fase {e.get('fase')}, calibrado {e.get('calibrado')}, hombro {e.get('t1')} deg, "
                  f"codo {e.get('t2')} deg, boquilla x={e.get('x')} y={e.get('y')} mm"
                  + (f" | {e['error']}" if e.get('error') else ""))
        except Exception as ex:
            aviso(f"No responde el robot en {ROBOT['ip']}: {ex}")

    def rearmar_robot():
        try:
            e = robot_get("armar")
            aviso(f"Robot: fase {e.get('fase')}, calibrado {e.get('calibrado')}, encoders {e.get('encoders')} "
                  f"{('- ' + e['error']) if e.get('error') else ''}")
        except Exception as ex:
            aviso(f"No responde el robot: {ex}")

    def servir_btn(cuales):
        def f():
            if not estado["cam"]:
                aviso("Primero hay que encontrar la camara.")
                return
            servir(estado["cam"], cuales, aviso)
        return en_hilo(f)

    fila_r = tk.Frame(marco2, bg="#111111"); fila_r.pack(pady=3)
    tk.Button(fila_r, text="Probar robot", command=en_hilo(probar_robot), **chico).pack(side="left", padx=2)
    tk.Button(fila_r, text="Rearmar robot", command=en_hilo(rearmar_robot), **chico).pack(side="left", padx=2)
    fila_s = tk.Frame(marco2, bg="#111111"); fila_s.pack(pady=3)
    tk.Button(fila_s, text="Servir VASO 1", command=servir_btn(["VASO 1"]), **dict(estilo, width=16)).pack(side="left", padx=2)
    tk.Button(fila_s, text="Servir VASO 2", command=servir_btn(["VASO 2"]), **dict(estilo, width=16)).pack(side="left", padx=2)
    tk.Button(marco2, text="Servir todos", command=servir_btn(None), **estilo).pack(pady=3)
    tk.Button(marco2, text="PARAR", command=en_hilo(lambda: robot_get("parar")),
              **dict(estilo, bg="#a61b35")).pack(pady=3)
    fila = tk.Frame(marco, bg="#111111")
    fila.pack(pady=3)
    tk.Button(fila, text="Buscar camara", command=conectar, **chico).pack(side="left", padx=2)
    tk.Button(fila, text="Abrir carpeta", command=abrir_carpeta, **chico).pack(side="left", padx=2)
    tk.Button(marco, text="Borrar fotos del tablero", command=borrar_fotos,
              **dict(chico, width=34)).pack(pady=3)
    fila_ip = tk.Frame(marco, bg="#111111")
    fila_ip.pack(pady=(6, 0))
    tk.Label(fila_ip, text="IP manual:", fg="#c0c0c0", bg="#111111",
             font=("Segoe UI", 9)).pack(side="left")
    entrada_ip = tk.Entry(fila_ip, width=16, font=("Segoe UI", 10))
    entrada_ip.pack(side="left", padx=4)

    def usar_ip():
        ip = entrada_ip.get().strip().replace("http://", "").strip("/")
        if not ip:
            return

        def tarea():
            aviso(f"Probando {ip} ...  (redes de esta PC: {', '.join(ips_locales()) or 'ninguna'})")
            ok, motivo = probar_ip(ip, 4)
            if ok:
                Path(ARCHIVO_IP).write_text(ip)
                if estado["cam"]:
                    estado["cam"].detener()
                estado["cam"] = Camara(ip).iniciar()
                aviso(f"Camara conectada en {ip} (queda guardada para la proxima vez)")
                raiz.after(0, lambda: lbl_cam.config(text=f"Camara: conectada ({ip})", fg="#5fd38d"))
            else:
                aviso(f"{ip}: {motivo}")
                aviso(f"Prueba abrir http://{ip} en el navegador para comparar.")
        threading.Thread(target=tarea, daemon=True).start()

    tk.Button(fila_ip, text="Usar", command=usar_ip,
              **dict(chico, width=6)).pack(side="left")
    registro.pack(fill="both", expand=True, padx=10, pady=10)

    actualizar_calib()
    conectar()
    try:
        iniciar_web(lambda: estado["cam"], aviso)
    except Exception as ex:
        aviso(f"No se pudo abrir la pagina del celular: {ex}")

    def cerrar():
        if estado["cam"]:
            estado["cam"].detener()
        raiz.destroy()

    raiz.protocol("WM_DELETE_WINDOW", cerrar)
    raiz.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        try:
            import tkinter as tk
            from tkinter import messagebox
            tk.Tk().withdraw()
            messagebox.showerror("DrinkBot Vision", f"Error al iniciar:\n{e}")
        except Exception:
            print("Error:", e)
            input("Enter para salir")
