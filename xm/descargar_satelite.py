"""Nubosidad observada por satélite (GOES-16/19, máscara de nubes ABI-L2-ACMF, 2 km) alrededor de cada planta.

Para cada hora UTC entre 10 y 22 (5 a 17 h local) se toma la imagen del disco completo que empieza en el minuto
40 (termina ~:50) y se lee SOLO el recorte que cubre las plantas (lectura parcial por HTTP de los bloques
comprimidos del archivo NetCDF/HDF5 en el bucket público de NOAA en AWS; nada se sube a ningún servicio).
Para cada planta se calcula la fracción de píxeles nublados (ACM >= 2: probablemente nublado o nublado)
dentro de 5, 15 y 40 km, y la probabilidad media de nube a 15 km.

GOES-19 reemplazó a GOES-16 como GOES-Este el 7 de abril de 2025 (misma posición, 75° O, mismo instrumento).
Salida: xm/datos/satelite/<AAAA-MM>.parquet con columnas codigo, t_utc, cf5, cf15, cf40, prob15.
"""
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fsspec
import h5py
import numpy as np
import pandas as pd
import requests

D = Path(__file__).parent / "datos"
DEST = D / "satelite"
DEST.mkdir(exist_ok=True)
REQ = 6378137.0
RPOL = 6356752.31414
HSAT = 35786023.0 + REQ
LON0 = np.radians(-75.0)
RADIOS = (5, 15, 40)
VENT = 26                     # píxeles alrededor de cada planta (~52 km)
CAMBIO = pd.Timestamp("2025-04-07 15:00", tz="UTC")
import io
import threading
_local = threading.local()


def _sesion():
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
    return _local.s


class ArchivoRemoto(io.RawIOBase):
    """Archivo de solo lectura por rangos HTTP (bloques de 512 KB en caché), con tiempos límite estrictos.
    Reemplaza a fsspec, cuyo bucle de eventos compartido se puede atascar después de un corte de red."""
    BLOQUE = 2 ** 16

    def __init__(self, url):
        self.url, self.pos, self.cache = url, 0, {}
        r = _sesion().head(url, timeout=(10, 30))
        r.raise_for_status()
        self.tam = int(r.headers["Content-Length"])

    def readable(self):
        return True

    def seekable(self):
        return True

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.tam + off
        return self.pos

    def tell(self):
        return self.pos

    def _bloque(self, i):
        if i not in self.cache:
            a = i * self.BLOQUE
            b = min(a + self.BLOQUE, self.tam) - 1
            r = _sesion().get(self.url, headers={"Range": f"bytes={a}-{b}"}, timeout=(10, 60))
            r.raise_for_status()
            self.cache[i] = r.content
        return self.cache[i]

    def readinto(self, buf):
        n = min(len(buf), self.tam - self.pos)
        if n <= 0:
            return 0
        out, p = bytearray(), self.pos
        while len(out) < n:
            i = p // self.BLOQUE
            blk = self._bloque(i)
            ini = p - i * self.BLOQUE
            trozo = blk[ini:ini + n - len(out)]
            out += trozo
            p += len(trozo)
        buf[:n] = out
        self.pos += n
        return n
_s = requests.Session()


def a_escaneo(lat, lon):
    """Ángulos de escaneo (x, y) en radianes de la proyección geoestacionaria (GOES-R PUG, 4.2.8.1)."""
    lat, lon = np.radians(lat), np.radians(lon)
    phic = np.arctan((RPOL ** 2 / REQ ** 2) * np.tan(lat))
    e2 = (REQ ** 2 - RPOL ** 2) / REQ ** 2
    rc = RPOL / np.sqrt(1 - e2 * np.cos(phic) ** 2)
    sx = HSAT - rc * np.cos(phic) * np.cos(lon - LON0)
    sy = -rc * np.cos(phic) * np.sin(lon - LON0)
    sz = rc * np.sin(phic)
    return np.arcsin(-sy / np.sqrt(sx ** 2 + sy ** 2 + sz ** 2)), np.arctan(sz / sx)


