"""Exporta las visualizaciones de los pasos de la landing, todas de la minigranja de ejemplo y anonimizadas.

Salidas:
- src/data/visuales.json: series para las gráficas del diseño PVsyst, el techo físico, el clima de la víspera
  y el satélite (sin códigos, nombres ni coordenadas exactas).
- public/img/pvsyst/*.webp: tres páginas del informe PVsyst recortadas SIN encabezado ni pie (ahí van el
  nombre del proyecto y la empresa). La página de sombras no se usa: trae la foto aérea del terreno.
- public/img/satelite/*.webp: máscara de nubes GOES-19 hora por hora de un día, alrededor de la planta.
  Se lee solo el recorte por HTTP del bucket público de NOAA en AWS, como en el paso 7.
- public/img/grafo.webp: el grafo de plantas vecinas del Caribe.

La planta se identifica con ../../anonimato/planta_ejemplo.txt (fuera del repositorio). Su ubicación se
redondea a 0,1° en todas las imágenes, igual que en los mapas.

Necesita h5py, matplotlib, requests y pypdfium2 (el entorno de Proyecto_Final/.venv más pypdfium2).
Correr: python -X utf8 scripts/exportar_visuales.py
"""
import io
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
XM = Path(os.environ.get("PROYECTO_XM", RAIZ.parents[1] / "Proyecto_Final" / "xm"))
DATOS = XM / "datos"
SIM = Path(os.environ.get("SIMULACIONES_PVSYST", Path.home() / "Documents" / "Datasets proyectos" / "fase2" / "simulaciones"))
PLANTA_EJEMPLO = RAIZ.parents[1] / "anonimato" / "planta_ejemplo.txt"
SALIDA = RAIZ / "src" / "data" / "visuales.json"
IMG = RAIZ / "public" / "img"
TZ = "America/Bogota"

DIA_DESPEJADO, DIA_NUBLADO = "2026-10-15", "2026-10-21"
SEMANA = ("2026-10-10", "2026-10-16")    # semana de prueba sin días con la planta limitada
DIA_SATELITE = "2026-10-09"
HORAS_SAT = range(6, 18)            # hora local; la imagen empieza a las HH:40 local
VENT = 70                           # píxeles de 2 km a cada lado de la planta en las imágenes del satélite

OSCURO, TIERRA, BORDE, AZUL, AMBAR, CLARO = "#14213D", "#22345A", "#3B4F78", "#1F6FD1", "#F2A900", "#FAF8F3"


def r1(x, d=1):
    return None if x is None or not np.isfinite(x) else round(float(x), d)


def planta():
    cod = PLANTA_EJEMPLO.read_text(encoding="utf-8").strip()
    pl = pd.read_csv(DATOS / "plantas_xm.csv")
    r = pl[pl.codigo == cod].iloc[0]
    return cod, r


def serie(cod):
    d = pd.read_parquet(DATOS / "dataset_xm.parquet", filters=[("project_id", "==", cod)])
    d["t"] = d.timestamp.dt.tz_convert(TZ)
    d["dia"] = d.t.dt.strftime("%Y-%m-%d")
    return d


# ---------- paso 3: el informe PVsyst ----------
RECORTES = {  # página (desde 0) y recorte en fracción de la página: x0, y0, x1, y1
    "resultados": (6, (0.048, 0.142, 0.953, 0.808)),
    "perdidas": (7, (0.047, 0.142, 0.954, 0.937)),
    "p50p90": (9, (0.047, 0.142, 0.954, 0.742)),
}


