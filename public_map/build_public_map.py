#!/usr/bin/env python3
"""Arma el mapa público en dist_public/ (solo biblioteca estándar de Python).

Qué hace:
  1. Baja giros.json y desconectados.json del escáner de desconectados y lee los
     segmentos en rojo que ya están en docs/data/rojos/ y docs/data-na/rojos/.
  2. Escribe en dist_public/datos/<servidor>/ tres archivos compactos por servidor
     (row y usa): giros.json, desconectados.json y rojos.json.
  3. Copia public_map/index.html a dist_public/index.html.
  4. Revisa todo dist_public/ y TERMINA CON ERROR si encuentra algo que no debe
     salir a la calle (ver validar()).

Qué NO sale: Map Problems, URs, PURs, comentarios, editores ni champs. De cada
segmento solo quedan: id, lat, lon, tipo de vía, metros, estado, ciudad o zona,
nombre de la calle (en giros, además, el tipo de giro) y la fecha de última edición.

Uso:
  python3 public_map/build_public_map.py
  python3 public_map/build_public_map.py --desde-carpeta CARPETA   # pruebas sin red:
      toma giros.json y desconectados.json de esa carpeta en vez de bajarlos
"""
import argparse
import json
import os
import shutil
import sys
import time
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
DIST = os.path.join(RAIZ, "dist_public")
FUENTE = "https://raw.githubusercontent.com/velezsan/escaner-desconectados-waze/main/datos/"
ROJOS = {"row": os.path.join(RAIZ, "docs", "data", "rojos"),
         "usa": os.path.join(RAIZ, "docs", "data-na", "rojos")}
SERVIDORES = ("row", "usa")

# Lo único que puede llevar un registro publicado, y en este orden.
CAMPOS = ["id", "lat", "lon", "rt", "m", "estado", "lugar", "nombre", "fecha"]
CAMPOS_GIROS = CAMPOS + ["que"]
QUE = {"1": "Sin salida", "2": "Sin entrada", "3": "Sin salida ni entrada"}
TIPOS = {"1": "Calle", "2": "Avenida principal", "3": "Autopista", "4": "Rampa",
         "5": "Sendero peatonal", "6": "Carretera mayor", "7": "Carretera menor",
         "8": "Terracería", "10": "Andador", "15": "Ferry", "16": "Escaleras",
         "17": "Camino privado", "18": "Vía de tren", "19": "Pista de aterrizaje",
         "20": "Camino de estacionamiento", "22": "Callejón"}

# Cadenas que no pueden aparecer en nada de lo publicado (sin distinguir mayúsculas).
PROHIBIDAS = ("velezsan", "github", "panel-velezss", "escaner-desconectados")
# Nombres de campo que delatarían a un editor o datos internos del panel.
CLAVES_PROHIBIDAS = {"ed", "quien", "usuarios", "usuario", "editores", "editor",
                     "celda", "c", "visto", "v", "lk", "env"}


class Fallo(Exception):
    pass