def a_latlon(x, y):
    a = np.sin(x) ** 2 + np.cos(x) ** 2 * (np.cos(y) ** 2 + (REQ ** 2 / RPOL ** 2) * np.sin(y) ** 2)
    b = -2 * HSAT * np.cos(x) * np.cos(y)
    c = HSAT ** 2 - REQ ** 2
    rs = (-b - np.sqrt(b ** 2 - 4 * a * c)) / (2 * a)
    sx, sy, sz = rs * np.cos(x) * np.cos(y), -rs * np.sin(x), rs * np.cos(x) * np.sin(y)
    lat = np.arctan((REQ ** 2 / RPOL ** 2) * sz / np.sqrt((HSAT - sx) ** 2 + sy ** 2))
    lon = LON0 - np.arctan(sy / (HSAT - sx))
    return np.degrees(lat), np.degrees(lon)


def preparar_mascaras(pl, xs, ys):
    """Fila/columna de cada planta en la malla de 5424 píxeles y máscaras de distancia por radio."""
    dx, dy = xs[1] - xs[0], ys[1] - ys[0]
    x, y = a_escaneo(pl.lat.values, pl.lon.values)
    col = np.round((x - xs[0]) / dx).astype(int)
    fil = np.round((y - ys[0]) / dy).astype(int)
    r0, r1 = fil.min() - VENT, fil.max() + VENT + 1
    c0, c1 = col.min() - VENT, col.max() + VENT + 1
    mas = []
    for i in range(len(pl)):
        ff, cc = np.meshgrid(np.arange(fil[i] - VENT, fil[i] + VENT + 1), np.arange(col[i] - VENT, col[i] + VENT + 1), indexing="ij")
        la, lo = a_latlon(xs[cc], ys[ff])
        d = 6371 * 2 * np.arcsin(np.sqrt(np.sin(np.radians(la - pl.lat.values[i]) / 2) ** 2 + np.cos(np.radians(la)) *
                                        np.cos(np.radians(pl.lat.values[i])) * np.sin(np.radians(lo - pl.lon.values[i]) / 2) ** 2))
        mas.append((fil[i] - VENT - r0, col[i] - VENT - c0, {r: d <= r for r in RADIOS}))
    return (r0, r1, c0, c1), mas


def archivo(t):
    """URL de la imagen ACM del disco completo que empieza cerca de HH:40 UTC."""
    bucket = "noaa-goes19" if t >= CAMBIO else "noaa-goes16"
    pre = f"ABI-L2-ACMF/{t:%Y}/{t.dayofyear:03d}/{t:%H}/"
    for _ in range(4):
        try:
            x = _sesion().get(f"https://{bucket}.s3.amazonaws.com/", params={"list-type": "2", "prefix": pre}, timeout=(10, 30)).text
            break
        except requests.RequestException:
            time.sleep(5)
    else:
        return None
    keys = re.findall(r"<Key>(.*?)</Key>", x)
    if not keys:
        return None
    mejor = min(keys, key=lambda k: abs(int(re.search(r"_s\d{9}(\d{2})", k).group(1)) - 40))
    return f"https://{bucket}.s3.amazonaws.com/{mejor}"


_G = {}


def _iniciar(ventana, mas, codigos):
    _G.update(ventana=ventana, mas=mas, codigos=codigos)


def procesar_g(t):
    return procesar(t, _G["ventana"], _G["mas"], _G["codigos"])


def procesar(t, ventana, mas, codigos):
    url = archivo(t)
    if url is None:
        return None
    r0, r1, c0, c1 = ventana
    for intento in range(3):
        try:
            with h5py.File(io.BufferedReader(ArchivoRemoto(url), buffer_size=2 ** 16), "r") as h:
                acm = h["ACM"][r0:r1, c0:c1]          # solo la máscara: 5 veces menos transferencia
            break
        except Exception:
            time.sleep(5 * (intento + 1))
    else:
        return None
    filas = []
    n = 2 * VENT + 1
    for cod, (fr, fc, m) in zip(codigos, mas):
        a = acm[fr:fr + n, fc:fc + n].astype(float)
        a[a > 3] = np.nan
        nub = (a >= 2).astype(float)
        nub[np.isnan(a)] = np.nan
        filas.append((cod, t, *[np.nanmean(nub[m[r]]) for r in RADIOS], np.nan))
    return filas


