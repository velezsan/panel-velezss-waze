#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Escáner de segmentos sin nombre en Waze (México).
Consulta la API pública del Waze Map Editor (la misma que usa el modo
práctica, sin necesidad de iniciar sesión), recorre el país en una malla
de celdas y guarda los segmentos sin nombre en docs/data/ para que la
página web (GitHub Pages) los muestre.

Uso:
  python scanner/scan.py --modo test               # zona de prueba (Guadalajara centro)
  python scanner/scan.py --modo completo --minutos 240
"""
import argparse
import gzip
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
import unicodedata
import zlib
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

try:
    import requests
except ImportError:
    print("Falta la librería 'requests' (pip install requests)", file=sys.stderr)
    sys.exit(1)

# reglas de los places (ortografía y sin dirección): viven en places.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from places import (fix_grammar, necesita_correccion, siglas_aplastadas,
                    es_punto_que_debe_ser_area,
                    SIN_CALLE_EXENTAS, ALLOWED, KEEP_AS_IS, RESPETAR_FORMA,
                    NO_SON_SIGLAS, es_excepcion_de_acento)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE, "scanner", "config.json")
GEOJSON_PATH = os.path.join(BASE, "scanner", "mx_estados.geojson")
# La memoria va comprimida: sin comprimir ya rondaba el tope de 100 MB por archivo de GitHub.
STATE_PATH = os.path.join(BASE, "state", "scan_state.json.gz")
LASTRUN_PATH = os.path.join(BASE, "state", "last_run.json")
DEBUG_PATH = os.path.join(BASE, "state", "debug_ultimo_error.txt")
DATA_DIR = os.path.join(BASE, "docs", "data")
ESTADOS_DIR = os.path.join(DATA_DIR, "estados")
CANDADOS_DIR = os.path.join(DATA_DIR, "candados")
PASES_DIR = os.path.join(DATA_DIR, "pases")
COMENTARIOS_DIR = os.path.join(DATA_DIR, "comentarios")
ORTOGRAFIA_DIR = os.path.join(DATA_DIR, "ortografia")
VELOCIDADES_DIR = os.path.join(DATA_DIR, "velocidades")
ANCHO_DIR = os.path.join(DATA_DIR, "ancho")
ROJOS_DIR = os.path.join(DATA_DIR, "rojos")
SINVEL_DIR = os.path.join(DATA_DIR, "sinvel")
CAMARAS_DIR = os.path.join(DATA_DIR, "camaras")
VENCIDAS_DIR = os.path.join(DATA_DIR, "vencidas")
PLACES_DIR = os.path.join(DATA_DIR, "places")
PALABRAS_PATH = os.path.join(BASE, "scanner", "palabras_mal_escritas.json")

# Servidores del WME. México vive en el entorno "row" (Rest of World).
# El parámetro sandbox=true es el que usa el modo práctica: permite leer
# los datos del mapa sin iniciar sesión.
ENDPOINTS = {
    "row": "https://www.waze.com/row-Descartes/app/Features",
    "usa": "https://www.waze.com/Descartes/app/Features",
}
ORDEN_ENTORNOS = ("row", "usa")
EDITOR_PAGES = {
    "usa": "https://www.waze.com/editor?env=usa",
    "row": "https://www.waze.com/editor?env=row",
}

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"),
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "es-MX,es;q=0.9,en;q=0.8",
    "Referer": "https://www.waze.com/editor",
    "X-Requested-With": "XMLHttpRequest",
}

# Tipos de vía que DEBEN tener nombre (los demás pueden ir sin nombre):
# 1 Calle (ST), 2 Avenida principal (PS)
ROAD_TYPE_NAMES = {
    1: "Calle", 2: "Avenida principal", 3: "Autopista", 4: "Rampa",
    5: "Sendero peatonal", 6: "Carretera mayor", 7: "Carretera menor",
    8: "Terracería", 10: "Andador", 15: "Ferry", 16: "Escaleras",
    17: "Camino privado", 18: "Vía de tren", 19: "Pista de aterrizaje",
    20: "Camino de estacionamiento", 22: "Callejón",
}

BBOX_PRUEBA = [-103.43, 20.655, -103.28, 20.695]  # Guadalajara centro (triple)

# Línea fronteriza México-EUA (aprox). Cerca de ella hay una franja cuyos
# datos viven en el servidor NA; esas celdas se verifican contra ambos.
FRONTERA_USA = [
    (-117.13, 32.54), (-114.72, 32.72), (-111.07, 31.33), (-108.21, 31.33),
    (-108.21, 31.78), (-106.53, 31.79), (-104.92, 30.61), (-104.40, 29.57),
    (-103.11, 29.03), (-102.40, 29.85), (-101.40, 29.77), (-100.96, 29.35),
    (-99.51, 27.60), (-99.11, 26.42), (-98.20, 26.06), (-97.14, 25.87),
]


def distancia_a_frontera(lon, lat):
    """Distancia aproximada (en grados) del punto a la frontera con EUA."""
    best = 1e9
    for (x1, y1), (x2, y2) in zip(FRONTERA_USA, FRONTERA_USA[1:]):
        dx, dy = x2 - x1, y2 - y1
        den = dx * dx + dy * dy
        t = 0.0 if den == 0 else max(0.0, min(1.0, ((lon - x1) * dx + (lat - y1) * dy) / den))
        px, py = x1 + t * dx, y1 + t * dy
        d = ((lon - px) ** 2 + (lat - py) ** 2) ** 0.5
        if d < best:
            best = d
    return best

# ------------------------------------------------------------- INEGI (GAIA)
# Réplica de la consulta del script "WME INEGI GAIA": WMS GetFeatureInfo
# sobre la capa de vialidades c112, en hasta 5 puntos del segmento.
INEGI_WMS = "https://gaia.inegi.org.mx/NLB/tunnel/wms/wms61"
INEGI_LAYER = "c112"
# Celdas que fallan al pedirlas al WME: cuánto esperar antes de reintentarlas
# y cuántos intentos se hacen dentro de una misma corrida.
ESPERA_REINTENTO = 600
MAX_INTENTOS = 3
# Tope de celdas rezagadas que se recogen al arrancar, para que una corrida no
# se vaya entera en reintentos si alguna vez se acumulan muchas.
MAX_REZAGADAS = 200

INEGI_DELTA = 0.00004

BLACKLIST_INEGI = {
    "calle", "calles", "avenida", "av", "privada", "priv", "cda", "cerrada",
    "retorno", "andador", "vialidad", "vialidades", "no", "si", "null", "s/n",
    "sin nombre", "callejón", "bulevar", "boulevard", "blvd", "camino",
    "carretera", "autopista", "periférico", "circuito", "viaducto", "calzada",
    "prolongación", "diagonal", "paseo", "0", "1",
    "mapserver", "inegi", "nombre", "nomvial", "tipovial", "texto",
    "objectid", "shape", "length", "cvegeo", "shape_length",
    "the_geom", "cve_mun", "cve_loc", "cve_ent", "ambito", "ninguno",
}

RE_TH_TD = re.compile(r"<th[^>]*>([\s\S]*?)</th>\s*<td[^>]*>([\s\S]*?)</td>", re.I)
RE_TD = re.compile(r"<td[^>]*>([\s\S]*?)</td>", re.I)
RE_TAGS = re.compile(r"<[^>]+>")

_MINUSCULAS = {"de", "del", "la", "las", "los", "el", "en", "y", "a", "e", "o", "u"}


def _title_case(texto):
    """Réplica de toTitleCase de GAIA (minúsculas conectoras, romanos en alta)."""
    palabras = texto.lower().split()
    out = []
    for i, w in enumerate(palabras):
        if i > 0 and w in _MINUSCULAS:
            out.append(w)
        elif re.fullmatch(r"[ivxlcdm]{2,7}", w):
            out.append(w.upper())
        else:
            out.append(w[:1].upper() + w[1:])
    return " ".join(out)


# número, guion y UNA sola letra: la letra va en mayúscula ("Calle 18-a" → "Calle 18-A")
_RE_NUM_LETRA = re.compile(r"(?<!\w)(\d+)-([a-zñ])(?!\w)")


def corregir_sufijo_letra(nombre):
    """Pone en mayúscula la letra de "18-a", "31-b", "45-d"… y nada más.

    Solo cuando es un número suelto, guion y una sola letra: "Campeche-mérida",
    "Ex-hacienda" o "18-bis" se quedan como vienen.
    """
    if not nombre or "-" not in nombre:
        return nombre
    return _RE_NUM_LETRA.sub(lambda m: m.group(1) + "-" + m.group(2).upper(), nombre)


def _normalizar_nombre(nombre):
    """Réplica de normalizeStreetName de GAIA ("31"→"Calle 31", Avenida→Av., etc.)."""
    if not nombre:
        return nombre
    t = nombre.strip()
    t = re.sub(r"^C\.?\s+", "", t, flags=re.I)
    t = re.sub(r"^Avenida\b", "Av.", t, flags=re.I)
    t = re.sub(r"^Boulevard\b", "Blvd.", t, flags=re.I)
    t = re.sub(r"\bGeneral\b", "Gral.", t, flags=re.I)
    t = re.sub(r"\bPriv\.?\b", "Privada", t, flags=re.I)
    t = re.sub(r"^(\d+)(?:ta|da|ra|va|na|ma)\.?\b", r"\1a.", t, flags=re.I)
    t = re.sub(r"^(\d+)(?:to|do|ro|vo|no|mo|er)\.?\b", r"\1o.", t, flags=re.I)
    if not re.match(r"^\d", t):
        return t
    if re.match(r"^\d+[ao]\.\s", t) or re.fullmatch(r"\d+[ao]\.", t):
        return t
    m = re.match(r"^(\d+-[A-Za-z0-9]*)\s*(.*)$", t) or re.match(r"^(\d+)\s*(.*)$", t)
    if not m:
        return t
    num, resto = m.group(1), (m.group(2) or "").strip()
    if re.match(r"^de\b", resto, flags=re.I):
        return t
    if not resto:
        return "Calle " + num
    return "Calle " + num + " " + resto


def _limpiar_valor(val, nombres, vistos):
    """Réplica de addClean de GAIA: filtra IDs, coordenadas y palabras basura."""
    if not val or len(val) > 100:
        return
    v = val.strip()
    if re.match(r"^\d+\.\d{4,}", v):
        return  # coordenadas
    if re.fullmatch(r"\d{4,}", v):
        return  # IDs numéricos largos
    if re.fullmatch(r"\d+\s+[A-Za-z]", v) and int(re.match(r"^\d+", v).group()) > 999:
        return
    if v.lower() in BLACKLIST_INEGI:
        return
    if re.search(r"mapserver|inegi|objectid|shape_len|cvegeo", v, flags=re.I):
        return
    limpio = corregir_sufijo_letra(_normalizar_nombre(_title_case(v)))
    if not limpio or len(limpio) < 2:
        return
    if re.fullmatch(r"[A-Za-z]{1,3}\d+", limpio):
        return  # códigos tipo "A1"
    m = re.match(r"^Calle (\d+)", limpio)
    if m and int(m.group(1)) > 999:
        return
    if limpio.lower() not in vistos:
        vistos.add(limpio.lower())
        nombres.append(limpio)


def parse_wms(html):
    """Réplica de parseWMS de GAIA: extrae nombres de vialidad del HTML."""
    if not html or len(html) < 30:
        return []
    nombres, vistos = [], set()
    for m in RE_TH_TD.finditer(html):
        header = RE_TAGS.sub("", m.group(1)).strip().lower()
        val = RE_TAGS.sub("", m.group(2)).strip()
        if (header in ("nomvial", "nombre", "nom_calle", "nombre_vialidad", "nom_vial")
                or re.search(r"vial", header, flags=re.I)
                or re.match(r"^nom_?v", header, flags=re.I)
                or re.match(r"^nombre", header, flags=re.I)):
            _limpiar_valor(val, nombres, vistos)
    if not nombres:
        for m in RE_TD.finditer(html):
            _limpiar_valor(RE_TAGS.sub("", m.group(1)).strip(), nombres, vistos)
    # si un nombre es prefijo de otro más largo, gana el más específico
    filtrados = []
    for f, nf in enumerate(nombres):
        es_prefijo = any(
            g != f and ng.lower().startswith(nf.lower()) and len(ng) > len(nf)
            for g, ng in enumerate(nombres)
        )
        if not es_prefijo:
            filtrados.append(nf)
    return filtrados


# etiquetas que usa el INEGI cuando no tiene el nombre de la vialidad
_RE_SIN_NOMBRE = re.compile(
    r"ninguno|sin nombre|no disponible|no aplica|"
    r"n\s?/\s?[ad]|n\s?\.?\s?d\s?\.?|s\s?/\s?[dn]",
    flags=re.I)


def _nombre_invalido(n):
    return bool(_RE_SIN_NOMBRE.fullmatch((n or "").strip()))


def puntos_consulta(coords):
    """Réplica de getQueryPoints: inicio, ¼, mitad, ¾ y fin de la geometría."""
    n = len(coords)
    if n == 0:
        return []
    if n == 1:
        return [coords[0]]
    indices = [0]
    if n > 2:
        indices.append(int(n * 0.25))
    indices.append(int(n * 0.5))
    if n > 2:
        indices.append(int(n * 0.75))
    indices.append(n - 1)
    unicos, vistos = [], set()
    for i in indices:
        i = min(i, n - 1)
        if i not in vistos:
            vistos.add(i)
            unicos.append(coords[i])
    return unicos


# --- memoria del INEGI entre corridas (solo si el workflow define INEGI_MEMORIA)
# El INEGI contesta lo mismo mientras el segmento no cambie de forma, así que lo
# ya consultado se guarda fuera del repo (caché de Actions) y no se vuelve a pedir.
MEMORIA_INEGI_DIAS = 150         # un nombre al 100% se da por bueno este tiempo...
MEMORIA_INEGI_HOLGURA = 60       # ...más 0-59 días según el segmento (no vencen todos juntos)
MEMORIA_INEGI_DIAS_NADA = 45     # un "no dio nombre" se vuelve a preguntar antes
MEMORIA_INEGI_HOLGURA_NADA = 30

# Freno para Waze: segundos mínimos entre una petición de celda y la siguiente.
# Sin el INEGI de por medio el escáner pediría celdas mucho más rápido; con esto
# el ritmo lo decide el workflow (0 o sin definir = sin freno, como siempre).
try:
    RITMO_MIN_WAZE = float(os.environ.get("ESCANER_SEG_ENTRE_PETICIONES", "0") or 0)
except ValueError:
    RITMO_MIN_WAZE = 0.0
_ultima_peticion_waze = [0.0]


class ConsultorINEGI:
    """Consulta el WMS del INEGI con caché por coordenada y pausa entre llamadas."""

    def __init__(self, pausa=0.15):
        self.sesion = requests.Session()
        self.sesion.headers.update({"User-Agent": HEADERS["User-Agent"]})
        self.cache = {}
        self.pausa = pausa
        self.peticiones = 0
        self.errores = 0
        # memoria entre corridas (apagada mientras memoria_path sea None)
        self.memoria = {}        # id -> [firma, día, nombre] o [firma, día] si no dio nombre
        self.memoria_path = None
        self.previas_pos = {}    # id -> (lat, lon) del almacén, para sembrar la memoria
        self.de_memoria = 0      # segmentos resueltos sin preguntar
        self.sembrados = 0       # de esos, los que se dieron por buenos desde el almacén
        # consultas en paralelo (apagadas mientras paralelo sea 1)
        self.paralelo = 1            # segmentos que se preguntan a la vez
        self.paralelo_pedido = 1     # lo que pidió el workflow
        self.paralelo_apagado = ""   # motivo, si se apagó solo en esta corrida
        self.tandas_paralelas = 0
        self.canario = None          # (lon, lat, nombres) de un punto que sí contestó
        self._candado = threading.Lock()
        self._local = threading.local()
        self._local.sesion = self.sesion
        self._grupo = None

    def _sesion_hilo(self):
        """Una conexión por hilo: requests.Session no se comparte entre hilos."""
        s = getattr(self._local, "sesion", None)
        if s is None:
            s = requests.Session()
            s.headers.update({"User-Agent": HEADERS["User-Agent"]})
            self._local.sesion = s
        return s

    # --- memoria entre corridas ---------------------------------------------

    @staticmethod
    def _dia():
        return int(time.time() // 86400)

    @staticmethod
    def _firma(coords):
        """Huella de la forma del segmento: si alguien lo mueve, cambia."""
        try:
            txt = ";".join(f"{p[0]:.6f},{p[1]:.6f}" for p in coords)
        except (TypeError, IndexError, ValueError):
            return None
        return zlib.crc32(txt.encode("ascii")) if txt else None

    @staticmethod
    def _desfase(seg_id, modulo, sal=""):
        return zlib.crc32((sal + str(seg_id)).encode("ascii")) % modulo

    def _vigencia(self, seg_id, con_nombre):
        if con_nombre:
            return MEMORIA_INEGI_DIAS + self._desfase(seg_id, MEMORIA_INEGI_HOLGURA)
        return MEMORIA_INEGI_DIAS_NADA + self._desfase(seg_id, MEMORIA_INEGI_HOLGURA_NADA)

    def cargar_memoria(self, path):
        """Activa la memoria y lee lo guardado. Devuelve cuántos segmentos recuerda."""
        self.memoria_path = path
        try:
            with open(path, encoding="utf-8") as f:
                datos = json.load(f)
            segs = datos.get("segs", {}) if isinstance(datos, dict) else {}
        except (OSError, ValueError):
            segs = {}
        hoy = self._dia()
        tope = MEMORIA_INEGI_DIAS + MEMORIA_INEGI_HOLGURA
        # lo muy viejo se tira: de todos modos se volvería a consultar
        self.memoria = {k: v for k, v in segs.items()
                        if isinstance(v, list) and len(v) >= 2 and hoy - v[1] <= tope}
        return len(self.memoria)

    def guardar_memoria(self):
        if not self.memoria_path:
            return
        try:
            os.makedirs(os.path.dirname(self.memoria_path) or ".", exist_ok=True)
            tmp = self.memoria_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"v": 1, "segs": self.memoria}, f, ensure_ascii=False,
                          separators=(",", ":"))
            os.replace(tmp, self.memoria_path)
        except OSError as e:
            log(f"No se pudo guardar la memoria del INEGI: {e}")

    def recordar(self, seg_id, coords):
        """(True, nombre) si ya se consultó ese segmento con esa misma forma.

        nombre vacío significa que el INEGI no dio nada aplicable."""
        if not self.memoria_path:
            return False, ""
        v = self.memoria.get(str(seg_id))
        if not v:
            return False, ""
        f = self._firma(coords)
        if f is None or v[0] != f:
            return False, ""
        # lo guardado antes de la regla del sufijo sale ya corregido
        nombre = corregir_sufijo_letra(v[2]) if len(v) > 2 else ""
        if self._dia() - v[1] > self._vigencia(seg_id, bool(nombre)):
            return False, ""
        self.de_memoria += 1
        return True, nombre

    def anotar(self, seg_id, coords, nombre):
        """Guarda lo que acaba de contestar el INEGI (nombre vacío = nada aplicable)."""
        if not self.memoria_path:
            return
        f = self._firma(coords)
        if f is None:
            return
        v = [f, self._dia()]
        if nombre:
            v.append(nombre)
        self.memoria[str(seg_id)] = v

    def sembrar(self, h, coords, previas):
        """Arranque de la memoria: si en la vuelta pasada el INEGI ya dio nombre al
        100% y el segmento sigue en el mismo punto, se da por bueno sin preguntar.

        Se anota con vencimiento escalonado (5 a 64 días) para que todos se vuelvan
        a verificar contra el INEGI poco a poco. Devuelve el nombre o ""."""
        if not self.memoria_path or not previas:
            return ""
        k = str(h.get("id"))
        nombre = previas.get(k)
        if not nombre or k in self.memoria:
            return ""
        if self.previas_pos.get(k) != (h.get("lat"), h.get("lon")):
            return ""
        f = self._firma(coords)
        if f is None:
            return ""
        dia = self._dia() - self._vigencia(k, True) + 5 + self._desfase(k, 60, "s")
        self.memoria[k] = [f, dia, nombre]
        self.de_memoria += 1
        self.sembrados += 1
        return nombre

    def nombres_en(self, lon, lat, sin_cache=False):
        key = (round(lon, 6), round(lat, 6))
        if not sin_cache and key in self.cache:
            return self.cache[key]
        # 7 decimales, igual que el script GAIA de Santiago. Con 6 el bbox
        # queda corrido unos centímetros y el INEGI llega a devolver también
        # la calle que cruza, lo que inflaba la confianza (el 290671259 salía
        # al 100% cuando en realidad es 50%). Medido en 24 puntos: mismos
        # nombres con 6 y con 7 decimales, salvo justo esos casos de borde.
        bbox = (f"{lon - INEGI_DELTA:.7f},{lat - INEGI_DELTA:.7f},"
                f"{lon + INEGI_DELTA:.7f},{lat + INEGI_DELTA:.7f}")
        params = {
            "SERVICE": "WMS", "VERSION": "1.1.1", "REQUEST": "GetFeatureInfo",
            "LAYERS": INEGI_LAYER, "QUERY_LAYERS": INEGI_LAYER,
            "SRS": "EPSG:4326", "BBOX": bbox,
            "WIDTH": "5", "HEIGHT": "5", "X": "2", "Y": "2",
            "INFO_FORMAT": "text/html", "FEATURE_COUNT": "5",
        }
        time.sleep(self.pausa)
        with self._candado:
            self.peticiones += 1
        try:
            r = self._sesion_hilo().get(INEGI_WMS, params=params, timeout=10)
            r.encoding = "utf-8"  # el INEGI responde UTF-8 sin declararlo
            if r.status_code != 200:
                with self._candado:
                    self.errores += 1
                return None  # no contestó: distinto de "contestó y no hay nombre"
            nombres = parse_wms(r.text)
            if not sin_cache:
                self.cache[key] = nombres
                if any(not _nombre_invalido(n) for n in nombres):
                    self.canario = (lon, lat, list(nombres))
            return nombres
        except requests.RequestException:
            with self._candado:
                self.errores += 1
            return None

    def canario_sano(self, c=None):
        """Vuelve a preguntar por un punto que ya había dado nombre.

        False si ahora el INEGI calla o contesta otra cosa (dos veces seguidas):
        es la señal de que está rechazando consultas en silencio."""
        c = c or self.canario
        if c is None:
            return True
        esperado = sorted(n.lower() for n in c[2])
        for intento in range(2):
            if intento:
                time.sleep(1.0)
            nombres = self.nombres_en(c[0], c[1], sin_cache=True)
            if nombres is not None and sorted(n.lower() for n in nombres) == esperado:
                return True
        return False

    def _apagar_paralelo(self, motivo):
        self.paralelo = 1
        self.paralelo_apagado = motivo
        log(f"INEGI: las consultas en paralelo se apagan por esta corrida ({motivo})")

    def sugerir_varios(self, lista, limite):
        """sugerir() para varios segmentos, en el mismo orden.

        Cada resultado es None (se acabó el tiempo) o lo que regresa sugerir().
        Con paralelo > 1 se pregunta por varios segmentos a la vez. Como el INEGI
        puede rechazar en silencio (contesta vacío), cada tanda lleva preguntas
        de control: entre las consultas se vuelve a preguntar por un punto que ya
        había dado nombre, y otra vez al terminar. Si alguna contesta distinto, o
        hubo demasiados errores, los "no dio nombre" de esa tanda se tratan como
        "el INEGI no contestó" (no se guardan ni tumban la sugerencia anterior)
        y el resto de la corrida sigue de uno en uno.
        """
        def uno(coords):
            if time.time() >= limite:
                return None
            return self.sugerir(coords)

        c = self.canario
        # con pocas no vale la pena: las comprobaciones costarían más que lo ganado
        if self.paralelo <= 1 or len(lista) < 6 or c is None:
            return [uno(x) for x in lista]
        if self._grupo is None:
            self._grupo = ThreadPoolExecutor(max_workers=self.paralelo,
                                             thread_name_prefix="inegi")
        tareas = []  # las coordenadas de cada segmento; None = pregunta de control
        for i, coords in enumerate(lista):
            if i % 8 == 4:
                tareas.append(None)
            tareas.append(coords)

        def tarea(coords):
            if coords is None:
                return self.nombres_en(c[0], c[1], sin_cache=True)
            return uno(coords)

        pet0, err0 = self.peticiones, self.errores
        crudo = list(self._grupo.map(tarea, tareas))
        self.tandas_paralelas += 1
        res = [r for t, r in zip(tareas, crudo) if t is not None]
        controles = [r for t, r in zip(tareas, crudo) if t is None]
        esperado = sorted(n.lower() for n in c[2])
        # un control sin respuesta (None) ya cuenta como error; aquí importan los
        # que sí contestaron, pero otra cosa
        distintos = sum(1 for r in controles
                        if r is not None and sorted(n.lower() for n in r) != esperado)
        pet, err = self.peticiones - pet0, self.errores - err0
        motivo = ""
        if err >= 3 and err * 10 >= pet:
            motivo = f"{err} errores en {pet} consultas"
        elif distintos:
            motivo = (f"{distintos} de {len(controles)} preguntas de control "
                      "contestaron distinto con varias consultas a la vez")
        elif not self.canario_sano(c):
            motivo = "dejó de contestar un punto que ya había contestado"
        if motivo:
            self._apagar_paralelo(motivo)
            # de esta tanda solo se creen los nombres al 100%; lo demás, a repetir
            res = [r if (r is None or (r[0] and r[1] >= 100 and not r[2]))
                   else (r[0], r[1], r[2], True) for r in res]
        return res

    def sugerir(self, coords):
        """Réplica del flujo por etapas de GAIA con aborto temprano.

        Devuelve (nombre, confianza 0-100, empatado, falló_el_inegi). La
        confianza es el % de puntos del segmento donde el INEGI regresó ese
        mismo nombre.
        """
        pts = puntos_consulta(coords)
        if not pts:
            return "", 0, False, False
        total = len(pts)
        conteo = {}
        candidatos = None
        fallo = False
        for i, p in enumerate(pts):
            nombres = self.nombres_en(p[0], p[1])
            if i == 0 and nombres == []:
                # la sonda regresó vacío: puede ser zona sin cobertura o un
                # rechazo silencioso del INEGI; reintentamos una vez
                self.cache.pop((round(p[0], 6), round(p[1], 6)), None)
                time.sleep(max(self.pausa, 0.4))
                nombres = self.nombres_en(p[0], p[1])
            if nombres is None:  # el INEGI no contestó
                fallo = True
                break
            for n in nombres:
                conteo[n] = conteo.get(n, 0) + 1
            validos = [n for n in nombres if not _nombre_invalido(n)]
            if candidatos is None:
                candidatos = validos
            else:
                lset = {n.lower() for n in validos}
                candidatos = [n for n in candidatos if n.lower() in lset]
            if not candidatos:
                break  # el 100% ya es imposible (o zona sin cobertura): abortar
        mejor, mejor_n = None, 0
        for n, c in conteo.items():
            if not _nombre_invalido(n) and c > mejor_n:
                mejor, mejor_n = n, c
        conf = round(100.0 * mejor_n / total) if mejor else 0
        perfectos = sum(1 for n, c in conteo.items()
                        if not _nombre_invalido(n) and round(100.0 * c / total) >= 100)
        return (mejor or "", conf, perfectos > 1, fallo)


# ---------------------------------------------------------------- utilidades
def log(msg):
    print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}", flush=True)


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text or "sin-estado"


def load_json(path, default):
    if os.path.exists(path):
        try:
            if path.endswith(".gz"):
                with gzip.open(path, "rt", encoding="utf-8") as f:
                    return json.load(f)
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def save_json(path, data, compact=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if path.endswith(".gz"):
        # se escribe aparte y se cambia de nombre al final: si la corrida se corta
        # a media escritura, la memoria anterior queda intacta
        tmp = path + ".tmp"
        with open(tmp, "wb") as crudo:
            with gzip.GzipFile(fileobj=crudo, mode="wb", compresslevel=6, mtime=0) as gz:
                gz.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        os.replace(tmp, path)
        return
    with open(path, "w", encoding="utf-8") as f:
        if compact:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(data, f, ensure_ascii=False, indent=1)


# ------------------------------------------------- estados (punto en polígono)
class EstadosMX:
    """Determina el estado mexicano de una coordenada (ray casting)."""

    def __init__(self, geojson_path):
        gj = load_json(geojson_path, {"features": []})
        self.features = []
        for f in gj.get("features", []):
            name = f.get("properties", {}).get("name", "¿?")
            geom = f.get("geometry", {})
            polys = []
            if geom.get("type") == "Polygon":
                polys = [geom["coordinates"]]
            elif geom.get("type") == "MultiPolygon":
                polys = geom["coordinates"]
            rings = []
            for poly in polys:
                if poly:
                    ring = poly[0]  # anillo exterior
                    xs = [p[0] for p in ring]
                    ys = [p[1] for p in ring]
                    rings.append((min(xs), min(ys), max(xs), max(ys), ring))
            self.features.append((name, rings))
        self._cache = {}

    @staticmethod
    def _inside(lon, lat, ring):
        n = len(ring)
        inside = False
        j = n - 1
        for i in range(n):
            xi, yi = ring[i][0], ring[i][1]
            xj, yj = ring[j][0], ring[j][1]
            if (yi > lat) != (yj > lat):
                x_cross = (xj - xi) * (lat - yi) / (yj - yi) + xi
                if lon < x_cross:
                    inside = not inside
            j = i
        return inside

    def estado_de(self, lon, lat):
        key = (round(lon, 3), round(lat, 3))
        if key in self._cache:
            return self._cache[key]
        found = None
        for name, rings in self.features:
            for (minx, miny, maxx, maxy, ring) in rings:
                if minx <= lon <= maxx and miny <= lat <= maxy and self._inside(lon, lat, ring):
                    found = name
                    break
            if found:
                break
        if not found:
            # punto fuera de todo polígono (costa, frontera): el más cercano por bbox
            best, bestd = None, 1e9
            for name, rings in self.features:
                for (minx, miny, maxx, maxy, _r) in rings:
                    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
                    d = (cx - lon) ** 2 + (cy - lat) ** 2
                    if d < bestd:
                        bestd, best = d, name
            found = best or "Sin estado"
        self._cache[key] = found
        return found

    def dentro_de_alguno(self, lon, lat):
        """True solo si el punto cae DENTRO de algún estado (sin 'más cercano')."""
        key = ("in", round(lon, 3), round(lat, 3))
        if key in self._cache:
            return self._cache[key]
        res = False
        for _name, rings in self.features:
            for (minx, miny, maxx, maxy, ring) in rings:
                if minx <= lon <= maxx and miny <= lat <= maxy and self._inside(lon, lat, ring):
                    res = True
                    break
            if res:
                break
        self._cache[key] = res
        return res


# ------------------------------------------------------------------ API Waze
class AuthError(Exception):
    pass


class AreaError(Exception):
    pass


def nueva_sesion(env):
    s = requests.Session()
    s.headers.update(HEADERS)
    try:  # visita la página del editor (modo práctica) para obtener cookies
        s.get(EDITOR_PAGES[env], timeout=30)
    except requests.RequestException:
        pass
    return s


_RE_TOKEN = re.compile(r"[0-9A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+")


def _plano(s):
    """Minúsculas, sin acentos y con la eñe vuelta n."""
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("ñ", "n").replace("Ñ", "N").lower()


def revisar_ortografia(nombre):
    """Busca palabras mal escritas en un nombre de calle.

    Devuelve (sugerencia, [palabras corregidas]); ("", []) si no hay nada que
    corregir. Respeta las mayúsculas del original: JUAREZ -> JUÁREZ,
    Juarez -> Juárez, juarez -> juárez.
    """
    if not nombre or not PALABRAS_MAL:
        return "", []
    encontradas = []

    def _cambia(m):
        t = m.group(0)
        # se busca sin acentos ni eñes, para cazar también las medio corregidas
        # (Zuñiga, que tiene la eñe pero le falta el acento de Zúñiga)
        bien = PALABRAS_MAL.get(_plano(t))
        if not bien:
            return t
        # junto a su excepción (Sebastian Bach) o a una palabra en inglés (New
        # Mexico, Guardian Industries) no se corrige: el nombre no es español
        if es_excepcion_de_acento(_plano(t), m.string[:m.start()], m.string[m.end():]):
            return t
        if t.isupper() and len(t) > 1:
            nuevo = bien.upper()
        elif t[0].isupper():
            nuevo = bien[0].upper() + bien[1:]
        else:
            nuevo = bien.lower()
        if nuevo == t:  # ya estaba bien escrita
            return t
        encontradas.append(bien)
        return nuevo

    sug = _RE_TOKEN.sub(_cambia, nombre)
    if not encontradas or sug == nombre:
        return "", []
    return sug, encontradas


def ultima_edicion(obj, usuarios):
    """Quién tocó por última vez un segmento o un place, y cuándo.

    Devuelve {"ed": usuario, "ef": "AAAA-MM-DD"} (o menos, si Waze no lo trae).
    Si nunca se editó después de crearse, cuenta quien lo creó.
    """
    if not obj:
        return {}
    if obj.get("updatedOn"):
        quien, cuando = obj.get("updatedBy"), obj.get("updatedOn")
    else:
        quien, cuando = obj.get("createdBy"), obj.get("createdOn")
    out = {}
    nombre = (usuarios.get(quien) or "") if quien is not None else ""
    if nombre:
        out["ed"] = nombre[:40]
    fecha = _fecha_corta(cuando)
    if fecha:
        out["ef"] = fecha
    return out


def _fecha_corta(v):
    """Waze mezcla epoch en milisegundos y texto; devuelve AAAA-MM-DD."""
    if isinstance(v, (int, float)) and v > 0:
        try:
            return datetime.fromtimestamp(v / 1000, timezone.utc).strftime("%Y-%m-%d")
        except (ValueError, OSError, OverflowError):
            return ""
    if isinstance(v, str) and len(v) >= 10:
        return v[:10]
    return ""


def centro_geometria(geo):
    """Promedio de los vértices de una geometría (punto, línea o polígono)."""
    puntos = []
    def _rec(v):
        if isinstance(v, (list, tuple)):
            if len(v) == 2 and all(isinstance(x, (int, float)) for x in v):
                puntos.append((float(v[0]), float(v[1])))
            else:
                for x in v:
                    _rec(x)
    if isinstance(geo, dict):
        _rec(geo.get("coordinates"))
    if not puntos:
        return None, None
    return (sum(p[0] for p in puntos) / len(puntos),
            sum(p[1] for p in puntos) / len(puntos))


def _objetos(data, clave):
    v = data.get(clave)
    if isinstance(v, dict):
        v = v.get("objects", [])
    if not isinstance(v, list):
        return []
    out = []
    for o in v:
        if isinstance(o, dict) and "attributes" in o and isinstance(o["attributes"], dict):
            merged = dict(o["attributes"])
            merged.setdefault("id", o.get("id"))
            out.append(merged)
        else:
            out.append(o)
    return out


def pedir_celda(sesion, env, bbox, pausa, tipos=None):
    """Pide los features de un bbox. Devuelve dict con segments/streets/cities."""
    # pedimos también los tipos vecinos (avenidas, carreteras, rampas) para
    # que las sugerencias de nombre tengan contexto, aunque no se reporten
    solicitados = sorted(set(tipos or [1, 2]) | {1, 2, 3, 4, 6, 7}
                         | (TIPOS_SOLO_PLACES if PEDIR_PLACES else set()))
    params = {
        "bbox": f"{bbox[0]:.6f},{bbox[1]:.6f},{bbox[2]:.6f},{bbox[3]:.6f}",
        "language": "es",
        "v": "2",
        "apiV2": "true",
        "roadTypes": ",".join(str(t) for t in solicitados),
        "zoomLevel": "17",
        "sandbox": "true",  # el truco del modo práctica: lectura sin login
    }
    if PEDIR_COMENTARIOS:
        # trae las notas de mapa en la misma petición, sin llamadas extra
        params["mapComments"] = "true"
    if PEDIR_PLACES:
        # los places vienen en la misma respuesta: los tres parámetros van
        # juntos o no llega ninguno. venueFilter debe traer exactamente cuatro
        # enteros, y venueLevel es el que decide cuántos se devuelven (8 = todos).
        params["venues"] = "true"
        params["venueFilter"] = "1,1,1,1"
        params["venueLevel"] = "8"
    if RITMO_MIN_WAZE > 0:
        _falta = RITMO_MIN_WAZE - (time.time() - _ultima_peticion_waze[0])
        if _falta > 0:
            time.sleep(_falta)
    _ultima_peticion_waze[0] = time.time()
    time.sleep(pausa)
    r = sesion.get(ENDPOINTS[env], params=params, timeout=60)
    texto = r.text[:2000]
    if r.status_code in (401, 403):
        raise AuthError(f"HTTP {r.status_code}: {texto[:300]}")
    if r.status_code == 400 or "maximum" in texto.lower() or "exceed" in texto.lower():
        if "bbox" in texto.lower() or "area" in texto.lower() or "exceed" in texto.lower():
            raise AreaError(texto[:300])
    r.raise_for_status()
    try:
        data = r.json()
    except ValueError:
        raise RuntimeError(f"Respuesta no-JSON: {texto[:300]}")
    if isinstance(data, dict) and "error" in data:
        err = str(data["error"])
        if "area" in err.lower() or "exceed" in err.lower() or "large" in err.lower():
            raise AreaError(err[:300])
        raise RuntimeError(err[:300])
    if isinstance(data, dict):
        data["_bbox_pedido"] = list(bbox)  # para saber si la zona restringida cubre todo
    return data


def nombre_de_calle(street):
    if not street:
        return ""
    if street.get("isEmpty"):
        return ""
    return (street.get("name") or "").strip()


def punto_medio(seg):
    """Mitad del segmento medida sobre el trazo, no el vértice de en medio.

    Antes se devolvía coords[len//2]. En una calle recta, que son dos puntos,
    ese índice es 1: el final del segmento, o sea la esquina. Por eso el pin
    del Live Map y del WME caía en el cruce y no sobre la calle. Ahora se
    recorre la geometría acumulando distancia y se devuelve el punto que deja
    la mitad del largo de cada lado, interpolando dentro del tramo que toca.
    """
    geom = seg.get("geometry") or seg.get("geoJSONGeometry") or seg.get("geom") or {}
    coords = geom.get("coordinates") or []
    if not coords:
        return None, None
    try:
        pts = [(float(p[0]), float(p[1])) for p in coords]
    except (TypeError, ValueError, IndexError):
        return None, None
    if len(pts) == 1:
        return pts[0]

    # Distancias planas: a esta escala (metros) la diferencia con la fórmula
    # esférica no mueve el punto, y el coseno corrige el achatamiento en x.
    cos_lat = math.cos(math.radians(pts[0][1])) or 1.0
    def dist(a, b):
        return math.hypot((b[0] - a[0]) * cos_lat, b[1] - a[1])

    tramos = [dist(a, b) for a, b in zip(pts, pts[1:])]
    total = sum(tramos)
    if total <= 0:
        return pts[0]

    objetivo = total / 2.0
    recorrido = 0.0
    for (a, b), largo in zip(zip(pts, pts[1:]), tramos):
        if recorrido + largo >= objetivo:
            f = (objetivo - recorrido) / largo if largo else 0.0
            return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
        recorrido += largo
    return pts[-1]


def largo_metros(seg):
    """Longitud del segmento en metros (usa el dato del servidor o la geometría)."""
    largo = seg.get("length")
    if isinstance(largo, (int, float)) and largo > 0:
        return float(largo)
    geom = seg.get("geometry") or seg.get("geoJSONGeometry") or {}
    coords = geom.get("coordinates") or []
    total = 0.0
    for a, b in zip(coords, coords[1:]):
        try:
            lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
        except (TypeError, ValueError, IndexError):
            return None
        h = (math.sin((lat2 - lat1) / 2) ** 2
             + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
        total += 2 * 6371000 * math.asin(math.sqrt(h))
    return total if total > 0 else None


ALIAS_ESTADOS = {
    "veracruz de ignacio de la llave": "Veracruz",
    "coahuila de zaragoza": "Coahuila",
    "michoacan de ocampo": "Michoacán",
    "michoacán de ocampo": "Michoacán",
    "queretaro de arteaga": "Querétaro",
    "querétaro de arteaga": "Querétaro",
    "estado de mexico": "México",
    "estado de méxico": "México",
    "distrito federal": "Ciudad de México",
    "mexico city": "Ciudad de México",
}


def normalizar_estado(nombre, estados_mx):
    """Convierte el nombre de estado que reporta Waze al nombre corto del panel."""
    if not nombre:
        return ""
    n = nombre.strip()
    low = n.lower()
    if low in ALIAS_ESTADOS:
        return ALIAS_ESTADOS[low]
    for k, _r in estados_mx.features:
        if k.lower() == low:
            return k
    return n


CHAMPS_MX = {
    "arielorellana", "arturoae", "camachista", "carloslaso", "davidabarca",
    "drysoft", "editorbcmx", "eumirgarciac2", "maalrivba", "manufc212",
    "gwm_", "hector_hf",
}
VENTANA_CHAMPS_DIAS = 60
# Momentos en que Waze volvió a guardar places en masa. Ese guardado cambia la
# fecha de "última edición" de miles de places (hasta de casas) sin cambiar al
# editor, así que no cuenta como edición de nadie ni sirve como fecha. Se vieron
# el 30-nov-2026: el 8 y el 11 de octubre aparecían 158 y 83 "editores" con más
# de 8,000 places cada día, 1,700 de ellos casas, en una muestra donde un día
# normal trae unos 30 places. Horas en UTC: (desde, hasta).
LOTES_WAZE_PLACES = (
    ("2026-10-07T14:00", "2026-10-07T16:00"),
    ("2026-10-08T00:00", "2026-10-09T00:00"),
    ("2026-10-11T00:00", "2026-10-12T00:00"),
)
_LOTES_MS = tuple(
    (datetime.fromisoformat(_a).replace(tzinfo=timezone.utc).timestamp() * 1000,
     datetime.fromisoformat(_b).replace(tzinfo=timezone.utc).timestamp() * 1000)
    for _a, _b in LOTES_WAZE_PLACES)


def en_lote_de_waze(ms):
    """True si esa fecha de actualización de un place cae en un guardado masivo de Waze."""
    return isinstance(ms, (int, float)) and any(a <= ms < b for a, b in _LOTES_MS)


# Los guardados masivos que vengan después se reconocen solos, por las casas: la
# gente casi no edita casas, y en un guardado masivo salen cientos el mismo día.
# Un día (UTC) cuenta como guardado masivo si trae al menos LOTE_MIN_CASAS casas
# actualizadas, repartidas en al menos LOTE_MIN_CELDAS celdas, y eso es
# LOTE_VECES veces lo de un día normal de la ventana.
LOTE_MIN_CASAS = 60
LOTE_MIN_CELDAS = 8
LOTE_VECES = 10
_places_dia_celda = {}  # (estado Waze, userName, día) -> ids de places editados (se vacía por celda)
_casas_dia_celda = {}   # día -> ids de casas actualizadas (se vacía por celda)


def dias_de_lote(casas_dia_info):
    """Días (UTC) con guardado masivo de Waze. casas_dia_info: idx -> {día: casas}."""
    casas, celdas = {}, {}
    for _m in casas_dia_info.values():
        for _d, _n in _m.items():
            casas[_d] = casas.get(_d, 0) + _n
            celdas[_d] = celdas.get(_d, 0) + 1
    if not casas:
        return set()
    # lo normal: lo que traen tres de cada cuatro días de la ventana (contando los
    # que no traen casas). Se usa eso y no la mediana para que una racha de días
    # con mucha edición de casas no se confunda con guardados masivos.
    orden = sorted(list(casas.values()) + [0] * max(0, VENTANA_CHAMPS_DIAS - len(casas)))
    normal = max(orden[(len(orden) * 3) // 4], 1)
    return {d for d, n in casas.items()
            if n >= LOTE_MIN_CASAS and celdas[d] >= LOTE_MIN_CELDAS and n >= LOTE_VECES * normal}


def guardar_dias_de_places(idx, places_dia_info, casas_dia_info, estados_mx, estado_celda):
    """Guarda, por día, los places editados y las casas actualizadas de la celda recién leída."""
    por_dia = {}
    for (edo, un, dia), ids in _places_dia_celda.items():
        por_dia.setdefault(dia, {})[(edo, un)] = ids
    rep = {dia: repartir_por_estado(crudo, estados_mx, estado_celda)
           for dia, crudo in por_dia.items()}
    if rep:
        places_dia_info[idx] = rep
    else:
        places_dia_info.pop(idx, None)
    if _casas_dia_celda:
        casas_dia_info[idx] = {d: len(v) for d, v in _casas_dia_celda.items()}
    else:
        casas_dia_info.pop(idx, None)
# --- ediciones de places comprobadas (solo si el workflow define PLACES_MEMORIA)
# La fecha de "última actualización" de un place no sirve para saber si alguien lo
# editó: Waze la mueve cuando un usuario sube una foto desde la app, cuando se
# aprueba o rechaza una sugerencia y en procesos automáticos de todos los días, y
# en todos esos casos deja como "último editor" a quien lo editó la vez anterior
# (visto el 1-dic-2026: un editor sin tocar el mapa desde septiembre aparecía con
# 77 places en la frontera). Por eso el escáner recuerda cómo estaba cada place
# (una huella de su contenido y de su último editor) y solo cuenta una edición
# cuando, al volver a pasar, la huella cambió. La memoria vive fuera del repo, en
# el caché de Actions; si se pierde, se vuelve a aprender y mientras no se cuenta.
MEM_PLACES = {"activa": False, "ruta": "", "celdas": {}, "sucia": False}
# lo que no cuenta como edición: fechas, fotos, permisos de quien pregunta y los
# enlaces con Google (los mueven los procesos automáticos de Waze)
_NO_CUENTA_PLACE = {"id", "updatedOn", "createdOn", "createdBy", "images", "permissions",
                    "externalProviderIDs", "venueUpdateRequests"}
MARGEN_MEM_PLACES_MS = 3600 * 1000
_places_vistos_celda = {}  # id -> (huella, userName, fecha ms, creado ms, estado Waze); se vacía por celda
_RE_ROBOT = re.compile(r"(^|[^a-z])(feed|bot)([^a-z]|$)|^waze3rdparty$|^wazeparking\d*$"
                       r"|^inactive user$|^admin$")


def es_robot(nombre):
    """Cuentas automáticas de Waze (matching feed, evcs feed, Waze3rdParty…): no son editores."""
    return bool(_RE_ROBOT.search((nombre or "").strip().lower()))


# Waze devuelve varias listas de un place en orden distinto cada vez que se le
# pregunta (tipos de estacionamiento, puertos de un cargador…), así que para la
# huella se ordenan todas menos las que sí tienen orden: la forma y las categorías.
_ORDEN_FIJO_PLACE = {"geometry", "categories", "coordinates"}


def _normal_place(v, fijo=False):
    if isinstance(v, float):
        return round(v, 6)
    if isinstance(v, list):
        out = [_normal_place(x, fijo) for x in v]
        if fijo:
            return out
        return sorted(out, key=lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False, default=str))
    if isinstance(v, dict):
        return {k: _normal_place(x, fijo or k in _ORDEN_FIJO_PLACE) for k, x in v.items()}
    return v


def huella_place(ven):
    """Huella corta del contenido de un place y de su último editor (sin fechas ni fotos)."""
    cuerpo = {k: _normal_place(v, k in _ORDEN_FIJO_PLACE)
              for k, v in ven.items() if k not in _NO_CUENTA_PLACE}
    txt = json.dumps(cuerpo, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.blake2b(txt.encode("utf-8"), digest_size=5).hexdigest()


def cargar_memoria_places(ruta):
    """Activa la memoria de places y carga lo que haya. Devuelve cuántas celdas recuerda."""
    MEM_PLACES.update(activa=True, ruta=ruta, celdas={}, sucia=False)
    try:
        with gzip.open(ruta, "rt", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("celdas"), dict):
            MEM_PLACES["celdas"] = d["celdas"]
    except (OSError, ValueError, EOFError):
        pass
    return len(MEM_PLACES["celdas"])


def guardar_memoria_places():
    if not (MEM_PLACES["activa"] and MEM_PLACES["sucia"]):
        return
    try:
        os.makedirs(os.path.dirname(MEM_PLACES["ruta"]) or ".", exist_ok=True)
        tmp = MEM_PLACES["ruta"] + ".tmp"
        with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=4) as f:
            json.dump({"celdas": MEM_PLACES["celdas"]}, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, MEM_PLACES["ruta"])
        MEM_PLACES["sucia"] = False
    except OSError as e:
        log(f"No se pudo guardar la memoria de places ({e})")


# Un place en la orilla de dos celdas llega en las dos lecturas: su edición se
# cuenta solo en la primera celda que la comprobó.
_dueno_place = {}  # id del place -> celda donde está contada su edición
# Para el detalle de la página de editores: la ciudad donde cayeron las ediciones
# de segmentos de la celda ((estado Waze, ciudad) -> ids; se vacía por celda)
_ciudades_celda = {}


def _lugar_place(ven):
    """Dónde está un place y cómo se llama: (lon, lat, nombre), para armar su enlace al editor."""
    lon, lat = centro_geometria(ven.get("geometry"))
    return (round(lon, 5) if lon is not None else None,
            round(lat, 5) if lat is not None else None,
            (ven.get("name") or "").strip()[:60])


def sembrar_duenos_places(places_ok_info):
    """Arma _dueno_place con lo ya contado y quita los repetidos. Devuelve las celdas que cambiaron."""
    _dueno_place.clear()
    tocadas = []
    for idx in sorted(places_ok_info, key=lambda k: (len(str(k)), str(k))):
        m = places_ok_info[idx]
        for vid in list(m):
            if _dueno_place.setdefault(vid, idx) != idx:
                del m[vid]
                if idx not in tocadas:
                    tocadas.append(idx)
        if not m:
            del places_ok_info[idx]
    return tocadas


def comprobar_places_celda(idx, places_ok_info):
    """Compara los places recién leídos de una celda con lo que se recordaba de ellos.

    Deja en places_ok_info[idx] las ediciones comprobadas de la ventana,
    {id: [userName, día, estado Waze]}, y con ellas llena los contadores de la
    celda. La primera vez que se ve una celda solo se aprende: no se cuenta nada.
    """
    ahora = time.time() * 1000
    corte = ahora - VENTANA_CHAMPS_DIAS * 86400 * 1000
    ok = dict(places_ok_info.get(idx) or {})
    previa = MEM_PLACES["celdas"].get(idx) if MEM_PLACES["activa"] else None
    if isinstance(previa, dict):
        visto = (previa.get("t") or 0) - MARGEN_MEM_PLACES_MS
        antes = previa.get("v") or {}
        for vid, (huella, un, cuando, creado, edo, lon, lat, nombre) in _places_vistos_celda.items():
            ant = antes.get(vid)
            if ant == huella:
                continue  # sigue igual: si la fecha se movió, no fue una persona
            if not un or es_robot(un) or cuando < corte or en_lote_de_waze(cuando):
                continue
            if cuando < visto:
                continue  # el cambio es anterior a la última lectura: no se puede fechar
            if ant is None and creado < visto:
                continue  # ya existía y no se había visto aquí: no se sabe quién lo tocó
            if _dueno_place.setdefault(vid, idx) != idx:
                continue  # place en la orilla: ya está contado en la celda vecina
            ok[vid] = [un, _fecha_corta(cuando), edo, lon, lat, nombre]
    # lo contado antes de guardar el lugar (o que se movió) toma el de esta lectura
    for vid, d in ok.items():
        v = _places_vistos_celda.get(vid)
        if v and list(d[3:6]) != list(v[5:8]):
            d[3:] = list(v[5:8])
    if MEM_PLACES["activa"]:
        MEM_PLACES["celdas"][idx] = {"t": int(ahora),
                                     "v": {vid: d[0] for vid, d in _places_vistos_celda.items()}}
        MEM_PLACES["sucia"] = True
    dia_corte = _fecha_corta(corte)
    for vid in [v for v, d in ok.items() if d[1] < dia_corte]:
        if _dueno_place.get(vid) == idx:
            del _dueno_place[vid]
    ok = {vid: d for vid, d in ok.items() if d[1] >= dia_corte}
    if ok:
        places_ok_info[idx] = ok
    else:
        places_ok_info.pop(idx, None)
    for vid, d in ok.items():
        un, dia, edo = d[0], d[1], d[2]
        _champs_places_celda.setdefault(un, set()).add(vid)
        _champs_places_edo_celda.setdefault((edo, un), set()).add(vid)
        _places_dia_celda.setdefault((edo, un, dia), set()).add(vid)


# La página de editores cuenta a todos, pero solo publica a los que más editaron
# (y siempre a los Local Champs): así el archivo no crece con cada usuario nuevo.
TOP_EDITORES = 200
TOP_EDITORES_ESTADO = 50


def editores_a_publicar(seg, places, cuantos):
    """Usuarios que salen en la página: los `cuantos` con más ediciones y los Local Champs."""
    puntos = {}
    for _tabla in (seg, places):
        for _u, _n in _tabla.items():
            puntos[_u] = puntos.get(_u, 0) + _n
    orden = sorted(puntos, key=lambda u: (-puntos[u], u.lower()))
    return set(orden[:cuantos]) | {u for u in puntos if u.lower() in CHAMPS_MX}
_champs_celda = {}  # userName -> ids de segmentos editados (se vacía por celda)
_champs_places_celda = {}  # userName -> ids de places editados (se vacía por celda)
# lo mismo pero sabiendo el estado: (estado según Waze, userName) -> ids
_champs_edo_celda = {}
_champs_places_edo_celda = {}

# candado mínimo esperado por tipo de vía (etapa 1: sin PS)
REQ_CANDADO = {3: 5, 6: 4, 4: 4, 7: 3}  # FW, MH, Ramp, mH
# tipos extra que solo revisa el Panel NA (el de México los añadirá después):
# las avenidas principales (PS) deben tener al menos candado 2, así que
# aparecen en la lista las que están en nivel 1.
REQ_CANDADO_EXTRA = {}
_candados_celda = {}  # id -> registro de candado bajo (se vacía por celda)
_pases_celda = {}  # id -> segmento con pases de peaje (se vacía por celda)
_comentarios_celda = {}  # id -> comentario de mapa (se vacía por celda)
_ortografia_celda = {}  # idCalle -> calle mal escrita (se vacía por celda)
_velocidades_celda = {}  # id -> segmento con velocidad rara (se vacía por celda)
_ancho_celda = {}  # id -> autopista o carretera sin Road Width (se vacía por celda)
# tipos de vía a los que se les pide Road Width: Autopista, Carretera mayor y menor
TIPOS_ANCHO = (3, 6, 7)
# orden de los datos de cada segmento en docs/data*/ancho/<estado>.json
CAMPOS_ANCHO = ["id", "lat", "lon", "rt", "f", "s", "ciudad", "nombre", "c", "ed", "ef"]
# Segmentos "en rojo": los que alguien dibujó y nunca confirmó (sin calle ni
# ciudad, ni siquiera la casilla de "sin nombre"). El WME los pinta de rojo y
# Waze los manda sin calle asignada (primaryStreetID vacío).
_rojos_celda = {}  # id -> segmento sin confirmar (se vacía por celda)
# orden de los datos de cada segmento en docs/data*/rojos/<estado>.json:
# id, lat, lon, tipo de vía, metros, ciudad más cercana, celda, último editor,
# fecha de la última edición, día en que se vio por primera vez
CAMPOS_ROJOS = ["id", "lat", "lon", "rt", "m", "zona", "c", "ed", "ef", "v"]
# En el Panel NA la celda trae también el lado de EUA: aquí queda una función
# que dice si un estado (como lo nombra Waze) es mexicano, para que la ciudad
# "más cercana" de un segmento en rojo no salga del otro lado de la frontera.
ZONA_SOLO_MX = None
_places_celda = {}  # id -> place con problema (se vacía por celda)
# revisión de ortografía en los nombres de calle (solo Panel NA por ahora)
REVISAR_ORTOGRAFIA = False
PALABRAS_MAL = {}  # forma incorrecta en minúsculas -> forma correcta
# los comentarios de mapa (map notes) solo se piden en el Panel NA por ahora
PEDIR_COMENTARIOS = False
# los places (venues) se piden en la misma llamada; lo enciende main()
PEDIR_PLACES = False

# Pases de peaje de México tal como los nombra Waze en las restricciones.
# La lista es solo para mostrarlos bonito: si aparece uno nuevo se guarda igual.
PASES_CONOCIDOS = {
    "iave-mexico": "IAVE",
    "tag-pase-mexico": "PASE",
    "televia-mexico": "TELEVía",
    "viapass-mexico": "VIAPASS",
    "easytrip-mexico": "easytrip",
}


def velocidad_rara(v):
    """¿Ese límite de velocidad está mal puesto?

    En México los límites se ponen en múltiplos de 5, así que uno que no
    termine en 0 ni en 5 (11, 38, 47...) es casi siempre un dedazo. El 0 y el
    vacío significan "sin límite puesto", que es otra cosa y no se reporta.
    """
    if isinstance(v, bool) or not isinstance(v, int):
        return False
    if v <= 0:
        return False
    return v % 5 != 0


def velocidades_raras(seg):
    """Límites mal puestos del segmento, por sentido."""
    malas = {}
    for lado, campo in (("ida", "fwdMaxSpeed"), ("regreso", "revMaxSpeed")):
        v = seg.get(campo)
        if velocidad_rara(v):
            malas[lado] = v
    return malas


def sin_ancho(seg):
    """Sentidos permitidos del segmento que no tienen Road Width (carriles).

    Devuelve (falta, sentidos): falta vale 1 si falta en A→B, 2 si falta en
    B→A, 3 si falta en los dos y 0 si está completo; sentidos es 1 o 2. En la
    respuesta de Waze los carriles de A→B vienen en fromLanesInfo y los de
    B→A en toLanesInfo.
    """
    def _tiene(info):
        return isinstance(info, dict) and bool(info.get("numberOfLanes"))
    ida = bool(seg.get("fwdDirection"))
    reg = bool(seg.get("revDirection"))
    if not ida and not reg:
        ida = reg = True  # sentido sin definir: se revisan los dos
    falta = 0
    if ida and not _tiene(seg.get("fromLanesInfo")):
        falta |= 1
    if reg and not _tiene(seg.get("toLanesInfo")):
        falta |= 2
    return falta, (2 if ida and reg else 1)


def cargar_ancho():
    """Lee lo ya publicado en ANCHO_DIR y lo regresa por celda: idx -> [registros].

    Esta sección no se guarda en scan_state.json (ya pesa demasiado): su
    memoria son los mismos archivos que lee la página.
    """
    info = {}
    try:
        archivos = [f for f in os.listdir(ANCHO_DIR)
                    if f.endswith(".json") and f != "index.json"]
    except OSError:
        return info
    for fn in archivos:
        d = load_json(os.path.join(ANCHO_DIR, fn), {})
        if not isinstance(d, dict):
            continue
        edo = d.get("estado") or ""
        for fila in d.get("segmentos") or []:
            # 9 campos: archivos de antes de guardar el último editor y su fecha
            if not isinstance(fila, list) or len(fila) not in (9, len(CAMPOS_ANCHO)):
                continue
            r = dict(zip(CAMPOS_ANCHO, fila))
            idx = str(r.pop("c"))
            r["edo"] = edo
            info.setdefault(idx, []).append(r)
    return info


# Tres listas más que revisan TODAS las vías de la respuesta. Igual que el Road
# Width, su memoria son los archivos publicados (no engordan scan_state.json) y
# cada segmento va como lista; las tres comparten las posiciones de los campos.
_sinvel_celda = {}    # id -> segmento sin límite de velocidad en algún sentido
_camaras_celda = {}   # id -> segmento marcado con cámara de velocidad promedio
_vencidas_celda = {}  # id -> segmento con restricciones cuya fecha ya pasó
# f: sentido al que le falta el límite (1=A→B, 2=B→A, 3=los dos); s: sentidos del segmento
CAMPOS_SINVEL = ["id", "lat", "lon", "rt", "f", "s", "ciudad", "nombre", "c", "ed", "ef"]
# d: sentido con cámara (1=A→B, 2=B→A, 3=los dos); vel: límite en ese sentido
CAMPOS_CAMARAS = ["id", "lat", "lon", "rt", "d", "vel", "ciudad", "nombre", "c", "ed", "ef"]
# n: restricciones vencidas; fin: fecha en que terminó la última de ellas
CAMPOS_VENCIDAS = ["id", "lat", "lon", "rt", "n", "fin", "ciudad", "nombre", "c", "ed", "ef"]


def sin_limite(seg):
    """Sentidos permitidos del segmento que no tienen límite de velocidad.

    Devuelve (falta, sentidos) con el mismo significado que sin_ancho().
    """
    ida = bool(seg.get("fwdDirection"))
    reg = bool(seg.get("revDirection"))
    if not ida and not reg:
        ida = reg = True  # sentido sin definir: se revisan los dos
    falta = 0
    if ida and not seg.get("fwdMaxSpeed"):
        falta |= 1
    if reg and not seg.get("revMaxSpeed"):
        falta |= 2
    return falta, (2 if ida and reg else 1)


def camara_promedio(seg):
    """Sentidos marcados con cámara de velocidad promedio (1=A→B, 2=B→A, 3=los dos).

    Waze lo guarda en el primer bit de fwdFlags y revFlags (comprobado con los
    segmentos de la QRO-100 que tienen la casilla marcada).
    """
    d = 0
    try:
        if int(seg.get("fwdFlags") or 0) & 1:
            d |= 1
        if int(seg.get("revFlags") or 0) & 1:
            d |= 2
    except (TypeError, ValueError):
        return 0
    return d


_RE_FECHA_ISO = re.compile(r"^\s*(\d{4})-(\d{2})-(\d{2})")
_muestras_restr = []  # para la bitácora: las primeras restricciones con fechas de la corrida


def _fin_de_restriccion(v):
    """Fecha de fin de un periodo de restricción como AAAA-MM-DD ('' si no se entiende)."""
    if isinstance(v, bool):
        return ""
    if isinstance(v, (int, float)) and v > 0:
        try:
            return datetime.fromtimestamp(v / 1000 if v > 1e11 else v,
                                          timezone.utc).strftime("%Y-%m-%d")
        except (ValueError, OSError, OverflowError):
            return ""
    if isinstance(v, str):
        m = _RE_FECHA_ISO.match(v)
        if m:
            return "-".join(m.groups())
    return ""


def restricciones_vencidas(seg, hoy):
    """Fechas de fin (AAAA-MM-DD) de las restricciones del segmento que ya vencieron.

    Una restricción cuenta como vencida solo si tiene periodos con fecha y
    TODOS terminaron antes de hoy. Las que no tienen fecha de fin (las de
    siempre, o las de pases de peaje) nunca vencen.
    """
    fines = []
    for r in seg.get("restrictions") or []:
        if not isinstance(r, dict):
            continue
        periodos = r.get("timeFrames")
        if len(_muestras_restr) < 3 and "date" in json.dumps(r).lower():
            _muestras_restr.append(1)
            log("muestra de restricción con fechas: " + json.dumps(r, ensure_ascii=False)[:600])
        if not isinstance(periodos, list) or not periodos:
            continue
        ultimo = ""
        for p in periodos:
            fin = _fin_de_restriccion((p or {}).get("endDate")) if isinstance(p, dict) else ""
            if not fin or fin >= hoy:
                ultimo = ""
                break
            ultimo = max(ultimo, fin)
        if ultimo:
            fines.append(ultimo)
    return fines


def cargar_lista_publicada(carpeta, campos):
    """Lee los archivos por estado de una sección y los regresa por celda: idx -> [registros]."""
    info = {}
    try:
        archivos = [f for f in os.listdir(carpeta)
                    if f.endswith(".json") and f != "index.json"]
    except OSError:
        return info
    for fn in archivos:
        d = load_json(os.path.join(carpeta, fn), {})
        if not isinstance(d, dict):
            continue
        edo = d.get("estado") or ""
        for fila in d.get("segmentos") or []:
            if not isinstance(fila, list) or len(fila) != len(campos):
                continue
            r = dict(zip(campos, fila))
            idx = str(r.pop("c"))
            r["edo"] = edo
            info.setdefault(idx, []).append(r)
    return info


def publicar_lista_por_estado(carpeta, campos, info, estados_mx, nombres_mx, panel_na):
    """Escribe <estado>.json e index.json de una sección guardada por celda.

    Regresa lo publicado: estado -> {id: fila}.
    """
    por_estado = {}
    for _idx, regs in info.items():
        for r in regs:
            est = normalizar_estado(r.get("edo", ""), estados_mx)
            if est and est not in nombres_mx:
                continue  # Waze lo da por de otro país (Texas, California…): no se incluye
            if not est:
                # sin ciudad: el estado sale de dónde cae en el mapa
                if panel_na and not estados_mx.dentro_de_alguno(r["lon"], r["lat"]):
                    continue
                est = estados_mx.estado_de(r["lon"], r["lat"])
            por_estado.setdefault(est, {})[r["id"]] = [
                (_idx if c == "c" else r.get(c, "")) for c in campos]
    os.makedirs(carpeta, exist_ok=True)
    slugs = set()
    lista = []
    for est, segs in sorted(por_estado.items()):
        slug = slugify(est)
        slugs.add(slug)
        save_json(os.path.join(carpeta, f"{slug}.json"),
                  {"estado": est, "campos": campos, "segmentos": list(segs.values())},
                  compact=True)
        lista.append({"estado": est, "slug": slug, "total": len(segs)})
    for fn in os.listdir(carpeta):
        if fn.endswith(".json") and fn[:-5] != "index" and fn[:-5] not in slugs:
            os.remove(os.path.join(carpeta, fn))
    total = sum(e["total"] for e in lista)
    save_json(os.path.join(carpeta, "index.json"), {
        "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total": total,
        "estados": lista,
        "tipos": {str(k): v for k, v in ROAD_TYPE_NAMES.items()},
    }, compact=True)
    return por_estado


# "Recién editados con pendientes": hasta cuántos días atrás se mira, cuántos
# se publican (ver aplicar_pendientes) y cómo se llama cada pendiente. "Sin Road
# Width" no entra: son demasiados y tapaban lo demás (tiene su propia sección).
VENTANA_RECIENTES_DIAS = 60
# De este plazo se publican todos: la página de Recién editados muestra tres semanas.
DIAS_COMPLETOS_RECIENTES = 21
MAX_RECIENTES = 8000
MIN_RECIENTES = 300
POR_TEMA_RECIENTES = 100
TEMAS_RECIENTES = {
    "sn": "Sin nombre", "rojo": "En rojo", "sinvel": "Sin límite de velocidad",
    "vel": "Velocidad mal puesta", "lk": "Bloqueo bajo",
    "orto": "Calle mal escrita", "venc": "Restricción vencida",
    "pl": "Place mal escrito", "sd": "Place sin dirección", "pt": "Debería ser área",
}


def cargar_rojos():
    """Lee lo ya publicado en ROJOS_DIR y lo regresa por celda: idx -> [registros].

    Igual que el Road Width: la memoria de la sección son los mismos archivos
    que lee la página, para no engordar scan_state.json.
    """
    info = {}
    try:
        archivos = [f for f in os.listdir(ROJOS_DIR)
                    if f.endswith(".json") and f != "index.json"]
    except OSError:
        return info
    for fn in archivos:
        d = load_json(os.path.join(ROJOS_DIR, fn), {})
        if not isinstance(d, dict):
            continue
        for fila in d.get("segmentos") or []:
            if not isinstance(fila, list) or len(fila) != len(CAMPOS_ROJOS):
                continue
            r = dict(zip(CAMPOS_ROJOS, fila))
            info.setdefault(str(r.pop("c")), []).append(r)
    return info


# Cómo se reconoce una caseta de cobro por su nombre. "Caseta" a secas no basta:
# así se llaman también las casetas de vigilancia de los fraccionamientos.
_RE_CASETA_COBRO = re.compile(r"\bcasetas? de (?:cobro|peaje|cuota)\b|\bplaza de cobro\b", re.I)
_RE_CASETA = re.compile(r"\bcasetas?\b", re.I)
# nombres que por sí solos meten un segmento a la lista aunque no esté marcado
_RE_NOMBRE_PEAJE = re.compile(
    r"\bcasetas? de (?:cobro|peaje|cuota)\b|\bplaza de cobro\b|\btelepeaje\b|\bpeaje\b", re.I)
# hasta dónde se busca el place "Caseta…" que le da nombre a un segmento de peaje
RADIO_CASETA_M = 300


def caseta_cercana(lon, lat, casetas):
    """Nombre del place tipo caseta más cercano (dentro de RADIO_CASETA_M) o ""."""
    cos_lat = math.cos(math.radians(lat)) or 1.0
    mejor, nombre = None, ""
    for (clon, clat, cnom) in casetas:
        d = math.hypot((clon - lon) * cos_lat, clat - lat) * 111320.0
        if d <= RADIO_CASETA_M and (mejor is None or d < mejor):
            mejor, nombre = d, cnom
    return nombre


def pases_de_segmento(seg):
    """Suscripciones de peaje que trae la restricción del segmento."""
    subs = set()
    for r in seg.get("restrictions") or []:
        for lista in ((r or {}).get("driveProfiles") or {}).values():
            if not isinstance(lista, list):
                continue
            for item in lista:
                if isinstance(item, dict):
                    for sub in item.get("subscriptions") or []:
                        if sub:
                            subs.add(str(sub))
    return sorted(subs)


def _ciudad_estado(seg, streets, cities, states):
    """Calle, ciudad y estado del segmento según el catálogo de la respuesta."""
    st = streets.get(seg.get("primaryStreetID"))
    ciudad = edo = ""
    if st and st.get("cityID") in cities:
        c = cities[st.get("cityID")]
        if not c.get("isEmpty"):
            ciudad = (c.get("name") or "").strip()
        e = states.get(c.get("stateID"))
        if e:
            edo = (e.get("name") or "").strip()
    return st, ciudad, edo


FILTRAR_RESTRINGIDAS = False  # lo enciende el Panel NA


def _punto_en_anillo(lon, lat, anillo):
    """Point-in-polygon clásico (rayo horizontal)."""
    dentro = False
    n = len(anillo)
    j = n - 1
    for i in range(n):
        xi, yi = anillo[i][0], anillo[i][1]
        xj, yj = anillo[j][0], anillo[j][1]
        if (yi > lat) != (yj > lat):
            corte = (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi
            if lon < corte:
                dentro = not dentro
        j = i
    return dentro


def areas_restringidas(data):
    """Polígonos que el propio Waze marca como NO editables en este entorno.

    En la respuesta vienen como restrictedEditingAreas con type INVALID_ENV:
    son las zonas que pertenecen al otro servidor (copias huérfanas que se ven
    en el editor pero no existen en el mapa vivo). Solo se aplica al Panel NA.
    """
    if not FILTRAR_RESTRINGIDAS:
        return []
    anillos = []
    for a in _objetos(data, "restrictedEditingAreas"):
        geo = (a or {}).get("geometry") or {}
        coords = geo.get("coordinates") or []
        if geo.get("type") == "Polygon":
            coords = [coords]
        for poly in coords:
            if poly and len(poly[0]) >= 4:
                anillos.append(poly[0])  # anillo exterior
    # Waze recorta el polígono al bbox pedido, y además devuelve segmentos que
    # solo TOCAN ese bbox (su punto medio puede caer fuera). Si la zona
    # restringida cubre el bbox completo, la celda entera es del otro servidor:
    # nada de lo que venga en esa respuesta se puede editar aquí.
    bb = data.get("_bbox_pedido") if isinstance(data, dict) else None
    if anillos and bb:
        eps = 1e-6
        for anillo in anillos:
            xs = [p[0] for p in anillo]
            ys = [p[1] for p in anillo]
            if (min(xs) <= bb[0] + eps and max(xs) >= bb[2] - eps
                    and min(ys) <= bb[1] + eps and max(ys) >= bb[3] - eps):
                return "TODO"
    return anillos


def en_area_restringida(anillos, lon, lat):
    return any(_punto_en_anillo(lon, lat, a) for a in anillos)


def repartir_por_estado(crudo, estados_mx, estado_celda):
    """Ediciones de champs de una celda, por estado: {estado: {userName: n}}.

    crudo trae (estado según Waze, userName) -> ids. El estado sale de la
    ciudad del segmento o del place; si no tiene (calle sin ciudad), se usa
    el estado donde cae el centro de la celda.
    """
    out = {}
    for (edo, un), ids in crudo.items():
        est = normalizar_estado(edo, estados_mx) or estado_celda
        d = out.setdefault(est, {})
        d[un] = d.get(un, 0) + len(ids)
    return out


# Vías que cuentan como "la calle más cercana" de un place: todas las que se
# piden, rampas incluidas. Los caminos de estacionamiento (tipo 20) son los
# únicos que no cuentan: ni siquiera se piden.
TIPOS_CALLE_PLACE = {1, 2, 3, 4, 6, 7, 8, 17, 22}
# De esas, las que se piden SOLO para esto (terracería, privadas y callejones):
# se apartan al llegar y ninguna otra revisión las ve.
TIPOS_SOLO_PLACES = {8, 17, 22}


def punto_de_entrada(ven):
    """Punto de entrada de un place (el principal si tiene varios) o None."""
    primero = None
    for e in (ven.get("entryExitPoints") or []):
        if not isinstance(e, dict):
            continue
        c = (e.get("point") or {}).get("coordinates")
        try:
            p = (float(c[0]), float(c[1]))
        except (TypeError, ValueError, IndexError):
            continue
        if e.get("primary"):
            return p
        if primero is None:
            primero = p
    return primero


def tramos_para_places(segs, streets):
    """Prepara las vías de una celda para buscar la más cercana a un place.

    Devuelve [(lon mín, lat mín, lon máx, lat máx, puntos, tiene_nombre)].
    """
    out = []
    for seg in segs:
        if seg.get("roadType") not in TIPOS_CALLE_PLACE:
            continue
        geom = seg.get("geometry") or seg.get("geoJSONGeometry") or {}
        try:
            pts = [(float(p[0]), float(p[1])) for p in (geom.get("coordinates") or [])]
        except (TypeError, ValueError, IndexError):
            continue
        if not pts:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        con_nombre = bool(nombre_de_calle(streets.get(seg.get("primaryStreetID"))))
        out.append((min(xs), min(ys), max(xs), max(ys), pts, con_nombre))
    return out


def calle_cercana_tiene_nombre(lon, lat, tramos):
    """¿Tiene nombre la vía más cercana al punto? None si no hay ninguna vía.

    Distancias planas en grados con el coseno de la latitud: a esta escala
    basta para saber cuál queda más cerca.
    """
    cos_lat = math.cos(math.radians(lat)) or 1.0
    mejor, mejor_nombre = None, None
    for (x1, y1, x2, y2, pts, con_nombre) in tramos:
        if mejor is not None:
            # si ni su caja queda más cerca que lo mejor hasta ahora, se salta
            dx = max(x1 - lon, 0.0, lon - x2) * cos_lat
            dy = max(y1 - lat, 0.0, lat - y2)
            if dx * dx + dy * dy > mejor:
                continue
        if len(pts) == 1:
            pares = [(pts[0], pts[0])]
        else:
            pares = zip(pts, pts[1:])
        for a, b in pares:
            ax, ay = (a[0] - lon) * cos_lat, a[1] - lat
            bx, by = (b[0] - lon) * cos_lat, b[1] - lat
            ux, uy = bx - ax, by - ay
            largo2 = ux * ux + uy * uy
            t = -(ax * ux + ay * uy) / largo2 if largo2 else 0.0
            t = max(0.0, min(1.0, t))
            qx, qy = ax + t * ux, ay + t * uy
            d2 = qx * qx + qy * qy
            # con empate gana la que tiene nombre: ante la duda, se marca
            if mejor is None or d2 < mejor or (d2 == mejor and con_nombre):
                mejor, mejor_nombre = d2, con_nombre
    return mejor_nombre


def analizar_respuesta(data, tipos_con_nombre, min_metros=0):
    """Extrae de la respuesta los segmentos sin nombre + sugerencia de nombre."""
    segs = _objetos(data, "segments")
    # todas las vías, para saber cuál es la calle más cercana de cada place
    _segs_para_places = segs
    _tramos_pl = None  # se arma solo si hace falta
    # terracería, privadas y callejones se piden solo para eso: fuera de aquí
    segs = [s for s in segs if s.get("roadType") not in TIPOS_SOLO_PLACES
            or s.get("roadType") in tipos_con_nombre]
    # descartar lo que cae en zonas no editables de este entorno (Panel NA)
    _restr = areas_restringidas(data)
    if _restr == "TODO":
        segs = []  # la celda completa pertenece al otro servidor
    elif _restr:
        _vivos = []
        for _s in segs:
            _lo, _la = punto_medio(_s)
            if _lo is None or not en_area_restringida(_restr, _lo, _la):
                _vivos.append(_s)
        segs = _vivos
    streets = {s.get("id"): s for s in _objetos(data, "streets")}
    cities = {c.get("id"): c for c in _objetos(data, "cities")}
    states = {s.get("id"): s for s in _objetos(data, "states")}

    # conteo de ediciones recientes de cada editor (cualquier tipo de vía)
    usuarios = {u.get("id"): (u.get("userName") or "") for u in _objetos(data, "users")}
    corte = (time.time() - VENTANA_CHAMPS_DIAS * 86400) * 1000
    for seg in segs:
        if (seg.get("updatedOn") or 0) >= corte:
            un = usuarios.get(seg.get("updatedBy"), "")
            if un:
                _champs_celda.setdefault(un, set()).add(seg.get("id"))
                _st_ch, _ciu_ch, _edo_ch = _ciudad_estado(seg, streets, cities, states)
                _champs_edo_celda.setdefault((_edo_ch, un), set()).add(seg.get("id"))
                if _ciu_ch:
                    _ciudades_celda.setdefault((_edo_ch, _ciu_ch), set()).add(seg.get("id"))

    # lo mismo con los places: vienen en la misma respuesta
    try:
        for ven in _objetos(data, "venues"):
            if ven.get("id") is not None:
                # cómo está el place ahora; al cerrar la celda se compara con la
                # memoria (comprobar_places_celda) y de ahí salen las ediciones
                _con_fecha = bool(ven.get("updatedOn"))
                _places_vistos_celda[str(ven.get("id"))] = (
                    huella_place(ven),
                    usuarios.get(ven.get("updatedBy") if _con_fecha else ven.get("createdBy"), ""),
                    (ven.get("updatedOn") if _con_fecha else ven.get("createdOn")) or 0,
                    ven.get("createdOn") or 0,
                    _ciudad_estado({"primaryStreetID": ven.get("streetID")},
                                   streets, cities, states)[2]) + _lugar_place(ven)
            if (ven.get("updatedOn") or 0) >= corte and not en_lote_de_waze(ven.get("updatedOn")):
                # las casas siguen sirviendo para reconocer los guardados masivos
                if ven.get("residential"):
                    _casas_dia_celda.setdefault(_fecha_corta(ven.get("updatedOn")),
                                                set()).add(ven.get("id"))
    except Exception:
        pass

    # candados bajos en vías importantes (FW, MH, Ramp, mH)
    for seg in segs:
        req = REQ_CANDADO.get(seg.get("roadType")) or REQ_CANDADO_EXTRA.get(seg.get("roadType"))
        if not req:
            continue
        lr = seg.get("lockRank")
        lock = lr + 1 if isinstance(lr, int) else 1
        if lock >= req:
            continue
        lon_c, lat_c = punto_medio(seg)
        if lon_c is None:
            continue
        ciudad_c, edo_c = "", ""
        stc = streets.get(seg.get("primaryStreetID"))
        nombre_c = nombre_de_calle(stc) or ""
        if seg.get("roadType") == 2 and not nombre_c:
            # una avenida principal sin nombre se atiende en la lista de
            # segmentos sin nombre, no en la de bloqueos
            continue
        if stc and stc.get("cityID") in cities:
            cc = cities[stc.get("cityID")]
            if not cc.get("isEmpty"):
                ciudad_c = (cc.get("name") or "").strip()
            edoo = states.get(cc.get("stateID"))
            if edoo:
                edo_c = (edoo.get("name") or "").strip()
        _candados_celda[seg.get("id")] = {
            "id": seg.get("id"), "lat": round(lat_c, 6), "lon": round(lon_c, 6),
            "rt": seg.get("roadType"), "lk": lock, "req": req,
            "ciudad": ciudad_c, "edo": edo_c,
            "nombre": nombre_c,
        }

    # nombres de calle mal escritos (una entrada por calle, no por segmento)
    if REVISAR_ORTOGRAFIA:
        for seg in segs:
            sid = seg.get("primaryStreetID")
            if sid is None:
                continue
            if str(sid) in _ortografia_celda:  # otro tramo de la misma calle
                _ortografia_celda[str(sid)]["n"] += 1
                continue
            st_o, ciudad_o, edo_o = _ciudad_estado(seg, streets, cities, states)
            nom_o = nombre_de_calle(st_o)
            if not nom_o:
                continue
            sug_o, palabras_o = revisar_ortografia(nom_o)
            if not sug_o:
                continue
            lon_o, lat_o = punto_medio(seg)
            if lon_o is None:
                continue
            _ortografia_celda[str(sid)] = {
                "sid": str(sid), "id": seg.get("id"),
                "lat": round(lat_o, 6), "lon": round(lon_o, 6),
                "nombre": nom_o, "sug": sug_o,
                "pal": sorted(set(palabras_o)),
                "rt": seg.get("roadType"),
                "ciudad": ciudad_o, "edo": edo_o,
                "n": 1,  # tramos con ese nombre (se van sumando)
            }

    # comentarios de mapa (map notes): asunto, descripción, candado y autores
    if PEDIR_COMENTARIOS:
        for com in _objetos(data, "mapComments"):
            lon_m, lat_m = centro_geometria(com.get("geometry"))
            if lon_m is None:
                continue
            lr_m = com.get("lockRank")
            _cre = _fecha_corta(com.get("createdOn"))
            _act = _fecha_corta(com.get("updatedOn"))
            _fin = _fecha_corta(com.get("endDate"))
            conv = []
            for msg in (com.get("conversation") or []):
                if not isinstance(msg, dict):
                    continue
                txt = (msg.get("text") or "").strip()
                if not txt:
                    continue
                conv.append({
                    "u": usuarios.get(msg.get("userID"), "") or "",
                    "t": txt[:400],
                    "f": _fecha_corta(msg.get("createdOn")),
                })
            reg_m = {
                "id": str(com.get("id")),
                "lat": round(lat_m, 6), "lon": round(lon_m, 6),
                "asunto": (com.get("subject") or "").strip()[:150],
                "desc": (com.get("body") or "").strip()[:400],
                "lk": (lr_m + 1 if isinstance(lr_m, int) else 1),
                "autor": usuarios.get(com.get("createdBy"), "") or "",
                "editor": usuarios.get(com.get("updatedBy"), "") or "",
                "creado": _cre, "editado": _act, "fin": _fin,
            }
            if conv:
                reg_m["conv"] = conv[:60]  # hilos larguísimos se recortan
            _comentarios_celda[str(com.get("id"))] = reg_m

    # Segmentos de peaje: los que tienen marcada la casilla de peaje en algún
    # sentido, los que por su nombre son caseta o telepeaje, y los que traen
    # restricción de pases (IAVE, PASE, TELEVía, VIAPASS…). También se miran las
    # vías apartadas para los places: hay carriles de telepeaje puestos como
    # camino privado.
    _segs_peaje = segs
    if _restr != "TODO":
        _ya_p = {id(s) for s in segs}
        _aparte_p = [s for s in _segs_para_places if id(s) not in _ya_p
                     and s.get("roadType") in TIPOS_SOLO_PLACES]
        if _restr:
            _aparte_p = [s for s in _aparte_p
                         if punto_medio(s)[0] is None
                         or not en_area_restringida(_restr, *punto_medio(s))]
        if _aparte_p:
            _segs_peaje = list(segs) + _aparte_p
    _casetas_pl = None  # places que se llaman "Caseta…": se arma solo si hace falta
    for seg in _segs_peaje:
        subs = pases_de_segmento(seg)
        # peaje marcado: 1 = sentido A→B, 2 = sentido B→A, 3 = los dos
        pj = (1 if seg.get("fwdToll") else 0) | (2 if seg.get("revToll") else 0)
        stp, ciudad_p, edo_p = _ciudad_estado(seg, streets, cities, states)
        nombre_p = nombre_de_calle(stp) or ""
        if not subs and not pj and not _RE_NOMBRE_PEAJE.search(nombre_p):
            continue
        lon_p, lat_p = punto_medio(seg)
        if lon_p is None:
            continue
        reg_p = {
            "id": seg.get("id"), "lat": round(lat_p, 6), "lon": round(lon_p, 6),
            "rt": seg.get("roadType"), "pases": subs,
            "lk": (seg.get("lockRank") + 1) if isinstance(seg.get("lockRank"), int) else 1,
            "ciudad": ciudad_p, "edo": edo_p,
            "nombre": nombre_p,
            "pj": pj,
        }
        # nombre de la caseta: el del propio segmento si se llama así; si no,
        # el del place "Caseta…" que quede cerca
        # ("Caseta X" a secas solo vale si el segmento sí es de peaje o tiene pases)
        caseta_p = nombre_p if (_RE_CASETA_COBRO.search(nombre_p)
                                or ((pj or subs) and _RE_CASETA.search(nombre_p))) else ""
        if not caseta_p and PEDIR_PLACES:
            if _casetas_pl is None:
                _casetas_pl = []
                for _v in _objetos(data, "venues"):
                    _nv = (_v.get("name") or "").strip()
                    if _nv and (_RE_CASETA_COBRO.search(_nv)
                                or (_RE_CASETA.search(_nv) and "JUNCTION_INTERCHANGE"
                                    in (_v.get("categories") or []))):
                        _lv, _av = centro_geometria(_v.get("geometry"))
                        if _lv is not None:
                            _casetas_pl.append((_lv, _av, _nv))
            if _casetas_pl:
                caseta_p = caseta_cercana(lon_p, lat_p, _casetas_pl)
        if caseta_p:
            reg_p["cas"] = caseta_p[:120]
        # nombres alternos (ahí suele venir la carretera: "MEX-15D")
        _alt_p = []
        for _sid in (seg.get("streetIDs") or [])[:6]:
            _na = nombre_de_calle(streets.get(_sid))
            if _na and _na != nombre_p and _na not in _alt_p:
                _alt_p.append(_na[:80])
        if _alt_p:
            reg_p["alt"] = _alt_p[:3]
        _pases_celda[seg.get("id")] = reg_p

    # segmentos con límite de velocidad mal puesto (no termina en 0 ni en 5)
    for seg in segs:
        malas = velocidades_raras(seg)
        if not malas:
            continue
        lon_v, lat_v = punto_medio(seg)
        if lon_v is None:
            continue
        stv, ciudad_v, edo_v = _ciudad_estado(seg, streets, cities, states)
        _velocidades_celda[seg.get("id")] = {
            "id": seg.get("id"), "lat": round(lat_v, 6), "lon": round(lon_v, 6),
            "rt": seg.get("roadType"),
            "vel": malas,   # {"ida": 11} o {"ida": 11, "regreso": 38}
            "lk": (seg.get("lockRank") + 1) if isinstance(seg.get("lockRank"), int) else 1,
            "ciudad": ciudad_v, "edo": edo_v,
            "nombre": nombre_de_calle(stv) or "",
        }

    # autopistas y carreteras (FW, MH, mH) sin Road Width en algún sentido
    for seg in segs:
        if seg.get("roadType") not in TIPOS_ANCHO:
            continue
        falta_a, sentidos_a = sin_ancho(seg)
        if not falta_a:
            continue
        lon_a, lat_a = punto_medio(seg)
        if lon_a is None:
            continue
        sta, ciudad_a, edo_a = _ciudad_estado(seg, streets, cities, states)
        _ancho_celda[seg.get("id")] = {
            "id": seg.get("id"), "lat": round(lat_a, 5), "lon": round(lon_a, 5),
            "rt": seg.get("roadType"), "f": falta_a, "s": sentidos_a,
            "ciudad": ciudad_a, "edo": edo_a,
            "nombre": nombre_de_calle(sta) or "",
        }

    # segmentos en rojo (sin confirmar), de cualquier tipo de vía: también
    # terracerías, privadas y callejones, que arriba se apartaron
    # (si una respuesta grande llega sin calle en NINGÚN segmento, el dato vino
    # incompleto: no se marca todo en rojo por un fallo del servidor)
    _sin_calle_r = sum(1 for s in _segs_para_places if s.get("primaryStreetID") is None)
    if _restr != "TODO" and _sin_calle_r and not (
            _sin_calle_r > 30 and _sin_calle_r == len(_segs_para_places)):
        _con_ciudad = None  # (lon, lat, ciudad, estado) de las vías vecinas; solo si hace falta
        for seg in _segs_para_places:
            if seg.get("primaryStreetID") is not None or seg.get("id") is None:
                continue
            lon_r, lat_r = punto_medio(seg)
            if lon_r is None:
                continue
            if _restr and en_area_restringida(_restr, lon_r, lat_r):
                continue
            if _con_ciudad is None:
                _con_ciudad = []
                for _s2 in _segs_para_places:
                    if _s2.get("primaryStreetID") is None:
                        continue
                    _ciu2, _edo2 = _ciudad_estado(_s2, streets, cities, states)[1:3]
                    if not _ciu2 or (ZONA_SOLO_MX and not ZONA_SOLO_MX(_edo2)):
                        continue
                    _lo2, _la2 = punto_medio(_s2)
                    if _lo2 is None or (_restr and en_area_restringida(_restr, _lo2, _la2)):
                        continue
                    _con_ciudad.append((_lo2, _la2, _ciu2, _edo2))
            zona_r = edo_r = ""
            if _con_ciudad:
                _cos_r = math.cos(math.radians(lat_r)) or 1.0
                _cerca = min(_con_ciudad, key=lambda p: ((p[0] - lon_r) * _cos_r) ** 2
                             + (p[1] - lat_r) ** 2)
                # a más de ~3 km ya no se puede decir que está "cerca de" esa ciudad
                if (((_cerca[0] - lon_r) * _cos_r) ** 2 + (_cerca[1] - lat_r) ** 2) ** 0.5 <= 0.027:
                    zona_r = _cerca[2]
                    edo_r = _cerca[3]   # el estado de esa vía vecina, según Waze
            _rojos_celda[seg.get("id")] = {
                "id": seg.get("id"), "lat": round(lat_r, 5), "lon": round(lon_r, 5),
                "rt": seg.get("roadType"), "m": int(round(largo_metros(seg))),
                "zona": zona_r, "edo": edo_r,
            }

    # sin límite de velocidad, con cámara de velocidad promedio y con
    # restricciones vencidas: se revisan todas las vías que sí son de este servidor
    if _restr == "TODO":
        _segs_todos = []
    elif _restr:
        _segs_todos = [s for s in _segs_para_places
                       if punto_medio(s)[0] is None
                       or not en_area_restringida(_restr, *punto_medio(s))]
    else:
        _segs_todos = _segs_para_places
    # "hoy" en hora del centro de México, para no dar por vencido lo que vence hoy
    _hoy_mx = (datetime.now(timezone.utc) - timedelta(hours=6)).strftime("%Y-%m-%d")
    for seg in _segs_todos:
        if seg.get("id") is None:
            continue
        falta_l, sentidos_l = sin_limite(seg)
        cam_l = camara_promedio(seg)
        venc_l = restricciones_vencidas(seg, _hoy_mx) if seg.get("restrictions") else []
        if not (falta_l or cam_l or venc_l):
            continue
        lon_l, lat_l = punto_medio(seg)
        if lon_l is None:
            continue
        stl, ciudad_l, edo_l = _ciudad_estado(seg, streets, cities, states)
        _base_l = {
            "id": seg.get("id"), "lat": round(lat_l, 5), "lon": round(lon_l, 5),
            "rt": seg.get("roadType"), "ciudad": ciudad_l, "edo": edo_l,
            "nombre": nombre_de_calle(stl) or "",
        }
        if falta_l:
            _sinvel_celda[seg.get("id")] = dict(_base_l, f=falta_l, s=sentidos_l)
        if cam_l:
            _vels = [str(v) for v in ((seg.get("fwdMaxSpeed") if cam_l & 1 else None),
                                      (seg.get("revMaxSpeed") if cam_l & 2 else None)) if v]
            _camaras_celda[seg.get("id")] = dict(
                _base_l, d=cam_l, vel=" / ".join(dict.fromkeys(_vels)))
        if venc_l:
            _vencidas_celda[seg.get("id")] = dict(_base_l, n=len(venc_l), fin=max(venc_l))

    # último editor y fecha de edición de lo que entró a las listas de segmentos
    _seg_por_id = {s.get("id"): s for s in _segs_para_places}
    for _lista_e in (_candados_celda, _pases_celda, _velocidades_celda, _ancho_celda,
                     _ortografia_celda, _rojos_celda, _sinvel_celda, _camaras_celda,
                     _vencidas_celda):
        for _reg_e in _lista_e.values():
            _seg_e = _seg_por_id.get(_reg_e.get("id"))
            if _seg_e is not None:
                _reg_e.update(ultima_edicion(_seg_e, usuarios))

    # places (venues): nombres mal escritos y places sin calle
    if PEDIR_PLACES and _restr != "TODO":
        for ven in _objetos(data, "venues"):
            vid = ven.get("id")
            if vid is None:
                continue
            lon_pl, lat_pl = centro_geometria(ven.get("geometry"))
            if lon_pl is None:
                continue
            if _restr and en_area_restringida(_restr, lon_pl, lat_pl):
                continue
            nom_pl = (ven.get("name") or "").strip()
            st_pl = streets.get(ven.get("streetID"))
            calle_pl = nombre_de_calle(st_pl)
            cats_pl = [str(c) for c in (ven.get("categories") or [])[:3]]
            # los ríos, lagunas, puentes y demás accidentes geográficos no
            # llevan calle: no son domicilios y no entran en esta regla
            exenta_pl = any(c in SIN_CALLE_EXENTAS for c in cats_pl)
            # "sin dirección" = sin calle, como su script
            sin_dir = 0 if (calle_pl or exenta_pl) else 1
            if sin_dir:
                # Se mide desde el punto de entrada del place (si tiene) y no
                # desde su centro: en un área grande quedan lejos uno del otro.
                # Si la calle más cercana a ese punto tampoco tiene nombre, no
                # hay calle que ponerle y no se marca.
                _ref_pl = punto_de_entrada(ven) or (lon_pl, lat_pl)
                _bb_pl = data.get("_bbox_pedido") if isinstance(data, dict) else None
                if _bb_pl and not (_bb_pl[0] <= _ref_pl[0] <= _bb_pl[2]
                                   and _bb_pl[1] <= _ref_pl[1] <= _bb_pl[3]):
                    # ese punto cae en otra celda y aquí no vienen sus calles:
                    # lo decide la celda donde sí cae
                    sin_dir = 0
                else:
                    if _tramos_pl is None:
                        _tramos_pl = tramos_para_places(_segs_para_places, streets)
                    if calle_cercana_tiene_nombre(_ref_pl[0], _ref_pl[1], _tramos_pl) is False:
                        sin_dir = 0
            es_area_pl = (ven.get("geometry") or {}).get("type") != "Point"
            punto_pl = 1 if es_punto_que_debe_ser_area(cats_pl, es_area_pl, nom_pl) else 0
            sug_pl = fix_grammar(nom_pl) if necesita_correccion(nom_pl) else ""
            if sug_pl == nom_pl:
                sug_pl = ""
            if not sin_dir and not sug_pl and not punto_pl:
                continue
            ciudad_pl = edo_pl = ""
            if st_pl and st_pl.get("cityID") in cities:
                c_pl = cities[st_pl.get("cityID")]
                if not c_pl.get("isEmpty"):
                    ciudad_pl = (c_pl.get("name") or "").strip()
                e_pl = states.get(c_pl.get("stateID"))
                if e_pl:
                    edo_pl = (e_pl.get("name") or "").strip()
            lr_pl = ven.get("lockRank")
            reg_pl = {
                "id": str(vid),
                "lat": round(lat_pl, 6), "lon": round(lon_pl, 6),
                "nom": nom_pl[:140],
                "calle": calle_pl[:140],
                "ciudad": ciudad_pl, "edo": edo_pl,
                "lk": (lr_pl + 1) if isinstance(lr_pl, int) else 1,
                "cat": cats_pl,
                "area": 1 if (ven.get("geometry") or {}).get("type") != "Point" else 0,
            }
            reg_pl.update(ultima_edicion(ven, usuarios))
            if en_lote_de_waze(ven.get("updatedOn")):
                # la fecha es la del guardado masivo de Waze, no la de la edición
                reg_pl.pop("ef", None)
            if sin_dir:
                reg_pl["sd"] = 1
            if punto_pl:
                reg_pl["pt"] = 1   # debería ser área y está como punto
            if sug_pl:
                reg_pl["sug"] = sug_pl[:140]
                # siglas que la propuesta aplastaría: casi siempre significa que
                # falta esa palabra en la lista de permitidas, no que esté mal
                _sig_pl = siglas_aplastadas(nom_pl, sug_pl)
                if _sig_pl:
                    reg_pl["sig"] = _sig_pl[:6]
            if ven.get("residential"):
                reg_pl["res"] = 1   # punto de domicilio (RPP)
            if ven.get("houseNumber"):
                reg_pl["num"] = str(ven.get("houseNumber"))[:20]
            _places_celda[str(vid)] = reg_pl

    # nombre por segmento (para sugerencias) y conectividad por nodos
    nombre_seg = {}
    nodos = {}  # nodeID -> [segmento_ids]
    info = {}
    for seg in segs:
        sid = seg.get("id")
        if sid is None:
            continue
        st = streets.get(seg.get("primaryStreetID"))
        nombre_seg[sid] = nombre_de_calle(st)
        info[sid] = seg
        for nk in ("fromNodeID", "toNodeID"):
            nid = seg.get(nk)
            if nid is not None:
                nodos.setdefault(nid, []).append(sid)

    hallazgos = []
    for seg in segs:
        sid = seg.get("id")
        if sid is None:
            continue
        rt = seg.get("roadType")
        if rt not in tipos_con_nombre:
            continue
        if seg.get("junctionID"):  # rotonda: puede ir sin nombre
            continue
        if nombre_seg.get(sid):
            continue  # sí tiene nombre
        if min_metros:
            largo = largo_metros(seg)
            if largo is not None and largo < min_metros:
                continue  # segmento muy corto: no se reporta
        lon, lat = punto_medio(seg)
        if lon is None:
            continue

        # sugerencia estilo GAIA: nombre de la vialidad conectada que continúa
        sugerencias = {}
        for nk in ("fromNodeID", "toNodeID"):
            nid = seg.get(nk)
            for vecino in nodos.get(nid, []):
                if vecino == sid:
                    continue
                nom = nombre_seg.get(vecino, "")
                if not nom:
                    continue
                peso = 1
                if info[vecino].get("roadType") == rt:
                    peso += 2  # mismo tipo de vía: probable continuación
                sugerencias[nom] = sugerencias.get(nom, 0) + peso
        sugerido = max(sugerencias, key=sugerencias.get) if sugerencias else ""

        ciudad = ""
        estado_wz = ""
        st = streets.get(seg.get("primaryStreetID"))
        if st and st.get("cityID") in cities:
            c = cities[st.get("cityID")]
            if not c.get("isEmpty"):
                ciudad = (c.get("name") or "").strip()
            edo = states.get(c.get("stateID"))
            if edo:
                estado_wz = (edo.get("name") or "").strip()

        geom = seg.get("geometry") or seg.get("geoJSONGeometry") or {}
        hallazgos.append({
            "id": sid,
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "rt": rt,
            "ciudad": ciudad,
            "edo": estado_wz,   # estado según Waze (el dato bueno)
            "sug": "",          # nombre según INEGI (se llena después)
            "conf": 0,           # % de confianza INEGI
            "vec": sugerido,     # respaldo: nombre de la vialidad vecina
            "_coords": geom.get("coordinates") or [],
        })
        hallazgos[-1].update(ultima_edicion(seg, usuarios))
    return hallazgos, len(segs)


def enriquecer_con_inegi(hallazgos, inegi, limite, previas=None):
    """Consulta el INEGI (como GAIA) para cada segmento sin nombre encontrado.

    Solo se conservan los segmentos con nombre del INEGI al 100% y sin
    empate (los mismos que GAIA marca como aplicables). Si el INEGI no
    responde hoy pero el segmento ya tenía nombre al 100% en una corrida
    anterior, se conserva ese nombre (el INEGI a veces contesta vacío).
    """
    pendientes = []  # (hallazgo, coords) que sí hay que preguntarle al INEGI
    for h in hallazgos:
        coords = h.pop("_coords", [])
        if inegi is None:
            continue
        conocido, nombre_mem = inegi.recordar(h["id"], coords)
        if not conocido:
            nombre_mem = inegi.sembrar(h, coords, previas)
            conocido = bool(nombre_mem)
        if conocido:
            # el INEGI ya contestó por este segmento y no ha cambiado de forma
            if nombre_mem:
                h["sug"] = nombre_mem
                h["conf"] = 100
            continue
        pendientes.append((h, coords))
    if inegi is None:
        return hallazgos
    respuestas = inegi.sugerir_varios([c for _h, c in pendientes], limite)
    for (h, coords), resp in zip(pendientes, respuestas):
        if resp is None:  # se acabó el tiempo antes de llegar a este
            continue
        nombre, conf, empatado, fallo = resp
        if not fallo:
            aplica = bool(nombre) and conf >= 100 and not empatado
            # un "no" que contradice a la vuelta pasada no se guarda: puede ser un
            # vacío pasajero del INEGI, y así se vuelve a preguntar en la siguiente
            if aplica or not (previas and str(h["id"]) in previas):
                inegi.anotar(h["id"], coords, nombre if aplica else "")
        # como GAIA: solo valen los resultados al 100% y sin empate
        if not fallo and nombre and conf >= 100 and not empatado:
            h["sug"] = nombre
            h["conf"] = 100
        elif fallo and previas and str(h["id"]) in previas:
            # el INEGI no contestó hoy: conservamos el nombre de otra corrida.
            # Si contestó y ya no da el 100%, el segmento se cae solo: así una
            # sugerencia vieja no se queda pegada para siempre.
            h["sug"] = previas[str(h["id"])]
            h["conf"] = 100
    return [h for h in hallazgos if h.get("sug")]


def escanear_bbox(sesion, env, bbox, tipos, pausa, contador, profundidad=0, min_metros=0):
    """Escanea un bbox; si el servidor dice que es muy grande, lo parte en 4."""
    try:
        data = pedir_celda(sesion, env, bbox, pausa, tipos)
        contador["req"] += 1
        h, n = analizar_respuesta(data, tipos, min_metros)
        contador["segs"] += n
        return h
    except AreaError:
        contador["req"] += 1
        if profundidad >= 5:
            return []
        x1, y1, x2, y2 = bbox
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        out = []
        for sub in ([x1, y1, mx, my], [mx, y1, x2, my],
                    [x1, my, mx, y2], [mx, my, x2, y2]):
            out.extend(escanear_bbox(sesion, env, sub, tipos, pausa,
                                     contador, profundidad + 1, min_metros))
        return out


def detectar_entorno(cfg, pausa):
    """Averigua en qué servidor (usa/row) vive México y si hay acceso sin login."""
    errores = {}
    for env in ORDEN_ENTORNOS:
        try:
            s = nueva_sesion(env)
            data = pedir_celda(s, env, BBOX_PRUEBA, pausa)
            segs = _objetos(data, "segments")
            log(f"Entorno '{env}': {len(segs)} segmentos en la zona de prueba")
            if segs:
                return env, s
        except AreaError:
            # área excedida = el servidor SÍ respondió; probamos un bbox chico
            try:
                s = nueva_sesion(env)
                chico = [-103.37, 20.665, -103.36, 20.672]
                data = pedir_celda(s, env, chico, pausa)
                if _objetos(data, "segments"):
                    return env, s
            except Exception as e2:
                errores[env] = repr(e2)
        except Exception as e:
            errores[env] = repr(e)
            log(f"Entorno '{env}' falló: {e}")
    raise AuthError(f"Ningún servidor respondió con datos. Detalle: {errores}")


# ------------------------------------------------------------------- almacén
def cargar_almacen():
    """Carga docs/data/estados/*.json -> {estado: {seg_id_str: registro}}"""
    almacen = {}
    if os.path.isdir(ESTADOS_DIR):
        for fn in os.listdir(ESTADOS_DIR):
            if fn.endswith(".json"):
                d = load_json(os.path.join(ESTADOS_DIR, fn), {})
                estado = d.get("estado")
                if estado:
                    almacen[estado] = d.get("segmentos", {})
    return almacen


def guardar_almacen(almacen, meta):
    os.makedirs(ESTADOS_DIR, exist_ok=True)
    resumen_estados = []
    slugs_actuales = set()
    for estado, segmentos in sorted(almacen.items()):
        # etiquetas del INEGI ("Nd", "Ninguno") que se colaron como nombre
        # en corridas viejas: se limpian al guardar, sin esperar el re-escaneo
        for _sid in [k for k, r in segmentos.items()
                     if _nombre_invalido(r.get("sug") or "")]:
            del segmentos[_sid]
        # sugerencias guardadas antes de la regla del sufijo ("Calle 18-a"):
        # se corrigen al guardar, sin esperar a que el escáner vuelva a pasar
        for _r in segmentos.values():
            if _r.get("sug") and "-" in _r["sug"]:
                _r["sug"] = corregir_sufijo_letra(_r["sug"])
        slug = slugify(estado)
        slugs_actuales.add(slug)
        ciudades = {}
        for reg in segmentos.values():
            c = reg.get("ciudad") or "(sin ciudad)"
            ciudades[c] = ciudades.get(c, 0) + 1
        save_json(os.path.join(ESTADOS_DIR, f"{slug}.json"),
                  {"estado": estado, "segmentos": segmentos}, compact=True)
        resumen_estados.append({
            "estado": estado, "slug": slug, "total": len(segmentos),
            "ciudades": len(ciudades),
        })
    # borrar archivos de estados que ya no tienen segmentos
    for fn in os.listdir(ESTADOS_DIR):
        if fn.endswith(".json") and fn[:-5] not in slugs_actuales:
            os.remove(os.path.join(ESTADOS_DIR, fn))
    resumen = {
        "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "env": meta.get("env", "usa"),
        "total": sum(e["total"] for e in resumen_estados),
        "estados": resumen_estados,
        "progreso": meta.get("progreso", {}),
        "aviso": meta.get("aviso", ""),
        "tipos": {str(k): v for k, v in ROAD_TYPE_NAMES.items()},
    }
    save_json(os.path.join(DATA_DIR, "resumen.json"), resumen)
    return resumen


# ---------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=["test", "completo"], default="completo")
    ap.add_argument("--minutos", type=float, default=240)
    ap.add_argument("--zona", default="",
                    help='Re-escaneo prioritario: nombre de estado, "lat,lon" o "lon1,lat1,lon2,lat2"')
    ap.add_argument("--panel", choices=["row", "na"], default="row",
                    help="na = Panel SVS NA: la franja fronteriza que vive en el servidor NA")
    args = ap.parse_args()

    # el Panel NA usa sus propios archivos de estado y datos (docs/data-na)
    global STATE_PATH, LASTRUN_PATH, DEBUG_PATH, DATA_DIR, ESTADOS_DIR, CANDADOS_DIR
    global PASES_DIR, REQ_CANDADO_EXTRA, COMENTARIOS_DIR, PEDIR_COMENTARIOS
    global ORTOGRAFIA_DIR, REVISAR_ORTOGRAFIA, PALABRAS_MAL, VELOCIDADES_DIR
    global PLACES_DIR, PEDIR_PLACES, ANCHO_DIR, ROJOS_DIR, ZONA_SOLO_MX
    global SINVEL_DIR, CAMARAS_DIR, VENCIDAS_DIR
    global FILTRAR_RESTRINGIDAS
    panel_na = args.panel == "na"
    # secciones que corren en los dos paneles
    PEDIR_COMENTARIOS = True  # notas de mapa
    PEDIR_PLACES = True  # places mal escritos y sin dirección
    REVISAR_ORTOGRAFIA = True  # calles mal escritas
    PALABRAS_MAL = {k.lower(): v for k, v in
                    (load_json(PALABRAS_PATH, {}).get("palabras") or {}).items()}
    log(f"revisión de ortografía: {len(PALABRAS_MAL)} palabras cargadas")
    # Las avenidas principales (PS) deben tener candado 2, así que salen las que
    # están en nivel 1. Empezó solo en el Panel NA y desde hoy corre en los dos.
    # Las PS sin nombre no entran aquí: esas se atienden en segmentos sin nombre.
    REQ_CANDADO_EXTRA = {2: 2}
    if panel_na:
        FILTRAR_RESTRINGIDAS = True  # descartar lo que Waze marca como no editable
        STATE_PATH = os.path.join(BASE, "state", "scan_state_na.json.gz")
        LASTRUN_PATH = os.path.join(BASE, "state", "last_run_na.json")
        DEBUG_PATH = os.path.join(BASE, "state", "debug_na.txt")
        DATA_DIR = os.path.join(BASE, "docs", "data-na")
        ESTADOS_DIR = os.path.join(DATA_DIR, "estados")
        CANDADOS_DIR = os.path.join(DATA_DIR, "candados")
        PASES_DIR = os.path.join(DATA_DIR, "pases")
        COMENTARIOS_DIR = os.path.join(DATA_DIR, "comentarios")
        ORTOGRAFIA_DIR = os.path.join(DATA_DIR, "ortografia")
        VELOCIDADES_DIR = os.path.join(DATA_DIR, "velocidades")
        ANCHO_DIR = os.path.join(DATA_DIR, "ancho")
        ROJOS_DIR = os.path.join(DATA_DIR, "rojos")
        SINVEL_DIR = os.path.join(DATA_DIR, "sinvel")
        CAMARAS_DIR = os.path.join(DATA_DIR, "camaras")
        VENCIDAS_DIR = os.path.join(DATA_DIR, "vencidas")
        PLACES_DIR = os.path.join(DATA_DIR, "places")

    cfg = load_json(CONFIG_PATH, {})
    bbox_mx = cfg.get("bbox", [-118.45, 14.5, -86.65, 32.75])
    celda = cfg.get("celda_grados", 0.2)
    pausa = cfg.get("pausa_segundos", 0.25)
    tipos = set(cfg.get("tipos_con_nombre", [1]))
    min_metros = cfg.get("longitud_minima_metros", 30)
    ciclos_vacia = cfg.get("reescanear_vacias_cada", 5)
    solo_estados = set(cfg.get("solo_estados") or [])
    franja_umbral = cfg.get("franja_umbral_grados", 0.5)
    franja_na = cfg.get("franja_na_grados", 0.6)  # ancho de la franja del Panel NA
    usar_inegi = cfg.get("sugerencias_inegi", True)
    inegi = ConsultorINEGI(cfg.get("pausa_inegi_segundos", 0.15)) if usar_inegi else None
    if inegi is not None:
        try:
            inegi.paralelo = max(1, min(4, int(os.environ.get("INEGI_EN_PARALELO", "1") or 1)))
        except ValueError:
            inegi.paralelo = 1
        inegi.paralelo_pedido = inegi.paralelo
        if inegi.paralelo > 1:
            log(f"INEGI: se pregunta por {inegi.paralelo} segmentos a la vez")
    _mem_inegi = os.environ.get("INEGI_MEMORIA", "").strip()
    if inegi is not None and _mem_inegi:
        log(f"memoria del INEGI: {inegi.cargar_memoria(_mem_inegi)} segmentos recordados")

    inicio = time.time()
    limite = inicio + args.minutos * 60
    estados_mx = EstadosMX(GEOJSON_PATH)
    # nombres válidos de estados mexicanos (para descartar lo que caiga en EUA)
    nombres_mx = {k for k, _r in estados_mx.features} | set(ALIAS_ESTADOS.values())
    if panel_na:
        ZONA_SOLO_MX = lambda _e: normalizar_estado(_e, estados_mx) in nombres_mx
    estado = load_json(STATE_PATH, None)
    if estado is None:
        # memoria de antes de comprimirla (el mismo nombre sin .gz)
        estado = load_json(STATE_PATH[:-3], {})
    contador = {"req": 0, "segs": 0}

    # --- detección de entorno / acceso sin login
    try:
        if panel_na:
            env = "usa"  # el Panel NA siempre lee del servidor NA
            sesion = nueva_sesion(env)
            estado["env"] = env
        elif estado.get("env"):
            env = estado["env"]
            sesion = nueva_sesion(env)
        else:
            env, sesion = detectar_entorno(cfg, pausa)
            estado["env"] = env
        log(f"Usando entorno '{env}' (sin login, como el modo práctica)")
    except Exception as e:
        log(f"ERROR de acceso: {e}")
        os.makedirs(os.path.dirname(DEBUG_PATH), exist_ok=True)
        with open(DEBUG_PATH, "w", encoding="utf-8") as f:
            f.write(f"{datetime.now(timezone.utc).isoformat()}\n{repr(e)}\n")
        almacen = cargar_almacen()
        guardar_almacen(almacen, {"env": estado.get("env", "usa"),
                                  "aviso": "No se pudo acceder a los datos de Waze en la última corrida. "
                                           "Revisa state/debug_ultimo_error.txt"})
        save_json(LASTRUN_PATH, {"ok": False, "error": repr(e),
                                 "fecha": datetime.now(timezone.utc).isoformat()})
        sys.exit(0)

    almacen = cargar_almacen()
    # nombres INEGI al 100% de corridas anteriores (memoria anti-fallas)
    sugs_previas = {}
    for _est, _m in almacen.items():
        for _k, _v in _m.items():
            if _v.get("sug"):
                sugs_previas[_k] = _v["sug"]
    if inegi is not None and inegi.memoria_path:
        inegi.previas_pos = {_k: (_v.get("lat"), _v.get("lon"))
                             for _m in almacen.values() for _k, _v in _m.items()
                             if _v.get("sug")}

    # --- malla
    lon1, lat1, lon2, lat2 = bbox_mx
    cols = max(1, math.ceil((lon2 - lon1) / celda))
    filas = max(1, math.ceil((lat2 - lat1) / celda))
    total_celdas = cols * filas
    # normalizar los ids de celda del almacén al grid actual (por si cambió la malla,
    # p. ej. al pasar de un estado al país completo, sin perder lo ya encontrado)
    for _est, _m in almacen.items():
        for _v in _m.values():
            _c = int((_v["lon"] - lon1) // celda)
            _f = int((_v["lat"] - lat1) // celda)
            if 0 <= _c < cols and 0 <= _f < filas:
                _v["celda"] = str(_f * cols + _c)
    celdas_info = estado.get("celdas", {})  # idx -> {"n": segs, "c": ciclo}
    champs_info = estado.get("champs", {})  # idx -> {userName: segs editados}
    champs_places_info = estado.get("champs_places", {})  # idx -> {userName: places editados}
    # idx -> {estado: {userName: n}}; solo lo traen las celdas ya recorridas con este código
    champs_edo_info = estado.get("champs_edo", {})
    champs_places_edo_info = estado.get("champs_places_edo", {})
    # idx -> {día: {estado: {userName: places}}} y idx -> {día: casas actualizadas}:
    # con eso se reconocen y se descuentan los guardados masivos de Waze
    places_dia_info = estado.get("places_dia", {})
    casas_dia_info = estado.get("casas_dia", {})
    # idx -> {id del place: [userName, día, estado Waze]}: ediciones comprobadas
    places_ok_info = estado.get("places_ok")
    if places_ok_info is None:
        # primera corrida con ediciones comprobadas: lo que se contaba por la
        # fecha de Waze se borra y los places empiezan de cero
        log("Places: se empieza a contar solo ediciones comprobadas (contadores en cero)")
        places_ok_info = {}
        champs_places_info, champs_places_edo_info, places_dia_info = {}, {}, {}
    # places contados en dos celdas (los de la orilla): se quita el repetido y se
    # rehacen los contadores de esas celdas con lo que queda
    for _i in sembrar_duenos_places(places_ok_info):
        try:
            _f, _c = divmod(int(_i), cols)
        except ValueError:
            continue  # celdas del modo prueba
        _ec = estados_mx.estado_de(lon1 + (_c + 0.5) * celda, lat1 + (_f + 0.5) * celda)
        _por_u, _crudo, _crudo_dia = {}, {}, {}
        for _vid, _d in (places_ok_info.get(_i) or {}).items():
            _un, _dia, _edo = _d[0], _d[1], _d[2]
            _por_u[_un] = _por_u.get(_un, 0) + 1
            _crudo.setdefault((_edo, _un), set()).add(_vid)
            _crudo_dia.setdefault(_dia, {}).setdefault((_edo, _un), set()).add(_vid)
        for _tabla, _valor in ((champs_places_info, _por_u),
                               (champs_places_edo_info, repartir_por_estado(_crudo, estados_mx, _ec)),
                               (places_dia_info, {_d: repartir_por_estado(_x, estados_mx, _ec)
                                                  for _d, _x in _crudo_dia.items()})):
            if _valor:
                _tabla[_i] = _valor
            else:
                _tabla.pop(_i, None)
    # idx -> ciudad donde cayeron las ediciones de segmentos de la celda
    ciudad_info = estado.get("ciudad_celda", {})
    _mem_places = os.environ.get("PLACES_MEMORIA", "").strip()
    if _mem_places:
        log(f"memoria de places: {cargar_memoria_places(_mem_places)} celdas recordadas")
    else:
        log("Sin PLACES_MEMORIA: no se pueden comprobar ediciones de places")
    candados_info = estado.get("candados", {})  # idx -> [registros de candado bajo]
    pases_info = estado.get("pases", {})  # idx -> [segmentos con pases de peaje]
    comentarios_info = estado.get("comentarios", {})  # idx -> [notas de mapa]
    ortografia_info = estado.get("ortografia", {})  # idx -> [calles mal escritas]
    velocidades_info = estado.get("velocidades", {})  # idx -> [velocidades raras]
    places_info = estado.get("places", {})  # idx -> [places con problema]
    ancho_info = cargar_ancho()  # idx -> [autopistas y carreteras sin Road Width]
    rojos_info = cargar_rojos()  # idx -> [segmentos en rojo, sin confirmar]
    sinvel_info = cargar_lista_publicada(SINVEL_DIR, CAMPOS_SINVEL)
    camaras_info = cargar_lista_publicada(CAMARAS_DIR, CAMPOS_CAMARAS)
    vencidas_info = cargar_lista_publicada(VENCIDAS_DIR, CAMPOS_VENCIDAS)
    cursor = estado.get("cursor", 0)
    ciclo = estado.get("ciclo", 1)
    if (estado.get("celda_grados") not in (None, celda)
            or estado.get("bbox_escaneo") not in (None, bbox_mx)):
        log("Cambió la zona o el tamaño de celda: reiniciando el recorrido")
        celdas_info, cursor, ciclo = {}, 0, 1
        champs_info = {}
        champs_places_info = {}
        champs_edo_info = {}
        champs_places_edo_info = {}
        places_dia_info = {}
        casas_dia_info = {}
        places_ok_info = {}
        ciudad_info = {}
        _dueno_place.clear()
        MEM_PLACES["celdas"] = {}
        candados_info = {}
        pases_info = {}
        comentarios_info = {}
        ortografia_info = {}
        velocidades_info = {}
        places_info = {}
        ancho_info = {}
        rojos_info = {}
        sinvel_info = {}
        camaras_info = {}
        vencidas_info = {}

    if args.modo == "test":
        log("MODO PRUEBA: escaneando solo el centro de Guadalajara")
        # en rebanadas de 0.05° porque el servidor recorta las áreas grandes
        celdas_a_escanear = []
        _x1, _y1, _x2, _y2 = BBOX_PRUEBA
        _x, _i = _x1, 0
        while _x < _x2:
            celdas_a_escanear.append((f"test{_i}", [_x, _y1, min(_x + 0.05, _x2), _y2]))
            _x += 0.05
            _i += 1
    else:
        celdas_a_escanear = None  # se generan sobre la marcha

    def bbox_de(idx):
        f, c = divmod(idx, cols)
        x1 = lon1 + c * celda
        y1 = lat1 + f * celda
        m = 0.002  # margen para que las sugerencias vean calles vecinas
        return [x1 - m, y1 - m, min(x1 + celda, lon2) + m, min(y1 + celda, lat2) + m]

    # --- re-escaneo prioritario de una zona (estado, punto o bbox)
    indices_zona = []
    if args.zona.strip() and args.modo == "completo":
        z = args.zona.strip()
        estados_nombres = {n.lower(): n for n, _r in estados_mx.features}
        zona_bbox = None
        zona_estado = None
        partes = [p.strip() for p in z.split(",")]
        if z.lower() in estados_nombres:
            zona_estado = estados_nombres[z.lower()]
        elif len(partes) == 4:
            try:
                a, b, c, d = map(float, partes)
                zona_bbox = [min(a, c), min(b, d), max(a, c), max(b, d)]
            except ValueError:
                pass
        elif len(partes) == 2:
            try:
                la, lo = map(float, partes)  # formato lat,lon (como el WME)
                zona_bbox = [lo - 0.15, la - 0.15, lo + 0.15, la + 0.15]
            except ValueError:
                pass
        for idx in range(total_celdas):
            f, c = divmod(idx, cols)
            x1 = lon1 + c * celda
            y1 = lat1 + f * celda
            x2, y2 = min(x1 + celda, lon2), min(y1 + celda, lat2)
            if zona_bbox is not None:
                if x1 <= zona_bbox[2] and x2 >= zona_bbox[0] and y1 <= zona_bbox[3] and y2 >= zona_bbox[1]:
                    indices_zona.append(idx)
            elif zona_estado is not None:
                mxp, myp = (x1 + x2) / 2, (y1 + y2) / 2
                pts9 = [(mxp, myp), (x1, y1), (x2, y1), (x1, y2), (x2, y2),
                        (mxp, y1), (mxp, y2), (x1, myp), (x2, myp)]
                if any(estados_mx.estado_de(px, py) == zona_estado for px, py in pts9):
                    indices_zona.append(idx)
        if indices_zona:
            log(f"RE-ESCANEO PRIORITARIO de '{z}': {len(indices_zona)} celdas en cola")
        else:
            log(f"Zona '{z}' no reconocida (usa nombre de estado, lat,lon o bbox); "
                "se hará el barrido normal")

    escaneadas = []
    hallados_run = 0
    fallos_seguidos = 0
    sesion_usa = None
    celdas_run = set()

    # Celdas que fallaron al pedirlas al WME. Antes se saltaban sin más: el
    # cursor avanzaba y la celda no volvía a tocarse hasta la siguiente vuelta
    # completa al país (semanas), y si volvía a fallar ahí, otra vuelta. Así se
    # quedaron once celdas congeladas desde julio. Ahora se reintentan más
    # adelante en la misma corrida y, si aun así fallan, encabezan la siguiente.
    falladas = deque()       # (idx, intentos) listas para reintentarse ya
    en_espera = []           # (cuándo, idx, intentos) esperando su turno
    para_siguiente = []      # agotaron sus intentos: van a la próxima corrida
    por_cola = set()         # celdas ya rehechas por la cola en esta corrida
    for _p in estado.get("celdas_falladas", []):
        try:
            _i = int(_p[0] if isinstance(_p, (list, tuple)) else _p)
        except (TypeError, ValueError, IndexError):
            continue
        if 0 <= _i < total_celdas:
            falladas.append((_i, 0))
    # Rezagadas: celdas de las que seguimos publicando segmentos pero que el
    # cursor ya dejó atrás dos vueltas o más sin conseguir re-escanearlas. Se
    # recorren desde el almacén, no desde celdas_info, porque una celda que
    # nunca logró escanearse bien no tiene entrada ahí (así estaba la 54360, de
    # Querétaro: 24 segmentos publicados con la foto del 28 de julio).
    # Atraso normal es una vuelta; dos o más significa que algo falló.
    _ya = {i for i, _n in falladas}
    _con_segmentos = {r.get("celda") for _m in almacen.values() for r in _m.values()}
    _rezagadas = []
    for _c in _con_segmentos:
        try:
            _i = int(_c)
        except (TypeError, ValueError):
            continue
        if not (0 <= _i < total_celdas) or _i in _ya:
            continue
        _v = celdas_info.get(str(_i))
        if _v is None or ciclo - _v.get("c", 0) >= 2:
            _rezagadas.append(_i)
    for _i in sorted(_rezagadas)[:MAX_REZAGADAS]:
        falladas.append((_i, 0))
    if falladas:
        log(f"{len(falladas)} celdas atrasadas o fallidas: van primero"
            + (f" (de {len(_rezagadas)} rezagadas, el resto en la próxima corrida)"
               if len(_rezagadas) > MAX_REZAGADAS else ""))

    def cola_pendiente():
        """Lo que falta reintentar, para guardarlo en el estado."""
        vistas, salida = set(), []
        for _i, _n in (list(falladas) + [(i, n) for _c, i, n in en_espera]
                       + [(i, 0) for i in para_siguiente]):
            if _i not in vistas:
                vistas.add(_i)
                salida.append([_i, _n])
        return salida

    def sello_celda(n):
        """Registro de celda escaneada, con fecha y hora (para el mapa)."""
        return {"n": n, "c": ciclo,
                "t": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")}
    pub_cada = cfg.get("publicar_cada_minutos", 40)
    ultima_pub = inicio
    celdas_aplicadas = 0

    def aplicar_pendientes():
        """Vuelca lo escaneado al almacén y guarda los archivos del panel."""
        nonlocal escaneadas, celdas_aplicadas
        celdas_aplicadas += len(escaneadas)
        hoy = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
        # fecha en que se detectó cada segmento por primera vez (se conserva)
        vistos_prev = {}
        for _e, _m in almacen.items():
            for _k, _v in _m.items():
                vistos_prev[_k] = _v.get("visto", "")
        celdas_re = {c for c, _b, _h in escaneadas}
        es_test = args.modo == "test"
        if celdas_re:
            for est in list(almacen.keys()):
                seg_map = almacen[est]
                for k in [k for k, v in seg_map.items()
                          if v.get("celda") in celdas_re
                          or (es_test and str(v.get("celda", "")).startswith("test"))]:
                    del seg_map[k]
                if not seg_map:
                    del almacen[est]
        for celda_id, _bb, hallazgos in escaneadas:
            for h in hallazgos:
                # estado según Waze (autoridad); el mapa propio solo de respaldo
                est = (normalizar_estado(h.get("edo", ""), estados_mx)
                       or estados_mx.estado_de(h["lon"], h["lat"]))
                if panel_na:
                    # Panel NA: solo segmentos en territorio mexicano
                    if est not in nombres_mx:
                        continue  # Waze lo reporta en un estado de EUA
                    if not h.get("edo") and not estados_mx.dentro_de_alguno(h["lon"], h["lat"]):
                        continue  # sin estado de Waze y el punto cae fuera de México
                if solo_estados and est not in solo_estados:
                    continue
                reg = dict(h)
                reg.pop("edo", None)
                reg["celda"] = celda_id
                sid = str(h["id"])
                reg["visto"] = vistos_prev[sid] if sid in vistos_prev else hoy
                reg["rev"] = hoy  # última vez que se escaneó (siempre se actualiza)
                almacen.setdefault(est, {})[sid] = reg
        escaneadas = []
        if panel_na:
            # purgar grupos que no sean estados mexicanos (p. ej. Texas de corridas previas)
            for _e in [e for e in list(almacen) if e not in nombres_mx]:
                del almacen[_e]
        celdas_hechas = len([1 for v in celdas_info.values()])
        progreso = {
            "ciclo": ciclo,
            "celdas_escaneadas": celdas_hechas,
            "celdas_total": total_celdas,
            "porcentaje": round(100.0 * min(celdas_hechas, total_celdas) / total_celdas, 1),
            # avance de la vuelta actual: posición del cursor en el barrido
            "porcentaje_vuelta": round(100.0 * min(cursor, total_celdas) / total_celdas, 1),
            "modo": args.modo,
        }
        resumen = guardar_almacen(almacen, {"env": env, "progreso": progreso})
        estado.update({"cursor": cursor, "ciclo": ciclo, "celdas": celdas_info,
                       "champs": champs_info, "champs_places": champs_places_info,
                       "champs_edo": champs_edo_info,
                       "champs_places_edo": champs_places_edo_info,
                       "places_dia": places_dia_info, "casas_dia": casas_dia_info,
                       "places_ok": places_ok_info, "ciudad_celda": ciudad_info,
                       "candados": candados_info,
                       "pases": pases_info, "comentarios": comentarios_info,
                       "ortografia": ortografia_info,
                       "velocidades": velocidades_info,
                       "places": places_info,
                       "celdas_falladas": cola_pendiente(),
                       "env": env, "celda_grados": celda, "bbox_escaneo": bbox_mx})
        save_json(STATE_PATH, estado, compact=True)
        guardar_memoria_places()
        if os.path.exists(STATE_PATH[:-3]):
            os.remove(STATE_PATH[:-3])  # la memoria sin comprimir ya no hace falta
        # datos para el mapa de escaneo del panel
        save_json(os.path.join(DATA_DIR, "celdas.json"), {
            "bbox": bbox_mx, "celda": celda, "cols": cols, "filas": filas,
            "actualizado": datetime.now(timezone.utc).isoformat(),
            "celdas": {k: [v.get("n", 0), v.get("t", "")]
                       for k, v in celdas_info.items()},
        }, compact=True)
        # datos para la página de Local Champs
        tot_champs = {}
        for _m in champs_info.values():
            for _k, _v in _m.items():
                tot_champs[_k] = tot_champs.get(_k, 0) + _v
        tot_places = {}
        for _m in champs_places_info.values():
            for _k, _v in _m.items():
                tot_places[_k] = tot_places.get(_k, 0) + _v
        def _guardar_editores(seg_e, places_e):
            _pub = editores_a_publicar(seg_e, places_e, TOP_EDITORES)
            save_json(os.path.join(DATA_DIR, "champs.json"), {
                "actualizado": datetime.now(timezone.utc).isoformat(),
                "ventana_dias": VENTANA_CHAMPS_DIAS,
                "celdas_con_ediciones": len(champs_info),
                "porcentaje_pais": progreso.get("porcentaje"),
                "totales": {u: n for u, n in seg_e.items() if u in _pub},
                "places": {u: n for u, n in places_e.items() if u in _pub},
                "celdas_con_places": len(champs_places_info),
                # lo que la lista corta deja fuera, en números
                "champs": sorted(CHAMPS_MX),
                "lotes_waze": sorted(lotes),
                "editores": len(set(seg_e) | set(places_e)),
                "total_seg": sum(seg_e.values()),
                "total_places": sum(places_e.values()),
            }, compact=True)
        # lo mismo por estado, para las subpáginas de Local Champs. Las celdas
        # recorridas con este código traen el estado exacto de cada edición;
        # las que faltan se cargan completas al estado donde cae su centro.
        champs_por_edo = {}
        celdas_exactas = celdas_aprox = 0
        for _clave, _info, _exacto in (("seg", champs_info, champs_edo_info),
                                       ("places", champs_places_info, champs_places_edo_info)):
            for _i, _m in _info.items():
                _det = _exacto.get(_i)
                if _det:
                    _reparto = _det
                    celdas_exactas += 1
                else:
                    try:
                        _f, _c = divmod(int(_i), cols)
                    except ValueError:
                        continue  # celdas del modo prueba
                    _reparto = {estados_mx.estado_de(lon1 + (_c + 0.5) * celda,
                                                     lat1 + (_f + 0.5) * celda): _m}
                    celdas_aprox += 1
                for _est, _usuarios in _reparto.items():
                    if panel_na and _est not in nombres_mx:
                        continue  # del lado de EUA: no se incluye
                    _d = champs_por_edo.setdefault(_est, {"seg": {}, "places": {}})[_clave]
                    for _u, _n in _usuarios.items():
                        _d[_u] = _d.get(_u, 0) + _n
        # guardados masivos de Waze, reconocidos por las casas: lo de esos días no
        # es edición de nadie y se le descuenta a cada quien
        lotes = dias_de_lote(casas_dia_info)
        if lotes:
            log(f"Guardados masivos de Waze reconocidos: {sorted(lotes)}")
        for _por_dia in places_dia_info.values():
            for _dia in lotes:
                for _est, _usuarios in (_por_dia.get(_dia) or {}).items():
                    for _u, _n in _usuarios.items():
                        for _tabla in (tot_places, (champs_por_edo.get(_est) or {}).get("places")):
                            if _tabla and _u in _tabla:
                                _tabla[_u] -= _n
                                if _tabla[_u] <= 0:
                                    del _tabla[_u]
        if panel_na:
            # Panel NA: la franja incluye el lado de EUA; el total cuenta solo lo
            # editado en estados mexicanos, igual que el desglose por estado
            tot_champs, tot_places = {}, {}
            for _d in champs_por_edo.values():
                for _u, _n in _d["seg"].items():
                    tot_champs[_u] = tot_champs.get(_u, 0) + _n
                for _u, _n in _d["places"].items():
                    tot_places[_u] = tot_places.get(_u, 0) + _n
        # las cuentas automáticas de Waze no son editores: fuera de las tablas
        for _tabla in ([tot_champs, tot_places]
                       + [_t for _d in champs_por_edo.values() for _t in (_d["seg"], _d["places"])]):
            for _u in [u for u in _tabla if es_robot(u)]:
                del _tabla[_u]
        _guardar_editores(tot_champs, tot_places)
        _edos_pub = {}
        for _est, _d in champs_por_edo.items():
            _pub = editores_a_publicar(_d["seg"], _d["places"], TOP_EDITORES_ESTADO)
            _edos_pub[_est] = {
                "seg": {u: n for u, n in _d["seg"].items() if u in _pub},
                "places": {u: n for u, n in _d["places"].items() if u in _pub},
                "editores": len(set(_d["seg"]) | set(_d["places"])),
                "total_seg": sum(_d["seg"].values()),
                "total_places": sum(_d["places"].values()),
            }
        save_json(os.path.join(DATA_DIR, "champs-estados.json"), {
            "actualizado": datetime.now(timezone.utc).isoformat(),
            "ventana_dias": VENTANA_CHAMPS_DIAS,
            "celdas_exactas": celdas_exactas,
            "celdas_aproximadas": celdas_aprox,
            "estados": {k: _edos_pub[k] for k in sorted(_edos_pub)},
        }, compact=True)
        # detalle para la página de editores: en qué celdas editó segmentos cada
        # quien (con cuántos) y qué places se le comprobaron, con lo necesario para
        # abrirlos en el editor de Waze
        _est_det, _est_pos = [], {}

        def _ie(_nombre):
            if _nombre not in _est_pos:
                _est_pos[_nombre] = len(_est_det)
                _est_det.append(_nombre)
            return _est_pos[_nombre]

        def _edo_centro(_i):
            _f, _c = divmod(int(_i), cols)
            return estados_mx.estado_de(lon1 + (_c + 0.5) * celda, lat1 + (_f + 0.5) * celda)

        _zonas, _ciu_det, _pl_det = {}, {}, {}
        for _i, _m in champs_info.items():
            try:
                _reparto = champs_edo_info.get(_i) or {_edo_centro(_i): _m}
            except ValueError:
                continue  # celdas del modo prueba
            for _est, _usuarios in _reparto.items():
                if panel_na and _est not in nombres_mx:
                    continue  # del lado de EUA: no se incluye
                for _u, _n in _usuarios.items():
                    if es_robot(_u):
                        continue
                    _zonas.setdefault(_u, []).append([int(_i), _n, _ie(_est)])
                    if ciudad_info.get(_i):
                        _ciu_det[_i] = ciudad_info[_i]
        for _i, _m in places_ok_info.items():
            try:
                _ec = _edo_centro(_i)
            except ValueError:
                continue
            for _vid, _d in _m.items():
                _est = normalizar_estado(_d[2], estados_mx) or _ec
                if (panel_na and _est not in nombres_mx) or _d[1] in lotes:
                    continue
                _d6 = list(_d) + [None, None, ""][max(0, len(_d) - 3):]
                _pl_det.setdefault(_d[0], []).append(
                    [_vid, _d6[3], _d6[4], _d[1], _d6[5] or "", _ie(_est)])
        for _l in _zonas.values():
            _l.sort(key=lambda z: (-z[1], z[0]))
        for _l in _pl_det.values():
            _l.sort(key=lambda p: (p[3], str(p[0])), reverse=True)
        save_json(os.path.join(DATA_DIR, "editores-detalle.json"), {
            "actualizado": datetime.now(timezone.utc).isoformat(),
            "malla": {"lon1": lon1, "lat1": lat1, "celda": celda, "cols": cols},
            "estados": _est_det,
            "ciudades": _ciu_det,                        # celda -> ciudad
            "colsZonas": ["celda", "segmentos", "estado"],
            "zonas": _zonas,                             # editor -> [[celda, segmentos, estado]]
            "colsPlaces": ["id", "lon", "lat", "dia", "nombre", "estado"],
            "places": _pl_det,                           # editor -> [[id, lon, lat, día, nombre, estado]]
        }, compact=True)
        # panel de candados bajos: reagrupar por estado
        cand_por_estado = {}
        for regs in candados_info.values():
            for r in regs:
                if r.get("rt") == 2 and not (r.get("nombre") or "").strip():
                    continue  # PS sin nombre: va en la lista de segmentos sin nombre
                est_c = (normalizar_estado(r.get("edo", ""), estados_mx)
                         or estados_mx.estado_de(r["lon"], r["lat"]))
                if panel_na:
                    if est_c not in nombres_mx:
                        continue  # candado del lado de EUA: no se incluye
                    if not r.get("edo") and not estados_mx.dentro_de_alguno(r["lon"], r["lat"]):
                        continue
                reg_c = {k: v for k, v in r.items() if k != "edo"}
                cand_por_estado.setdefault(est_c, {})[str(r["id"])] = reg_c
        os.makedirs(CANDADOS_DIR, exist_ok=True)
        slugs_c = set()
        lista_c = []
        for est_c, segs_c in sorted(cand_por_estado.items()):
            slug_c = slugify(est_c)
            slugs_c.add(slug_c)
            save_json(os.path.join(CANDADOS_DIR, f"{slug_c}.json"),
                      {"estado": est_c, "segmentos": segs_c}, compact=True)
            # reparto por tipo de vía y cuántos son nuevos (48 h), para la portada de la página
            tipos_c = {}
            for _sc in segs_c.values():
                tipos_c[str(_sc.get("rt"))] = tipos_c.get(str(_sc.get("rt")), 0) + 1
            _lim_c = datetime.fromtimestamp(datetime.now(timezone.utc).timestamp() - 48 * 3600,
                                            timezone.utc).strftime("%Y-%m-%dT%H:%M")
            lista_c.append({"estado": est_c, "slug": slug_c, "total": len(segs_c),
                            "tipos": tipos_c,
                            "nuevos": sum(1 for _sc in segs_c.values() if (_sc.get("v") or "") >= _lim_c)})
        for fn in os.listdir(CANDADOS_DIR):
            if fn.endswith(".json") and fn[:-5] != "index" and fn[:-5] not in slugs_c:
                os.remove(os.path.join(CANDADOS_DIR, fn))
        save_json(os.path.join(CANDADOS_DIR, "index.json"), {
            "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "total": sum(e["total"] for e in lista_c),
            "estados": lista_c,
            "tipos": {str(k): v for k, v in ROAD_TYPE_NAMES.items()},
        }, compact=True)
        # panel de calles mal escritas: reagrupar por estado
        orto_por_estado = {}
        for regs in ortografia_info.values():
            for r in regs:
                est_o = (normalizar_estado(r.get("edo", ""), estados_mx)
                         or estados_mx.estado_de(r["lon"], r["lat"]))
                if panel_na:
                    if est_o not in nombres_mx:
                        continue  # calle del lado de EUA: en inglés no lleva acentos
                    if not r.get("edo") and not estados_mx.dentro_de_alguno(r["lon"], r["lat"]):
                        continue
                reg_o = {k: v for k, v in r.items() if k != "edo"}
                # se vuelve a revisar con la lista de hoy: si quitaron la palabra
                # o le pusieron una excepción, la calle sale de la lista ya, sin
                # esperar a que el escáner vuelva a pasar por ahí
                _sug_o, _pal_o = revisar_ortografia(r.get("nombre", ""))
                if not _sug_o:
                    continue
                reg_o["sug"], reg_o["pal"] = _sug_o, sorted(set(_pal_o))
                calles_o = orto_por_estado.setdefault(est_o, {})
                previa = calles_o.get(r["sid"])
                if previa:
                    # la calle cruza varias celdas: se suman sus tramos y se
                    # conserva la detección más vieja y la revisión más nueva
                    previa["n"] = previa.get("n", 1) + reg_o.get("n", 1)
                    if reg_o.get("v") and (not previa.get("v") or reg_o["v"] < previa["v"]):
                        previa["v"] = reg_o["v"]
                    if reg_o.get("r") and reg_o["r"] > previa.get("r", ""):
                        previa["r"] = reg_o["r"]
                else:
                    calles_o[r["sid"]] = reg_o
        os.makedirs(ORTOGRAFIA_DIR, exist_ok=True)
        slugs_o = set()
        lista_o = []
        for est_o, calles_o in sorted(orto_por_estado.items()):
            slug_o = slugify(est_o)
            slugs_o.add(slug_o)
            save_json(os.path.join(ORTOGRAFIA_DIR, f"{slug_o}.json"),
                      {"estado": est_o, "calles": calles_o}, compact=True)
            lista_o.append({"estado": est_o, "slug": slug_o, "total": len(calles_o)})
        for fn in os.listdir(ORTOGRAFIA_DIR):
            if fn.endswith(".json") and fn[:-5] != "index" and fn[:-5] not in slugs_o:
                os.remove(os.path.join(ORTOGRAFIA_DIR, fn))
        save_json(os.path.join(ORTOGRAFIA_DIR, "index.json"), {
            "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "total": sum(e["total"] for e in lista_o),
            "estados": lista_o,
            "palabras": PALABRAS_MAL,  # la lista completa, para mostrarla en la página
        }, compact=True)
        # panel de comentarios de mapa (map notes): reagrupar por estado
        coms_por_estado = {}
        for regs in comentarios_info.values():
            for r in regs:
                est_m = estados_mx.estado_de(r["lon"], r["lat"])
                if panel_na:
                    if est_m not in nombres_mx:
                        continue  # nota del lado de EUA: no se incluye
                    if not estados_mx.dentro_de_alguno(r["lon"], r["lat"]):
                        continue
                coms_por_estado.setdefault(est_m, {})[r["id"]] = r
        os.makedirs(COMENTARIOS_DIR, exist_ok=True)
        slugs_m = set()
        lista_m = []
        for est_m, coms_m in sorted(coms_por_estado.items()):
            slug_m = slugify(est_m)
            slugs_m.add(slug_m)
            save_json(os.path.join(COMENTARIOS_DIR, f"{slug_m}.json"),
                      {"estado": est_m, "comentarios": coms_m}, compact=True)
            lista_m.append({"estado": est_m, "slug": slug_m, "total": len(coms_m)})
        for fn in os.listdir(COMENTARIOS_DIR):
            if fn.endswith(".json") and fn[:-5] != "index" and fn[:-5] not in slugs_m:
                os.remove(os.path.join(COMENTARIOS_DIR, fn))
        save_json(os.path.join(COMENTARIOS_DIR, "index.json"), {
            "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "total": sum(e["total"] for e in lista_m),
            "estados": lista_m,
        }, compact=True)
        # panel de pases de peaje: reagrupar por estado
        pases_por_estado = {}
        for regs in pases_info.values():
            for r in regs:
                est_p = (normalizar_estado(r.get("edo", ""), estados_mx)
                         or estados_mx.estado_de(r["lon"], r["lat"]))
                if panel_na:
                    if est_p not in nombres_mx:
                        continue  # del lado de EUA: no se incluye
                    if not r.get("edo") and not estados_mx.dentro_de_alguno(r["lon"], r["lat"]):
                        continue
                reg_p = {k: v for k, v in r.items() if k != "edo"}
                pases_por_estado.setdefault(est_p, {})[str(r["id"])] = reg_p
        os.makedirs(PASES_DIR, exist_ok=True)
        slugs_p = set()
        lista_p = []
        for est_p, segs_p in sorted(pases_por_estado.items()):
            slug_p = slugify(est_p)
            slugs_p.add(slug_p)
            save_json(os.path.join(PASES_DIR, f"{slug_p}.json"),
                      {"estado": est_p, "segmentos": segs_p}, compact=True)
            lista_p.append({"estado": est_p, "slug": slug_p, "total": len(segs_p),
                            "con_pases": len([1 for s in segs_p.values() if s.get("pases")])})
        for fn in os.listdir(PASES_DIR):
            if fn.endswith(".json") and fn[:-5] != "index" and fn[:-5] not in slugs_p:
                os.remove(os.path.join(PASES_DIR, fn))
        save_json(os.path.join(PASES_DIR, "index.json"), {
            "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "total": sum(e["total"] for e in lista_p),
            "con_pases": sum(e["con_pases"] for e in lista_p),
            "estados": lista_p,
            "tipos": {str(k): v for k, v in ROAD_TYPE_NAMES.items()},
            "nombres_pases": PASES_CONOCIDOS,
        }, compact=True)
        # panel de velocidades mal puestas: reagrupar por estado
        vel_por_estado = {}
        for regs in velocidades_info.values():
            for r in regs:
                est_v = (normalizar_estado(r.get("edo", ""), estados_mx)
                         or estados_mx.estado_de(r["lon"], r["lat"]))
                if panel_na:
                    if est_v not in nombres_mx:
                        continue  # del lado de EUA: no se incluye
                    if not r.get("edo") and not estados_mx.dentro_de_alguno(r["lon"], r["lat"]):
                        continue
                reg_v = {k: v for k, v in r.items() if k != "edo"}
                vel_por_estado.setdefault(est_v, {})[str(r["id"])] = reg_v
        os.makedirs(VELOCIDADES_DIR, exist_ok=True)
        slugs_v = set()
        lista_v = []
        for est_v, segs_v in sorted(vel_por_estado.items()):
            slug_v = slugify(est_v)
            slugs_v.add(slug_v)
            save_json(os.path.join(VELOCIDADES_DIR, f"{slug_v}.json"),
                      {"estado": est_v, "segmentos": segs_v}, compact=True)
            lista_v.append({"estado": est_v, "slug": slug_v, "total": len(segs_v)})
        for fn in os.listdir(VELOCIDADES_DIR):
            if fn.endswith(".json") and fn[:-5] != "index" and fn[:-5] not in slugs_v:
                os.remove(os.path.join(VELOCIDADES_DIR, fn))
        save_json(os.path.join(VELOCIDADES_DIR, "index.json"), {
            "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "total": sum(e["total"] for e in lista_v),
            "estados": lista_v,
            "tipos": {str(k): v for k, v in ROAD_TYPE_NAMES.items()},
        }, compact=True)
        # autopistas y carreteras sin Road Width: reagrupar por estado. Cada
        # segmento va como lista (ver CAMPOS_ANCHO) y lleva al final su celda,
        # porque estos archivos son también la memoria de la sección.
        ancho_por_estado = {}
        for _idx_a, regs in ancho_info.items():
            for r in regs:
                est_a = (normalizar_estado(r.get("edo", ""), estados_mx)
                         or estados_mx.estado_de(r["lon"], r["lat"]))
                if panel_na:
                    if est_a not in nombres_mx:
                        continue  # del lado de EUA: no se incluye
                    if not r.get("edo") and not estados_mx.dentro_de_alguno(r["lon"], r["lat"]):
                        continue
                ancho_por_estado.setdefault(est_a, {})[r["id"]] = [
                    r["id"], r["lat"], r["lon"], r["rt"], r["f"], r["s"],
                    r.get("ciudad", ""), r.get("nombre", ""), _idx_a,
                    r.get("ed", ""), r.get("ef", "")]
        os.makedirs(ANCHO_DIR, exist_ok=True)
        slugs_a = set()
        lista_a = []
        for est_a, segs_a in sorted(ancho_por_estado.items()):
            slug_a = slugify(est_a)
            slugs_a.add(slug_a)
            save_json(os.path.join(ANCHO_DIR, f"{slug_a}.json"),
                      {"estado": est_a, "campos": CAMPOS_ANCHO,
                       "segmentos": list(segs_a.values())}, compact=True)
            lista_a.append({"estado": est_a, "slug": slug_a, "total": len(segs_a)})
        for fn in os.listdir(ANCHO_DIR):
            if fn.endswith(".json") and fn[:-5] != "index" and fn[:-5] not in slugs_a:
                os.remove(os.path.join(ANCHO_DIR, fn))
        save_json(os.path.join(ANCHO_DIR, "index.json"), {
            "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "total": sum(e["total"] for e in lista_a),
            "estados": lista_a,
            "tipos": {str(k): v for k, v in ROAD_TYPE_NAMES.items()},
        }, compact=True)
        # sin límite de velocidad, cámaras de velocidad promedio y restricciones vencidas
        _pub_l = {}  # carpeta -> lo publicado (sirve abajo para "recién editados")
        for _carp_l, _campos_l, _info_l in ((SINVEL_DIR, CAMPOS_SINVEL, sinvel_info),
                                            (CAMARAS_DIR, CAMPOS_CAMARAS, camaras_info),
                                            (VENCIDAS_DIR, CAMPOS_VENCIDAS, vencidas_info)):
            _pub_l[_carp_l] = publicar_lista_por_estado(_carp_l, _campos_l, _info_l,
                                                        estados_mx, nombres_mx, panel_na)
        # segmentos en rojo (sin confirmar): reagrupar por estado. No traen
        # calle ni ciudad: el estado es el de la vía con nombre más cercana (el que
        # dice Waze) y, si no hay ninguna cerca, sale de dónde caen en el mapa.
        # (29-dic-2026: el contorno de los estados es burdo y mandaba al Estado de
        # México segmentos de Álvaro Obregón, CDMX, a unos 3 km del límite.)
        rojos_por_estado = {}
        for _idx_r, regs in rojos_info.items():
            for r in regs:
                est_r = normalizar_estado(r.get("edo", ""), estados_mx)
                if est_r not in nombres_mx:
                    est_r = estados_mx.estado_de(r["lon"], r["lat"])
                if panel_na:
                    if est_r not in nombres_mx:
                        continue  # del lado de EUA: no se incluye
                    if not estados_mx.dentro_de_alguno(r["lon"], r["lat"]):
                        continue
                rojos_por_estado.setdefault(est_r, {})[r["id"]] = [
                    r["id"], r["lat"], r["lon"], r.get("rt"), r.get("m", 0),
                    r.get("zona", ""), _idx_r, r.get("ed", ""), r.get("ef", ""),
                    r.get("v", "")]
        os.makedirs(ROJOS_DIR, exist_ok=True)
        slugs_r = set()
        lista_r = []
        for est_r, segs_r in sorted(rojos_por_estado.items()):
            slug_r = slugify(est_r)
            slugs_r.add(slug_r)
            save_json(os.path.join(ROJOS_DIR, f"{slug_r}.json"),
                      {"estado": est_r, "campos": CAMPOS_ROJOS,
                       "segmentos": list(segs_r.values())}, compact=True)
            lista_r.append({"estado": est_r, "slug": slug_r, "total": len(segs_r)})
        for fn in os.listdir(ROJOS_DIR):
            if fn.endswith(".json") and fn[:-5] != "index" and fn[:-5] not in slugs_r:
                os.remove(os.path.join(ROJOS_DIR, fn))
        save_json(os.path.join(ROJOS_DIR, "index.json"), {
            "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "total": sum(e["total"] for e in lista_r),
            "estados": lista_r,
            "tipos": {str(k): v for k, v in ROAD_TYPE_NAMES.items()},
        }, compact=True)
        # panel de places (mal escritos y sin dirección): reagrupar por estado
        places_por_estado = {}
        for regs in places_info.values():
            for r in regs:
                # Las reglas se vuelven a aplicar aquí, con las listas de hoy y
                # sobre el nombre guardado. Antes se publicaba la propuesta tal
                # como quedó el día que se escaneó la celda, así que al agregar
                # una sigla los places viejos seguían saliendo hasta que el
                # escáner volviera a pasar por ahí: semanas. Ahora la lista se
                # limpia sola en la siguiente publicación.
                nom_pl = r.get("nom", "")
                sug_pl = fix_grammar(nom_pl) if necesita_correccion(nom_pl) else ""
                if sug_pl == nom_pl:
                    sug_pl = ""
                exenta_pl = any(c in SIN_CALLE_EXENTAS for c in (r.get("cat") or []))
                sin_dir_pl = 1 if (r.get("sd") and not exenta_pl) else 0
                punto_pub = 1 if es_punto_que_debe_ser_area(r.get("cat") or [],
                                                            r.get("area"), nom_pl) else 0
                if not sin_dir_pl and not sug_pl and not punto_pub:
                    continue  # ya no tiene nada que revisar
                est_pl = (normalizar_estado(r.get("edo", ""), estados_mx)
                          or estados_mx.estado_de(r["lon"], r["lat"]))
                if panel_na:
                    if est_pl not in nombres_mx:
                        continue  # del lado de EUA: no se incluye
                    if not r.get("edo") and not estados_mx.dentro_de_alguno(r["lon"], r["lat"]):
                        continue
                reg_pl = {k: v for k, v in r.items()
                          if k not in ("edo", "sug", "sig", "sd", "pt")}
                if reg_pl.get("ef") in lotes:
                    del reg_pl["ef"]  # es la fecha del guardado masivo de Waze
                if sin_dir_pl:
                    reg_pl["sd"] = 1
                if punto_pub:
                    reg_pl["pt"] = 1
                if sug_pl:
                    reg_pl["sug"] = sug_pl[:140]
                    _sig_pub = siglas_aplastadas(nom_pl, sug_pl)
                    if _sig_pub:
                        reg_pl["sig"] = _sig_pub[:6]
                # un place que toca dos celdas viene en las dos: "sin dirección"
                # lo decide solo la celda donde cae su punto de entrada, así
                # que esa marca no se pierde aunque la otra llegue después
                _prev_pl = places_por_estado.setdefault(est_pl, {}).get(str(r["id"]))
                if _prev_pl is not None and _prev_pl.get("sd") and not exenta_pl:
                    reg_pl["sd"] = 1
                places_por_estado[est_pl][str(r["id"])] = reg_pl
        os.makedirs(PLACES_DIR, exist_ok=True)
        slugs_pl = set()
        lista_pl = []
        for est_pl, plcs in sorted(places_por_estado.items()):
            slug_pl = slugify(est_pl)
            slugs_pl.add(slug_pl)
            save_json(os.path.join(PLACES_DIR, f"{slug_pl}.json"),
                      {"estado": est_pl, "places": plcs}, compact=True)
            lista_pl.append({
                "estado": est_pl, "slug": slug_pl, "total": len(plcs),
                "orto": len([1 for p in plcs.values() if p.get("sug")]),
                "sin_dir": len([1 for p in plcs.values() if p.get("sd")]),
                "puntos": len([1 for p in plcs.values() if p.get("pt")]),
            })
        for fn in os.listdir(PLACES_DIR):
            if (fn.endswith(".json") and fn[:-5] not in ("index", "siglas")
                    and fn[:-5] not in slugs_pl):
                os.remove(os.path.join(PLACES_DIR, fn))
        save_json(os.path.join(PLACES_DIR, "index.json"), {
            "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "total": sum(e["total"] for e in lista_pl),
            "orto": sum(e["orto"] for e in lista_pl),
            "sin_dir": sum(e["sin_dir"] for e in lista_pl),
            "puntos": sum(e["puntos"] for e in lista_pl),
            "estados": lista_pl,
        }, compact=True)
        # Recién editados con pendientes: de todo lo que se acaba de publicar en
        # las listas de problemas, los segmentos y places con la edición más
        # reciente (un objeto que está en varias listas sale una sola vez, con
        # todos sus pendientes). No cuentan las cuentas automáticas de Waze.
        _ahora_rec = datetime.now(timezone.utc)
        _corte_rec = (_ahora_rec - timedelta(days=VENTANA_RECIENTES_DIAS)).strftime("%Y-%m-%d")
        _sem_rec = (_ahora_rec - timedelta(days=7)).strftime("%Y-%m-%d")
        _comp_rec = (_ahora_rec - timedelta(days=DIAS_COMPLETOS_RECIENTES)).strftime("%Y-%m-%d")
        _tope_rec = (_ahora_rec + timedelta(days=1)).strftime("%Y-%m-%d")
        _recientes = {}

        def _anota_rec(clase, _id, est, r, tema, nombre="", ciudad=""):
            ed, ef = r.get("ed") or "", r.get("ef") or ""
            if (not ed or not ef or ef < _corte_rec or ef > _tope_rec or es_robot(ed)
                    or _id is None or r.get("lat") is None or r.get("lon") is None):
                return
            e = _recientes.get((clase, str(_id)))
            if e is None:
                e = _recientes[(clase, str(_id))] = [
                    clase, _id, r["lat"], r["lon"], ef, ed, est, "", "", r.get("rt"), [], ""]
            # cuándo lo leyó el escáner (UTC): lo trae el registro o, si no, su celda
            esc = r.get("rev") or r.get("r") or (
                celdas_info.get(str(r.get("celda", r.get("c", ""))), {}) or {}).get("t", "")
            if esc and esc > e[11]:
                e[11] = esc
            if tema not in e[10]:
                e[10].append(tema)
            if not e[7] and ciudad:
                e[7] = ciudad
            if not e[8] and nombre:
                e[8] = nombre
            if ef > e[4]:
                e[4], e[5] = ef, ed

        for _est_r, _m_r in almacen.items():
            for _r in _m_r.values():
                _anota_rec("s", _r.get("id"), _est_r, _r, "sn", "", _r.get("ciudad"))
        for _tema_r, _grupo_r in (("lk", cand_por_estado), ("orto", orto_por_estado),
                                  ("vel", vel_por_estado)):
            for _est_r, _m_r in _grupo_r.items():
                for _r in _m_r.values():
                    _anota_rec("s", _r.get("id"), _est_r, _r, _tema_r,
                               _r.get("nombre"), _r.get("ciudad"))
        for _tema_r, _grupo_r, _campos_r in (
                ("rojo", rojos_por_estado, CAMPOS_ROJOS),
                ("sinvel", _pub_l.get(SINVEL_DIR) or {}, CAMPOS_SINVEL),
                ("venc", _pub_l.get(VENCIDAS_DIR) or {}, CAMPOS_VENCIDAS)):
            for _est_r, _m_r in _grupo_r.items():
                for _f in _m_r.values():
                    _r = dict(zip(_campos_r, _f))
                    _anota_rec("s", _r.get("id"), _est_r, _r, _tema_r, _r.get("nombre"),
                               _r.get("ciudad") or _r.get("zona"))
        for _est_r, _m_r in places_por_estado.items():
            for _r in _m_r.values():
                for _tema_r, _campo_r in (("pl", "sug"), ("sd", "sd"), ("pt", "pt")):
                    if _r.get(_campo_r):
                        _anota_rec("p", _r.get("id"), _est_r, _r, _tema_r,
                                   _r.get("nom"), _r.get("ciudad"))
        _lista_rec = sorted(_recientes.values(),
                            key=lambda e: (e[4], len(e[10]), str(e[1])), reverse=True)
        # se publican: los de las últimas tres semanas (todos, hasta el tope), y de ahí
        # para atrás lo necesario para que haya al menos MIN_RECIENTES en total
        # y POR_TEMA_RECIENTES de cada pendiente
        _ya_rec = set()
        _pub_rec = []
        _por_tema_rec = {}
        for _n_rec, e in enumerate(_lista_rec):
            _entra = (_n_rec < MIN_RECIENTES
                      or (e[4] >= _comp_rec and len(_pub_rec) < MAX_RECIENTES))
            for _t in e[10]:
                if _por_tema_rec.get(_t, 0) < POR_TEMA_RECIENTES:
                    _por_tema_rec[_t] = _por_tema_rec.get(_t, 0) + 1
                    _entra = True
            if _entra and id(e) not in _ya_rec:
                _ya_rec.add(id(e))
                _pub_rec.append(e)
        save_json(os.path.join(DATA_DIR, "recientes.json"), {
            "actualizado": _ahora_rec.isoformat(timespec="seconds"),
            "dias": VENTANA_RECIENTES_DIAS,
            "total": len(_lista_rec),
            "semana": sum(1 for e in _lista_rec if e[4] >= _sem_rec),
            "campos": ["k", "id", "lat", "lon", "ef", "ed", "estado", "ciudad", "nombre",
                       "rt", "temas", "esc"],
            "temas": TEMAS_RECIENTES,
            "tipos": {str(k): v for k, v in ROAD_TYPE_NAMES.items()},
            "lista": _pub_rec,
        }, compact=True)
        # resumen de las mayúsculas que la corrección aplastaría, con ejemplos:
        # es lo que Santiago revisa una por una para curar la lista de siglas
        siglas_pl = {}
        for est_pl, plcs in sorted(places_por_estado.items()):
            for p_pl in plcs.values():
                for sg in p_pl.get("sig") or []:
                    e_sg = siglas_pl.setdefault(sg, {"n": 0, "ej": []})
                    e_sg["n"] += 1
                    if len(e_sg["ej"]) < 6:
                        e_sg["ej"].append({
                            "id": p_pl["id"], "nom": p_pl.get("nom", ""),
                            "sug": p_pl.get("sug", ""), "edo": est_pl,
                            "lat": p_pl["lat"], "lon": p_pl["lon"],
                        })
        # las listas del script, para que la página de revisión no pregunte por
        # palabras que ya decidimos aunque el archivo de siglas sea de antes
        save_json(os.path.join(DATA_DIR, "places-listas.json"), {
            "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "allowed": sorted(ALLOWED),
            "keep": sorted(KEEP_AS_IS),
            "respetar": sorted(RESPETAR_FORMA),
            "descartadas": sorted(NO_SON_SIGLAS),
        }, compact=True)
        save_json(os.path.join(PLACES_DIR, "siglas.json"), {
            "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "total": len(siglas_pl),
            "casos": sum(v["n"] for v in siglas_pl.values()),
            "siglas": siglas_pl,
        }, compact=True)
        return resumen

    def _git(*args_git):
        return subprocess.run(["git", *args_git], cwd=BASE, capture_output=True, text=True)

    def _motivo_git(r):
        """Resume el error de un comando git para poder verlo en la bitácora."""
        txt = ((r.stderr or "") + " " + (r.stdout or "")).strip()
        txt = " ".join(txt.split())
        return txt[-220:] if txt else f"código {r.returncode}"

    def _rutas_propias():
        """Rutas que publica este panel (cada panel tiene las suyas, no se pisan)."""
        rutas = []
        for p in (DATA_DIR, STATE_PATH, STATE_PATH[:-3], LASTRUN_PATH, DEBUG_PATH):
            rel = os.path.relpath(p, BASE)
            if os.path.exists(p) or _git("ls-files", "--error-unmatch", rel).returncode == 0:
                rutas.append(rel)
        return rutas

    def publicar_git(etiqueta):
        """Commit y push intermedios (solo dentro de GitHub Actions).

        Se publica SIN rebase: se coloca la rama sobre origin/main y se vuelven
        a marcar solo las rutas de este panel. Antes se hacía rebase con
        -X theirs, que no sabe resolver los conflictos borrado/modificación
        (cuando el escáner elimina el archivo de un estado que quedó vacío) y
        dejaba de publicar durante horas.
        """
        if not os.environ.get("GITHUB_ACTIONS"):
            return
        try:
            _git("rebase", "--abort")  # limpia cualquier rebase atorado de un intento previo
            _git("config", "user.name", "escaner-bot")
            _git("config", "user.email", "actions@users.noreply.github.com")
            motivo = ""
            for _ in range(5):
                f = _git("fetch", "origin", "main")
                if f.returncode != 0:
                    motivo = "fetch -> " + _motivo_git(f)
                    time.sleep(5)
                    continue
                _git("reset", "--mixed", "origin/main")
                _git("add", "-A", *_rutas_propias())
                if _git("diff", "--cached", "--quiet").returncode == 0:
                    return  # nada nuevo que publicar
                c = _git("commit", "-m", etiqueta)
                if c.returncode != 0:
                    motivo = "commit -> " + _motivo_git(c)
                    time.sleep(5)
                    continue
                q = _git("push", "origin", "HEAD:main")
                if q.returncode == 0:
                    log(f"Publicación parcial hecha: {etiqueta}")
                    return
                motivo = "push -> " + _motivo_git(q)
                time.sleep(5)
            log(f"No se pudo publicar parcial ({motivo}); se reintentará en la siguiente")
        except Exception as e:
            log(f"No se pudo publicar parcial ({e}); se publicará al final")

    try:
        if args.modo == "test":
            for nombre, bb in celdas_a_escanear:
                h = escanear_bbox(sesion, env, bb, tipos, pausa, contador,
                                  min_metros=min_metros)
                h = enriquecer_con_inegi(h, inegi, limite, sugs_previas)
                escaneadas.append((nombre, bb, h))
                hallados_run += len(h)
        elif indices_zona:
            for idx in indices_zona:
                if time.time() >= limite:
                    log("Se acabó el tiempo; el resto de la zona queda para otra corrida")
                    break
                bb = bbox_de(idx)
                x1c, y1c, x2c, y2c = bb
                mxc, myc = (x1c + x2c) / 2, (y1c + y2c) / 2
                usa_n = None
                if not panel_na and distancia_a_frontera(mxc, myc) < franja_umbral:
                    try:
                        if sesion_usa is None:
                            sesion_usa = nueva_sesion("usa")
                        d_usa = pedir_celda(sesion_usa, "usa", bb, pausa, tipos)
                        contador["req"] += 1
                        usa_n = len(_objetos(d_usa, "segments"))
                    except Exception:
                        usa_n = None
                _champs_celda.clear()
                _champs_places_celda.clear()
                _champs_edo_celda.clear()
                _champs_places_edo_celda.clear(); _places_dia_celda.clear(); _casas_dia_celda.clear(); _places_vistos_celda.clear(); _ciudades_celda.clear()
                _candados_celda.clear()
                _pases_celda.clear()
                _velocidades_celda.clear()
                _ancho_celda.clear()
                _rojos_celda.clear()
                _sinvel_celda.clear(); _camaras_celda.clear(); _vencidas_celda.clear()
                _places_celda.clear()
                _comentarios_celda.clear()
                _ortografia_celda.clear()
                segs_antes = contador["segs"]
                try:
                    h = escanear_bbox(sesion, env, bb, tipos, pausa, contador,
                                      min_metros=min_metros)
                    fallos_seguidos = 0
                except AuthError:
                    raise
                except Exception as e:
                    fallos_seguidos += 1
                    log(f"Celda {idx} falló ({e})")
                    if fallos_seguidos >= 8:
                        log("Demasiados fallos seguidos; se detiene y se guarda el avance")
                        break
                    time.sleep(3)
                    continue
                segs_en_celda = contador["segs"] - segs_antes
                if panel_na and segs_en_celda < 5:
                    # regla espejo: con tan pocos datos en NA, la celda vive en ROW
                    h = []
                    segs_en_celda = 0
                    _champs_celda.clear()
                    _champs_places_celda.clear()
                    _champs_edo_celda.clear()
                    _champs_places_edo_celda.clear(); _places_dia_celda.clear(); _casas_dia_celda.clear(); _places_vistos_celda.clear(); _ciudades_celda.clear()
                    _candados_celda.clear()
                    _pases_celda.clear()
                    _velocidades_celda.clear()
                    _ancho_celda.clear()
                    _rojos_celda.clear()
                    _sinvel_celda.clear(); _camaras_celda.clear(); _vencidas_celda.clear()
                    _places_celda.clear()
                    _comentarios_celda.clear()
                    _ortografia_celda.clear()
                # si el servidor NA tiene datos significativos ahí, la zona es suya
                # (NA devuelve 0 en todo el México que sí es de ROW)
                if usa_n is not None and usa_n >= 5:
                    h = []
                    segs_en_celda = 0
                    _champs_celda.clear()  # celda del servidor NA: no cuenta
                    _champs_places_celda.clear()
                    _champs_edo_celda.clear()
                    _champs_places_edo_celda.clear(); _places_dia_celda.clear(); _casas_dia_celda.clear(); _places_vistos_celda.clear(); _ciudades_celda.clear()
                    _candados_celda.clear()
                    _pases_celda.clear()
                    _velocidades_celda.clear()
                    _ancho_celda.clear()
                    _rojos_celda.clear()
                    _sinvel_celda.clear(); _camaras_celda.clear(); _vencidas_celda.clear()
                    _places_celda.clear()
                    _comentarios_celda.clear()
                    _ortografia_celda.clear()
                else:
                    h = enriquecer_con_inegi(h, inegi, limite, sugs_previas)
                if _champs_celda:
                    champs_info[str(idx)] = {k: len(v) for k, v in _champs_celda.items()}
                else:
                    champs_info.pop(str(idx), None)
                comprobar_places_celda(str(idx), places_ok_info)
                # en el Panel NA la celda trae también el lado de EUA: la ciudad
                # se toma solo de lo editado en estados mexicanos (si no, Juárez
                # salía como "El Paso")
                _ciu_ok = {k: v for k, v in _ciudades_celda.items()
                           if not panel_na or normalizar_estado(k[0], estados_mx) in nombres_mx}
                if _champs_celda and _ciu_ok:
                    ciudad_info[str(idx)] = max(
                        _ciu_ok, key=lambda k: (len(_ciu_ok[k]), k[1]))[1]
                else:
                    ciudad_info.pop(str(idx), None)
                if _champs_places_celda:
                    champs_places_info[str(idx)] = {k: len(v) for k, v in _champs_places_celda.items()}
                else:
                    champs_places_info.pop(str(idx), None)
                _est_celda = estados_mx.estado_de((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
                for _crudo, _destino in ((_champs_edo_celda, champs_edo_info),
                                         (_champs_places_edo_celda, champs_places_edo_info)):
                    _rep = repartir_por_estado(_crudo, estados_mx, _est_celda)
                    if _rep:
                        _destino[str(idx)] = _rep
                    else:
                        _destino.pop(str(idx), None)
                guardar_dias_de_places(str(idx), places_dia_info, casas_dia_info,
                                       estados_mx, _est_celda)
                if _candados_celda:
                    _hoy_c = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
                    _prev_c = {p.get("id"): p.get("v", "")
                               for p in candados_info.get(str(idx), [])}
                    for _rc in _candados_celda.values():
                        _rc["v"] = _prev_c.get(_rc["id"]) or _hoy_c
                        _rc["r"] = _hoy_c
                    candados_info[str(idx)] = list(_candados_celda.values())
                else:
                    candados_info.pop(str(idx), None)
                if _pases_celda:
                    _hoy_p = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
                    _prev_p = {p.get("id"): p.get("v", "")
                               for p in pases_info.get(str(idx), [])}
                    for _rp in _pases_celda.values():
                        _rp["v"] = _prev_p.get(_rp["id"]) or _hoy_p
                        _rp["r"] = _hoy_p
                    pases_info[str(idx)] = list(_pases_celda.values())
                else:
                    pases_info.pop(str(idx), None)
                if _comentarios_celda:
                    comentarios_info[str(idx)] = list(_comentarios_celda.values())
                else:
                    comentarios_info.pop(str(idx), None)
                if _ortografia_celda:
                    _hoy_o = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
                    _prev_o = {p.get("sid"): p.get("v", "")
                               for p in ortografia_info.get(str(idx), [])}
                    for _ro in _ortografia_celda.values():
                        _ro["v"] = _prev_o.get(_ro["sid"]) or _hoy_o  # primera vez que se vio
                        _ro["r"] = _hoy_o  # última revisión
                    ortografia_info[str(idx)] = list(_ortografia_celda.values())
                else:
                    ortografia_info.pop(str(idx), None)
                if _velocidades_celda:
                    _hoy_v = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
                    _prev_v = {p.get("id"): p.get("v", "")
                               for p in velocidades_info.get(str(idx), [])}
                    for _rv in _velocidades_celda.values():
                        _rv["v"] = _prev_v.get(_rv["id"]) or _hoy_v  # primera vez que se vio
                        _rv["r"] = _hoy_v  # última revisión
                    velocidades_info[str(idx)] = list(_velocidades_celda.values())
                else:
                    velocidades_info.pop(str(idx), None)
                if _ancho_celda:
                    ancho_info[str(idx)] = list(_ancho_celda.values())
                else:
                    ancho_info.pop(str(idx), None)
                if _rojos_celda:
                    _hoy_r = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                    _prev_r = {p.get("id"): p.get("v", "")
                               for p in rojos_info.get(str(idx), [])}
                    for _rr in _rojos_celda.values():
                        _rr["v"] = _prev_r.get(_rr["id"]) or _hoy_r  # primera vez que se vio
                    rojos_info[str(idx)] = list(_rojos_celda.values())
                else:
                    rojos_info.pop(str(idx), None)
                for _col_l, _inf_l in ((_sinvel_celda, sinvel_info),
                                       (_camaras_celda, camaras_info),
                                       (_vencidas_celda, vencidas_info)):
                    if _col_l:
                        _inf_l[str(idx)] = list(_col_l.values())
                    else:
                        _inf_l.pop(str(idx), None)
                if _places_celda:
                    _hoy_pl = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
                    _prev_pl = {p.get("id"): p.get("v", "")
                                for p in places_info.get(str(idx), [])}
                    for _rp in _places_celda.values():
                        _rp["v"] = _prev_pl.get(_rp["id"]) or _hoy_pl  # primera vez que se vio
                        _rp["r"] = _hoy_pl  # última revisión
                    places_info[str(idx)] = list(_places_celda.values())
                else:
                    places_info.pop(str(idx), None)
                celdas_info[str(idx)] = sello_celda(1 if (h or segs_en_celda) else 0)
                escaneadas.append((str(idx), bb, h))
                hallados_run += len(h)
                if len(escaneadas) % 200 == 0:
                    log(f"zona: {len(escaneadas)}/{len(indices_zona)} celdas | "
                        f"{hallados_run} sin nombre")
                if pub_cada and time.time() - ultima_pub >= pub_cada * 60 and escaneadas:
                    aplicar_pendientes()
                    if inegi is not None:
                        inegi.guardar_memoria()
                    publicar_git(f"Publicación parcial {datetime.now(timezone.utc).strftime('%H:%M UTC')}")
                    ultima_pub = time.time()
        else:
            while time.time() < limite:
                # las que ya cumplieron su espera vuelven a la cola
                _ahora = time.time()
                while en_espera and en_espera[0][0] <= _ahora:
                    _c, _i, _n = en_espera.pop(0)
                    falladas.append((_i, _n))
                de_cola = bool(falladas)
                if de_cola:
                    idx, intentos = falladas.popleft()
                    por_cola.add(idx)
                else:
                    intentos = 0
                    if cursor >= total_celdas:
                        cursor = 0
                        ciclo += 1
                        por_cola.clear()   # empieza otra vuelta: todas cuentan de nuevo
                        log(f"Vuelta completa al país. Iniciando ciclo {ciclo}")
                    idx = cursor
                    cursor += 1
                    if idx in por_cola:
                        continue  # ya se rehízo por la cola en esta misma corrida
                    if str(idx) in celdas_run:
                        log("Toda la zona quedó cubierta en esta corrida; terminando")
                        break
                    celdas_run.add(str(idx))
                info = celdas_info.get(str(idx))
                # celdas que salieron vacías se revisan solo de vez en cuando
                if info and info.get("n", 0) == 0 and ciclo - info.get("c", 0) < ciclos_vacia:
                    continue
                bb = bbox_de(idx)
                # saltar celdas fuera de México (o fuera de los estados elegidos)
                x1c, y1c, x2c, y2c = bb
                mxc, myc = (x1c + x2c) / 2, (y1c + y2c) / 2
                puntos_chk = [(mxc, myc), (x1c, y1c), (x2c, y1c), (x1c, y2c), (x2c, y2c),
                              (mxc, y1c), (mxc, y2c), (x1c, myc), (x2c, myc)]
                if solo_estados:
                    dentro = any(estados_mx.estado_de(px, py) in solo_estados
                                 for px, py in puntos_chk)
                else:
                    dentro = any(estados_mx.dentro_de_alguno(px, py)
                                 for px, py in puntos_chk)
                if dentro and panel_na and distancia_a_frontera(mxc, myc) >= franja_na:
                    dentro = False  # Panel NA: solo la franja fronteriza
                if not dentro:
                    celdas_info[str(idx)] = sello_celda(0)
                    continue
                # franja fronteriza: si el servidor NA tiene más datos ahí,
                # esa zona vive en el otro servidor y no se debe reportar
                usa_n = None
                if not panel_na and distancia_a_frontera(mxc, myc) < franja_umbral:
                    try:
                        if sesion_usa is None:
                            sesion_usa = nueva_sesion("usa")
                        d_usa = pedir_celda(sesion_usa, "usa", bb, pausa, tipos)
                        contador["req"] += 1
                        usa_n = len(_objetos(d_usa, "segments"))
                    except Exception:
                        usa_n = None
                _champs_celda.clear()
                _champs_places_celda.clear()
                _champs_edo_celda.clear()
                _champs_places_edo_celda.clear(); _places_dia_celda.clear(); _casas_dia_celda.clear(); _places_vistos_celda.clear(); _ciudades_celda.clear()
                _candados_celda.clear()
                _pases_celda.clear()
                _velocidades_celda.clear()
                _ancho_celda.clear()
                _rojos_celda.clear()
                _sinvel_celda.clear(); _camaras_celda.clear(); _vencidas_celda.clear()
                _places_celda.clear()
                _comentarios_celda.clear()
                _ortografia_celda.clear()
                segs_antes = contador["segs"]
                try:
                    h = escanear_bbox(sesion, env, bb, tipos, pausa, contador,
                                      min_metros=min_metros)
                    fallos_seguidos = 0
                except AuthError:
                    raise
                except Exception as e:
                    fallos_seguidos += 1
                    intentos += 1
                    if intentos < MAX_INTENTOS:
                        en_espera.append((time.time() + ESPERA_REINTENTO, idx, intentos))
                        log(f"Celda {idx} falló ({e}); reintento {intentos} "
                            f"en {ESPERA_REINTENTO // 60} min")
                    else:
                        para_siguiente.append(idx)  # ya no se reintenta en esta corrida
                        log(f"Celda {idx} falló {intentos} veces ({e}); "
                            "queda al principio de la próxima corrida")
                    por_cola.discard(idx)
                    if fallos_seguidos >= 8:
                        log("Demasiados fallos seguidos; se detiene y se guarda el avance")
                        break
                    if not de_cola:
                        cursor = max(cursor, idx + 1)
                    time.sleep(3)
                    continue
                segs_en_celda = contador["segs"] - segs_antes
                if panel_na and segs_en_celda < 5:
                    # regla espejo: con tan pocos datos en NA, la celda vive en ROW
                    h = []
                    segs_en_celda = 0
                    _champs_celda.clear()
                    _champs_places_celda.clear()
                    _champs_edo_celda.clear()
                    _champs_places_edo_celda.clear(); _places_dia_celda.clear(); _casas_dia_celda.clear(); _places_vistos_celda.clear(); _ciudades_celda.clear()
                    _candados_celda.clear()
                    _pases_celda.clear()
                    _velocidades_celda.clear()
                    _ancho_celda.clear()
                    _rojos_celda.clear()
                    _sinvel_celda.clear(); _camaras_celda.clear(); _vencidas_celda.clear()
                    _places_celda.clear()
                    _comentarios_celda.clear()
                    _ortografia_celda.clear()
                # si el servidor NA tiene datos significativos ahí, la zona es suya
                # (NA devuelve 0 en todo el México que sí es de ROW)
                if usa_n is not None and usa_n >= 5:
                    log(f"Celda {idx}: franja del servidor NA "
                        f"({usa_n} segs en NA vs {segs_en_celda} en ROW); se omite")
                    h = []
                    segs_en_celda = 0  # tratarla como vacía: re-checar solo de vez en cuando
                    _champs_celda.clear()  # celda del servidor NA: no cuenta
                    _champs_places_celda.clear()
                    _champs_edo_celda.clear()
                    _champs_places_edo_celda.clear(); _places_dia_celda.clear(); _casas_dia_celda.clear(); _places_vistos_celda.clear(); _ciudades_celda.clear()
                    _candados_celda.clear()
                    _pases_celda.clear()
                    _velocidades_celda.clear()
                    _ancho_celda.clear()
                    _rojos_celda.clear()
                    _sinvel_celda.clear(); _camaras_celda.clear(); _vencidas_celda.clear()
                    _places_celda.clear()
                    _comentarios_celda.clear()
                    _ortografia_celda.clear()
                else:
                    h = enriquecer_con_inegi(h, inegi, limite, sugs_previas)
                if _champs_celda:
                    champs_info[str(idx)] = {k: len(v) for k, v in _champs_celda.items()}
                else:
                    champs_info.pop(str(idx), None)
                comprobar_places_celda(str(idx), places_ok_info)
                # en el Panel NA la celda trae también el lado de EUA: la ciudad
                # se toma solo de lo editado en estados mexicanos (si no, Juárez
                # salía como "El Paso")
                _ciu_ok = {k: v for k, v in _ciudades_celda.items()
                           if not panel_na or normalizar_estado(k[0], estados_mx) in nombres_mx}
                if _champs_celda and _ciu_ok:
                    ciudad_info[str(idx)] = max(
                        _ciu_ok, key=lambda k: (len(_ciu_ok[k]), k[1]))[1]
                else:
                    ciudad_info.pop(str(idx), None)
                if _champs_places_celda:
                    champs_places_info[str(idx)] = {k: len(v) for k, v in _champs_places_celda.items()}
                else:
                    champs_places_info.pop(str(idx), None)
                _est_celda = estados_mx.estado_de((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
                for _crudo, _destino in ((_champs_edo_celda, champs_edo_info),
                                         (_champs_places_edo_celda, champs_places_edo_info)):
                    _rep = repartir_por_estado(_crudo, estados_mx, _est_celda)
                    if _rep:
                        _destino[str(idx)] = _rep
                    else:
                        _destino.pop(str(idx), None)
                guardar_dias_de_places(str(idx), places_dia_info, casas_dia_info,
                                       estados_mx, _est_celda)
                if _candados_celda:
                    _hoy_c = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
                    _prev_c = {p.get("id"): p.get("v", "")
                               for p in candados_info.get(str(idx), [])}
                    for _rc in _candados_celda.values():
                        _rc["v"] = _prev_c.get(_rc["id"]) or _hoy_c
                        _rc["r"] = _hoy_c
                    candados_info[str(idx)] = list(_candados_celda.values())
                else:
                    candados_info.pop(str(idx), None)
                if _pases_celda:
                    _hoy_p = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
                    _prev_p = {p.get("id"): p.get("v", "")
                               for p in pases_info.get(str(idx), [])}
                    for _rp in _pases_celda.values():
                        _rp["v"] = _prev_p.get(_rp["id"]) or _hoy_p
                        _rp["r"] = _hoy_p
                    pases_info[str(idx)] = list(_pases_celda.values())
                else:
                    pases_info.pop(str(idx), None)
                if _comentarios_celda:
                    comentarios_info[str(idx)] = list(_comentarios_celda.values())
                else:
                    comentarios_info.pop(str(idx), None)
                if _ortografia_celda:
                    _hoy_o = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
                    _prev_o = {p.get("sid"): p.get("v", "")
                               for p in ortografia_info.get(str(idx), [])}
                    for _ro in _ortografia_celda.values():
                        _ro["v"] = _prev_o.get(_ro["sid"]) or _hoy_o  # primera vez que se vio
                        _ro["r"] = _hoy_o  # última revisión
                    ortografia_info[str(idx)] = list(_ortografia_celda.values())
                else:
                    ortografia_info.pop(str(idx), None)
                if _velocidades_celda:
                    _hoy_v = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
                    _prev_v = {p.get("id"): p.get("v", "")
                               for p in velocidades_info.get(str(idx), [])}
                    for _rv in _velocidades_celda.values():
                        _rv["v"] = _prev_v.get(_rv["id"]) or _hoy_v  # primera vez que se vio
                        _rv["r"] = _hoy_v  # última revisión
                    velocidades_info[str(idx)] = list(_velocidades_celda.values())
                else:
                    velocidades_info.pop(str(idx), None)
                if _ancho_celda:
                    ancho_info[str(idx)] = list(_ancho_celda.values())
                else:
                    ancho_info.pop(str(idx), None)
                if _rojos_celda:
                    _hoy_r = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                    _prev_r = {p.get("id"): p.get("v", "")
                               for p in rojos_info.get(str(idx), [])}
                    for _rr in _rojos_celda.values():
                        _rr["v"] = _prev_r.get(_rr["id"]) or _hoy_r  # primera vez que se vio
                    rojos_info[str(idx)] = list(_rojos_celda.values())
                else:
                    rojos_info.pop(str(idx), None)
                for _col_l, _inf_l in ((_sinvel_celda, sinvel_info),
                                       (_camaras_celda, camaras_info),
                                       (_vencidas_celda, vencidas_info)):
                    if _col_l:
                        _inf_l[str(idx)] = list(_col_l.values())
                    else:
                        _inf_l.pop(str(idx), None)
                if _places_celda:
                    _hoy_pl = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
                    _prev_pl = {p.get("id"): p.get("v", "")
                                for p in places_info.get(str(idx), [])}
                    for _rp in _places_celda.values():
                        _rp["v"] = _prev_pl.get(_rp["id"]) or _hoy_pl  # primera vez que se vio
                        _rp["r"] = _hoy_pl  # última revisión
                    places_info[str(idx)] = list(_places_celda.values())
                else:
                    places_info.pop(str(idx), None)
                celdas_info[str(idx)] = sello_celda(1 if (h or segs_en_celda) else 0)
                escaneadas.append((str(idx), bb, h))
                hallados_run += len(h)
                if len(escaneadas) % 200 == 0:
                    log(f"{len(escaneadas)} celdas | {contador['req']} peticiones | "
                        f"{hallados_run} sin nombre | cursor {cursor}/{total_celdas}")
                if pub_cada and time.time() - ultima_pub >= pub_cada * 60 and escaneadas:
                    aplicar_pendientes()
                    if inegi is not None:
                        inegi.guardar_memoria()
                    publicar_git(f"Publicación parcial {datetime.now(timezone.utc).strftime('%H:%M UTC')}")
                    ultima_pub = time.time()
    except AuthError as e:
        log(f"El servidor dejó de aceptar peticiones: {e}")
    except KeyboardInterrupt:
        pass
    except Exception as e:
        log(f"Error inesperado (se guarda el avance): {e}")

    # --- volcado final al almacén y archivos del panel
    resumen = aplicar_pendientes()
    if inegi is not None:
        inegi.guardar_memoria()
    save_json(LASTRUN_PATH, {
        "ok": True, "fecha": datetime.now(timezone.utc).isoformat(),
        "modo": args.modo, "celdas": celdas_aplicadas,
        "peticiones": contador["req"], "segmentos_vistos": contador["segs"],
        "sin_nombre_en_corrida": hallados_run, "total_acumulado": resumen["total"],
        "peticiones_inegi": inegi.peticiones if inegi else 0,
        "errores_inegi": inegi.errores if inegi else 0,
        "inegi_de_memoria": inegi.de_memoria if inegi else 0,
        "inegi_sembrados": inegi.sembrados if inegi else 0,
        "inegi_memoria_total": len(inegi.memoria) if inegi else 0,
        "inegi_en_paralelo": inegi.paralelo_pedido if inegi else 1,
        "inegi_tandas_paralelas": inegi.tandas_paralelas if inegi else 0,
        "inegi_paralelo_apagado": inegi.paralelo_apagado if inegi else "",
        "minutos": round((time.time() - inicio) / 60, 1),
    })
    log(f"Listo: {celdas_aplicadas} celdas, {contador['req']} peticiones, "
        f"{hallados_run} segmentos sin nombre en esta corrida, "
        f"{resumen['total']} acumulados en total.")


if __name__ == "__main__":
    main()