def bajar(nombre, intentos=4):
    """Baja un JSON del escáner; reintenta porque la red de los runners a veces falla."""
    ultimo = None
    for i in range(intentos):
        try:
            pet = urllib.request.Request(FUENTE + nombre, headers={"User-Agent": "mapa-publico"})
            with urllib.request.urlopen(pet, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as ex:  # noqa: BLE001  (red, JSON roto…)
            ultimo = ex
            time.sleep(4 * (i + 1))
    raise Fallo(f"no se pudo bajar {nombre}: {ultimo}")


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def texto(x):
    return x.strip() if isinstance(x, str) else ""


def numero(x, decimales=None):
    try:
        n = float(x)
    except (TypeError, ValueError):
        return None
    return round(n, decimales) if decimales is not None else int(round(n))


def fecha(x):
    """Solo el día (AAAA-MM-DD); nunca la hora."""
    t = texto(x)[:10]
    return t if len(t) == 10 and t[4] == "-" and t[7] == "-" else ""


def registro(id_, lat, lon, rt, m, estado, lugar, nombre, cuando):
    lat, lon = numero(lat, 5), numero(lon, 5)
    try:
        id_ = int(id_)
    except (TypeError, ValueError):
        return None
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return [id_, lat, lon, numero(rt) or 0, numero(m) or 0, texto(estado), texto(lugar),
            texto(nombre), fecha(cuando)]


def filas_con_nombre(datos, que_es):
    """Convierte la lista del escáner (renglones sueltos + 'campos') en diccionarios."""
    campos = datos.get("campos")
    lista = datos.get("lista")
    if not isinstance(campos, list) or not isinstance(lista, list):
        raise Fallo(f"{que_es}: el archivo no trae 'campos' y 'lista'")
    faltan = {"id", "env", "lon", "lat"} - set(campos)
    if faltan:
        raise Fallo(f"{que_es}: faltan los campos {sorted(faltan)}")
    for fila in lista:
        if isinstance(fila, list) and len(fila) == len(campos):
            yield dict(zip(campos, fila))


def armar_giros(datos):
    """Giros en rojo: un renglón por env+id; si un segmento sale dos veces se juntan
    sus faltas (OR de 'que': 1 sin salida, 2 sin entrada, 3 las dos)."""
    por_srv = {s: {} for s in SERVIDORES}
    for r in filas_con_nombre(datos, "giros"):
        srv = r.get("env")
        if srv not in por_srv:
            continue
        reg = registro(r.get("id"), r.get("lat"), r.get("lon"), r.get("rt"), r.get("m"),
                       r.get("estado"), r.get("ciudad"), r.get("nombre"), r.get("ef"))
        if reg is None:
            continue
        try:
            que = int(r.get("que") or 0) & 3
        except (TypeError, ValueError):
            que = 0
        previo = por_srv[srv].get(reg[0])
        if previo:
            previo[-1] |= que
        else:
            por_srv[srv][reg[0]] = reg + [que]
    return {s: [x for x in d.values() if x[-1]] for s, d in por_srv.items()}


def armar_desconectados(datos):
    por_srv = {s: {} for s in SERVIDORES}
    for r in filas_con_nombre(datos, "desconectados"):
        srv = r.get("env")
        if srv not in por_srv:
            continue
        reg = registro(r.get("id"), r.get("lat"), r.get("lon"), r.get("rt"), r.get("m"),
                       r.get("estado"), r.get("ciudad"), r.get("nombre"), r.get("ef"))
        if reg is not None:
            por_srv[srv][reg[0]] = reg
    return {s: list(d.values()) for s, d in por_srv.items()}


def armar_rojos(carpeta):
    """Segmentos en rojo (sin confirmar) de un panel: un archivo por estado."""
    vistos = {}
    if not os.path.isdir(carpeta):
        raise Fallo(f"no existe la carpeta {os.path.relpath(carpeta, RAIZ)}")
    for nombre in sorted(os.listdir(carpeta)):
        if not nombre.endswith(".json") or nombre == "index.json":
            continue
        d = leer(os.path.join(carpeta, nombre))
        campos, estado = d.get("campos"), texto(d.get("estado"))
        if not isinstance(campos, list) or not {"id", "lat", "lon"} <= set(campos):
            raise Fallo(f"rojos/{nombre}: no trae los campos esperados")
        for fila in d.get("segmentos") or []:
            if not isinstance(fila, list) or len(fila) != len(campos):
                continue
            r = dict(zip(campos, fila))
            # no tienen calle: 'zona' es la ciudad de la vía con nombre más cercana
            reg = registro(r.get("id"), r.get("lat"), r.get("lon"), r.get("rt"), r.get("m"),
                           estado, r.get("zona"), "", r.get("ef"))
            if reg is not None:
                vistos[reg[0]] = reg
    return list(vistos.values())


def escribir(srv, capa, campos, lista, actualizado, extra=None):
    lista.sort(key=lambda r: (r[5], r[6], r[0]))
    cuerpo = {"capa": capa, "servidor": srv, "actualizado": texto(actualizado)[:16],
              "campos": campos, "tipos": TIPOS}
    cuerpo.update(extra or {})
    cuerpo["total"] = len(lista)
    cuerpo["lista"] = lista
    carpeta = os.path.join(DIST, "datos", srv)
    os.makedirs(carpeta, exist_ok=True)
    with open(os.path.join(carpeta, capa + ".json"), "w", encoding="utf-8") as f:
        json.dump(cuerpo, f, ensure_ascii=False, separators=(",", ":"))
    return len(lista)


def _claves(obj, ruta=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield ruta + "/" + str(k), str(k)
            yield from _claves(v, ruta + "/" + str(k))
    elif isinstance(obj, list):
        for v in obj[:3]:           # las listas son homogéneas: basta el principio
            yield from _claves(v, ruta + "[]")


def validar(carpeta=DIST):
    """Recorre todo lo que se va a publicar. Devuelve la lista de problemas (vacía = limpio)."""
    problemas, archivos = [], 0
    for base, _dirs, nombres in os.walk(carpeta):
        for nombre in nombres:
            ruta = os.path.join(base, nombre)
            rel = os.path.relpath(ruta, carpeta)
            archivos += 1
            for palabra in PROHIBIDAS:      # también en el nombre del archivo
                if palabra in rel.lower():
                    problemas.append(f"{rel}: el nombre contiene «{palabra}»")
            with open(ruta, "rb") as f:
                crudo = f.read()
            bajo = crudo.lower()
            for palabra in PROHIBIDAS:
                n = bajo.count(palabra.encode())
                if n:
                    problemas.append(f"{rel}: contiene «{palabra}» ({n} veces)")
            if not rel.endswith(".json"):
                continue
            try:
                d = json.loads(crudo.decode("utf-8"))
            except ValueError:
                problemas.append(f"{rel}: no es JSON válido")
                continue
            if not isinstance(d, dict):
                problemas.append(f"{rel}: no tiene la forma esperada")
                continue
            for donde, clave in _claves(d):
                if clave.lower() in CLAVES_PROHIBIDAS:
                    problemas.append(f"{rel}: trae la clave prohibida «{clave}» en {donde}")
            campos = d.get("campos")
            permitidos = CAMPOS_GIROS if d.get("capa") == "giros" else CAMPOS
            if campos != permitidos:
                problemas.append(f"{rel}: los campos no son los permitidos ({campos})")
                continue
            for i, r in enumerate(d.get("lista") or []):
                if not isinstance(r, list) or len(r) != len(campos):
                    problemas.append(f"{rel}: el renglón {i} no tiene {len(campos)} datos")
                    break
                tipos_ok = (isinstance(r[0], int) and all(isinstance(x, (int, float)) for x in r[1:5])
                            and all(isinstance(x, str) for x in r[5:9])
                            and (len(r) == 9 or r[9] in (1, 2, 3)))
                if not tipos_ok:
                    problemas.append(f"{rel}: el renglón {i} trae un dato de tipo inesperado")
                    break
    if not archivos:
        problemas.append("dist_public está vacía")
    return problemas, archivos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--desde-carpeta", help="carpeta local con giros.json y desconectados.json (pruebas)")
    ap.add_argument("--solo-validar", action="store_true", help="no arma nada: solo revisa dist_public/")
    args = ap.parse_args()

    if not args.solo_validar:
        if args.desde_carpeta:
            giros = leer(os.path.join(args.desde_carpeta, "giros.json"))
            desc = leer(os.path.join(args.desde_carpeta, "desconectados.json"))
        else:
            giros, desc = bajar("giros.json"), bajar("desconectados.json")
        g, d = armar_giros(giros), armar_desconectados(desc)
        rojos = {s: armar_rojos(ROJOS[s]) for s in SERVIDORES}
        if not (g["row"] or d["row"] or rojos["row"]):
            # una fuente rota no debe dejar el mapa público en blanco: se queda el anterior
            raise Fallo("las tres capas de ROW vinieron vacías; no se publica")
        act_rojos = {}
        for s in SERVIDORES:
            try:
                act_rojos[s] = leer(os.path.join(ROJOS[s], "index.json")).get("actualizado", "")
            except (OSError, ValueError):
                act_rojos[s] = ""

        if os.path.isdir(DIST):
            shutil.rmtree(DIST)
        os.makedirs(DIST)
        for s in SERVIDORES:
            n1 = escribir(s, "giros", CAMPOS_GIROS, g[s], giros.get("actualizado"), {"que": QUE})
            n2 = escribir(s, "desconectados", CAMPOS, d[s], desc.get("actualizado"))
            n3 = escribir(s, "rojos", CAMPOS, rojos[s], act_rojos[s])
            print(f"{s}: {n1} giros en rojo, {n2} desconectados, {n3} segmentos en rojo")
        shutil.copyfile(os.path.join(AQUI, "index.html"), os.path.join(DIST, "index.html"))

    problemas, archivos = validar()
    if problemas:
        print(f"\nVALIDACIÓN: {len(problemas)} problema(s). NO se debe publicar:", file=sys.stderr)
        for p in problemas[:50]:
            print("  - " + p, file=sys.stderr)
        return 1
    print(f"Validación limpia: {archivos} archivos revisados, sin fugas.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fallo as ex:
        print(f"ERROR: {ex}", file=sys.stderr)
        sys.exit(2)