def main():
    pl = pd.read_csv(D / "plantas_xm.csv")
    pl = pl[pl.excluida.fillna("").eq("")].reset_index(drop=True)
    xs, ys = np.load(D / "goes_xy.npy")
    ventana, mas = preparar_mascaras(pl, xs, ys)
    print(f"{len(pl)} plantas; recorte de {ventana[1]-ventana[0]} x {ventana[3]-ventana[2]} píxeles", flush=True)
    ini = pd.Timestamp(sys.argv[1] if len(sys.argv) > 1 else "2024-02-01", tz="UTC")
    fin = pd.Timestamp(sys.argv[2] if len(sys.argv) > 2 else "2026-11-30", tz="UTC")
    for mes in reversed(pd.period_range(ini, fin, freq="M")):
        dest = DEST / f"{mes}.parquet"
        if dest.exists():
            continue
        dias = pd.date_range(max(mes.start_time.tz_localize("UTC"), ini), min(mes.end_time.tz_localize("UTC"), fin), freq="D")
        tiempos = [d + pd.Timedelta(hours=h, minutes=40) for d in dias for h in range(10, 23)]
        t0 = time.time()
        from concurrent.futures import wait, ProcessPoolExecutor
        # procesos, no hilos: h5py tiene un candado global y con hilos las lecturas quedan en serie
        ex = ProcessPoolExecutor(16, initializer=_iniciar, initargs=(ventana, mas, pl.codigo.tolist()))
        futs = [ex.submit(procesar_g, t) for t in tiempos]
        hechos, colgados = wait(futs, timeout=1800)            # máximo 30 min por mes
        res = [f.result() if f in hechos and f.exception() is None else None for f in futs]
        ex.shutdown(wait=False, cancel_futures=True)
        filas = [f for r in res if r for f in r]
        df = pd.DataFrame(filas, columns=["codigo", "t_utc", *[f"cf{r}" for r in RADIOS], "prob15"])
        df.to_parquet(dest, index=False)
        print(f"{mes}: {sum(r is not None for r in res)}/{len(tiempos)} imágenes, {time.time()-t0:.0f}s", flush=True)
    print("listo", flush=True)





def reparar(rondas=3):
    """Vuelve a pedir las imágenes que faltan en cada mes (cortes de red) y las agrega al archivo del mes."""
    pl = pd.read_csv(D / "plantas_xm.csv")
    pl = pl[pl.excluida.fillna("").eq("")].reset_index(drop=True)
    xs, ys = np.load(D / "goes_xy.npy")
    ventana, mas = preparar_mascaras(pl, xs, ys)
    from concurrent.futures import wait
    for ronda in range(rondas):
        pendientes = 0
        for f in sorted(DEST.glob("*.parquet")):
            mes = pd.Period(f.stem, freq="M")
            dias = pd.date_range(mes.start_time, mes.end_time, freq="D").tz_localize("UTC")
            esperados = {d + pd.Timedelta(hours=h, minutes=40) for d in dias for h in range(10, 23)}
            esperados = {t for t in esperados if t <= pd.Timestamp("2026-11-30 23:59", tz="UTC")}
            df = pd.read_parquet(f)
            hay = set(pd.to_datetime(df.t_utc).dt.floor("h") + pd.Timedelta(minutes=40)) if len(df) else set()
            faltan = sorted(t for t in esperados if t not in hay)
            if not faltan:
                continue
            pendientes += len(faltan)
            from concurrent.futures import ProcessPoolExecutor
            ex = ProcessPoolExecutor(16, initializer=_iniciar, initargs=(ventana, mas, pl.codigo.tolist()))
            futs = [ex.submit(procesar_g, t) for t in faltan]
            hechos, _ = wait(futs, timeout=1800)
            res = [x.result() if x in hechos and x.exception() is None else None for x in futs]
            ex.shutdown(wait=False, cancel_futures=True)
            nuevas = [r for x in res if x for r in x]
            if nuevas:
                df = pd.concat([df, pd.DataFrame(nuevas, columns=df.columns if len(df) else
                                                 ["codigo", "t_utc", *[f"cf{r}" for r in RADIOS], "prob15"])])
                df.to_parquet(f, index=False)
            print(f"reparación {ronda + 1} · {f.stem}: faltaban {len(faltan)}, recuperadas {sum(x is not None for x in res)}", flush=True)
        if pendientes == 0:
            break
    print("reparación lista", flush=True)


if __name__ == "__main__":
    if "--reparar" in sys.argv:
        reparar()
    else:
        main()