def pvsyst(pid, cod, d):
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(next((SIM / str(pid)).glob("*year1*.pdf")))
    (IMG / "pvsyst").mkdir(parents=True, exist_ok=True)
    for nombre, (pag, (x0, y0, x1, y1)) in RECORTES.items():
        im = pdf[pag].render(scale=2.6).to_pil()
        w, h = im.size
        im.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h))).save(IMG / "pvsyst" / f"{nombre}.webp", quality=88)
    dis = pd.read_csv(DATOS / "diseno_sole.csv").set_index("project_id").loc[pid]
    men = pd.read_csv(DATOS / "pvsyst_mensual_sole.csv")
    men = men[men.project_id == pid].set_index("mes")
    dias_mes = pd.Series([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], index=range(1, 13))
    diseno_dia = men.yield_kwh_kwp / dias_mes           # kWh por kWp al día, según PVsyst (año 1)
    ok = d[~d.dia_anomalo]
    diaria = ok.groupby("dia").y.sum() * 1000 / dis.kwp
    diaria.index = pd.to_datetime(diaria.index)
    real_dia = diaria.groupby(diaria.index.month).mean()
    nombres = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
    mensual = [{"mes": nombres[m - 1], "diseno": r1(diseno_dia.get(m), 2), "real": r1(real_dia.get(m), 2)} for m in range(1, 13)]
    return {
        "kwp": int(round(dis.kwp)), "kwac": int(round(dis.kwac)), "dcac": r1(dis.dc_ac, 2),
        "seguidor": bool(dis.seguidor), "bifacial": bool(dis.bifacial), "suciedad": r1(dis.suciedad_pct),
        "pr": r1(dis.PR_pct), "especifica": int(round(dis.prod_especifica_kwh_kwp)),
        "p50": int(round(dis.P50_kwh / 1000)), "p90": int(round(dis.P90_kwh / 1000)),
        "mensual": mensual, "desde": str(diaria.index.min().date()), "hasta": str(diaria.index.max().date()),
    }


# ---------- paso 4: el techo físico ----------
def techo(d):
    out = {}
    for clave, dia in (("despejado", DIA_DESPEJADO), ("nublado", DIA_NUBLADO)):
        x = d[(d.dia == dia) & d.t.dt.hour.between(5, 18)]
        out[clave] = {"fecha": dia, "horas": [{"h": int(t.hour), "techo": r1(c * 1000, 0), "real": r1(y * 1000, 0)}
                                              for t, c, y in zip(x.t, x.y_cs, x.y)]}
    return out


# ---------- paso 6: el clima de la víspera ----------
def clima(cod, d):
    celda = pd.read_csv(DATOS / "celdas_clima.csv").set_index("codigo").celda25[cod]
    fuentes = {}
    for clave, carpeta, col in (("ecmwf", "ecmwf_ifs025", "shortwave_radiation_ecmwf_ifs025"),
                                ("gfs", "gfs_seamless", "shortwave_radiation_gfs_seamless")):
        c = pd.read_parquet(DATOS / "clima_modelos" / carpeta / f"{celda}.parquet")
        # Open-Meteo da el promedio de la hora anterior; XM, la energía de h a h+1 (igual que experimentos_xm.py)
        c["t"] = pd.to_datetime(c.time).dt.tz_localize(TZ, ambiguous="NaT", nonexistent="NaT") - pd.Timedelta(hours=1)
        fuentes[clave] = c.set_index("t")[col]
    ini, fin = pd.Timestamp(SEMANA[0], tz=TZ), pd.Timestamp(SEMANA[1], tz=TZ) + pd.Timedelta(hours=23)
    x = d[(d.t >= ini) & (d.t <= fin)].set_index("t")
    filas = []
    for t, row in x.iterrows():
        filas.append({"t": t.strftime("%Y-%m-%dT%H"), "real": r1(row.y * 1000, 0), "techo": r1(row.y_cs * 1000, 0),
                      "ecmwf": r1(fuentes["ecmwf"].get(t), 0), "gfs": r1(fuentes["gfs"].get(t), 0)})
    return filas


# ---------- paso 7: el satélite ----------
def satelite(cod, r, d):
    import h5py
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sys.path.insert(0, str(XM))
    import descargar_satelite as DS  # noqa: E402  (lectura parcial por HTTP del bucket público de NOAA)

    xs, ys = np.load(DATOS / "goes_xy.npy")
    x, y = DS.a_escaneo(np.array([r.lat]), np.array([r.lon]))
    col = int(np.round((x[0] - xs[0]) / (xs[1] - xs[0])))
    fil = int(np.round((y[0] - ys[0]) / (ys[1] - ys[0])))
    r0, r1_, c0, c1 = fil - VENT, fil + VENT + 1, col - VENT, col + VENT + 1
    cc, ff = np.meshgrid(np.arange(c0, c1), np.arange(r0, r1_))
    la, lo = DS.a_latlon(xs[cc], ys[ff])
    lat0, lon0 = round(float(r.lat), 1), round(float(r.lon), 1)        # centro redondeado a 0,1°
    deptos = poligonos()
    (IMG / "satelite").mkdir(parents=True, exist_ok=True)
    s = pd.read_parquet(DATOS / "satelite" / f"{DIA_SATELITE[:7]}.parquet")
    s = s[s.codigo == cod].copy()
    s["t"] = s.t_utc.dt.tz_convert(TZ)
    s = s[s.t.dt.strftime("%Y-%m-%d") == DIA_SATELITE]
    x_dia = d[d.dia == DIA_SATELITE].set_index(d[d.dia == DIA_SATELITE].t.dt.hour)
    cuadros = []
    for h in HORAS_SAT:
        t_local = pd.Timestamp(f"{DIA_SATELITE} {h:02d}:00", tz=TZ)
        url = DS.archivo(t_local.tz_convert("UTC"))
        with h5py.File(io.BufferedReader(DS.ArchivoRemoto(url), buffer_size=2 ** 16), "r") as f:
            acm = f["ACM"][r0:r1_, c0:c1].astype(float)
        acm[acm > 3] = np.nan
        fig, ax = plt.subplots(figsize=(6, 6), dpi=100)
        fig.patch.set_facecolor(OSCURO)
        ax.set_facecolor(OSCURO)
        dibujar_deptos(ax, deptos)
        nube = np.where(acm >= 2, np.where(acm >= 3, 1.0, 0.6), np.nan)
        ax.pcolormesh(lo, la, nube, cmap="Greys_r", vmin=0, vmax=1, alpha=0.88, shading="auto", edgecolors="none", linewidth=0, antialiased=False, zorder=3)
        for km, estilo in ((5, "-"), (15, "--"), (40, ":")):
            ang = np.linspace(0, 2 * np.pi, 200)
            ax.plot(lon0 + km / (111.32 * np.cos(np.radians(lat0))) * np.cos(ang), lat0 + km / 110.57 * np.sin(ang),
                    estilo, color=AMBAR, lw=2, zorder=5)
        ax.plot(lon0, lat0, "o", color=AMBAR, ms=7, mec=OSCURO, mew=1.5, zorder=6)
        ax.set_xlim(lon0 - 1.15, lon0 + 1.15)
        ax.set_ylim(lat0 - 1.15, lat0 + 1.15)
        ax.set_aspect(1 / np.cos(np.radians(lat0)))
        ax.axis("off")
        fig.subplots_adjust(0, 0, 1, 1)
        fig.savefig(IMG / "satelite" / f"{h:02d}.webp", facecolor=OSCURO, pil_kwargs={"quality": 82})
        plt.close(fig)
        fila = s[s.t.dt.hour == h]
        cuadros.append({"h": h, "img": f"/img/satelite/{h:02d}.webp",
                        "cf5": r1(fila.cf5.iloc[0], 2) if len(fila) else None,
                        "cf15": r1(fila.cf15.iloc[0], 2) if len(fila) else None,
                        "cf40": r1(fila.cf40.iloc[0], 2) if len(fila) else None,
                        "real": r1(x_dia.y.get(h, np.nan) * 1000, 0), "techo": r1(x_dia.y_cs.get(h, np.nan) * 1000, 0)})
        print("satélite", h, flush=True)
    return {"fecha": DIA_SATELITE, "cuadros": cuadros}


def poligonos():
    g = json.load(open(DATOS / "mapa" / "colombia_departamentos.geojson", encoding="utf-8"))
    out = []
    for f in g["features"]:
        geo = f["geometry"]
        for p in (geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]):
            out.append(np.array(p[0]))
    return out


def dibujar_deptos(ax, deptos):
    from matplotlib.collections import PatchCollection
    from matplotlib.patches import Polygon
    ax.add_collection(PatchCollection([Polygon(p, closed=True) for p in deptos], facecolor=TIERRA, edgecolor=BORDE,
                                      linewidth=0.8, zorder=1))


# ---------- paso 8: el grafo de vecinas ----------
def grafo(cod):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    pl = pd.read_csv(DATOS / "plantas_xm.csv")
    pl = pl[pl.excluida.fillna("").eq("")].reset_index(drop=True)
    sole = pl.sole_id.notna().values
    # el grafo se arma con las coordenadas que usa el modelo; se dibuja con las de Solé redondeadas a 0,1°
    la, lo = np.radians(pl.lat.values), np.radians(pl.lon.values)
    dist = 6371 * 2 * np.arcsin(np.sqrt(np.sin((la[:, None] - la[None]) / 2) ** 2 +
                                        np.cos(la[:, None]) * np.cos(la[None]) * np.sin((lo[:, None] - lo[None]) / 2) ** 2))
    np.fill_diagonal(dist, np.inf)
    vec = [[j for j in np.argsort(dist[i])[:8] if dist[i, j] <= 150] for i in range(len(pl))]
    plat = np.where(sole, pl.lat.round(1), pl.lat).astype(float)
    plon = np.where(sole, pl.lon.round(1), pl.lon).astype(float)
    ext = (-76.4, -71.6, 7.4, 11.9)
    dentro = (plon >= ext[0]) & (plon <= ext[1]) & (plat >= ext[2]) & (plat <= ext[3])
    i_min = int(np.flatnonzero(pl.codigo.values == cod)[0])
    d_min = sorted(dist[i_min, j] for j in vec[i_min])
    # las vecinas de la minigranja de ejemplo están a pocos km (comparten zona con otras minigranjas): para que el
    # grafo se vea, se resalta una planta pública de XM con 8 vecinas repartidas, la de mediana más cercana a 60 km
    cand = [i for i in range(len(pl)) if dentro[i] and not sole[i] and len(vec[i]) == 8]
    i0 = min(cand, key=lambda i: abs(np.median([dist[i, j] for j in vec[i]]) - 60))
    fig, ax = plt.subplots(figsize=(9, 8.4), dpi=110)
    fig.patch.set_facecolor(OSCURO)
    ax.set_facecolor(OSCURO)
    dibujar_deptos(ax, poligonos())
    for i in range(len(pl)):
        for j in vec[i]:
            ax.plot([plon[i], plon[j]], [plat[i], plat[j]], color="#8FB8EA", lw=0.6, alpha=0.35, zorder=2)
    for j in vec[i0]:
        ax.plot([plon[i0], plon[j]], [plat[i0], plat[j]], color=AMBAR, lw=2.2, zorder=4)
    ax.scatter(plon[~sole], plat[~sole], s=22, color=AZUL, edgecolor=CLARO, linewidth=0.6, zorder=5)
    ax.scatter(plon[sole], plat[sole], s=22, color=CLARO, edgecolor=OSCURO, linewidth=0.6, zorder=5)
    ax.scatter([plon[i0]], [plat[i0]], s=150, color=AMBAR, edgecolor=OSCURO, linewidth=1.5, zorder=6)
    ax.set_xlim(ext[0], ext[1])
    ax.set_ylim(ext[2], ext[3])
    ax.set_aspect(1 / np.cos(np.radians(9.6)))
    ax.axis("off")
    fig.subplots_adjust(0, 0, 1, 1)
    fig.savefig(IMG / "grafo.webp", facecolor=OSCURO, pil_kwargs={"quality": 85})
    plt.close(fig)
    d0 = sorted(dist[i0, j] for j in vec[i0])
    return {"vecinas": len(vec[i0]), "dist_min": r1(d0[0], 0), "dist_max": r1(d0[-1], 0),
            "minigranja_max": r1(d_min[-1], 0),
            "plantas_mapa": int(dentro.sum()), "sole_mapa": int((dentro & sole).sum())}


def main():
    cod, r = planta()
    pid = int(r.sole_id)
    d = serie(cod)
    salida = {}
    salida["pvsyst"] = pvsyst(pid, cod, d)
    print("pvsyst listo", flush=True)
    salida["techo"] = techo(d)
    salida["clima"] = clima(cod, d)
    salida["grafo"] = grafo(cod)
    print("grafo listo", flush=True)
    if os.environ.get("SIN_SATELITE") and SALIDA.exists():      # reusar los cuadros ya descargados
        salida["satelite"] = json.loads(SALIDA.read_text(encoding="utf-8"))["satelite"]
    else:
        salida["satelite"] = satelite(cod, r, d)
    SALIDA.write_text(json.dumps(salida, ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8")
    print("escrito", SALIDA)


if __name__ == "__main__":
    main()
