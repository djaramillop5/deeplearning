"""Mapas de Colombia con el pronóstico de cada planta (coordenadas públicas de PARATEC; para las minigranjas de
Solé sin registro en PARATEC, las propias redondeadas a 0,1°). Límites de departamentos: Natural Earth.

x06_mapa_calidad.png   por planta: error del día siguiente, ancho del rango P10–P90 y error mensual.
x07_mapa_pronostico.png un día de prueba: energía esperada (P50), rango P10–P90 y lo que pasó de verdad.
Guarda además xm/resultados/mapa_por_planta.csv.
"""
import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "src"))
from figuras import TEXTO, TEXTO2, estilo  # noqa: E402

D, R, FIG = AQUI / "datos", AQUI / "resultados", AQUI / "figuras"
# MAPA_ANONIMO=1: redondea a 0,1° también las minigranjas de Solé registradas en PARATEC (versión pública).
ANONIMO = os.environ.get("MAPA_ANONIMO") == "1"
FIG = Path(os.environ.get("MAPA_SALIDA", FIG))
K = ["project_id", "timestamp", "hora_emision", "h"]
EXT = (-79.4, -66.8, -4.3, 12.6)


def base(ax):
    g = json.load(open(D / "mapa" / "colombia_departamentos.geojson", encoding="utf-8"))
    polys = []
    for f in g["features"]:
        geo = f["geometry"]
        partes = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
        for p in partes:
            polys.append(Polygon(np.array(p[0]), closed=True))
    ax.add_collection(PatchCollection(polys, facecolor="#f3f4f6", edgecolor="#c9ccd2", linewidth=0.6, zorder=1))
    ax.set_xlim(EXT[0], EXT[1]); ax.set_ylim(EXT[2], EXT[3])
    ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.grid(False)


def coordenadas():
    pl = pd.read_csv(D / "plantas_xm.csv")
    pl = pl[pl.excluida.fillna("").eq("")].set_index("codigo")
    lat = pl.lat_par.where(pl.lat_par.notna(), pl.lat.round(1))
    lon = pl.lon_par.where(pl.lon_par.notna(), pl.lon.round(1))
    if ANONIMO:
        sole = pl.sole_id.notna()
        lat = lat.where(~sole, pl.lat_par.fillna(pl.lat).round(1))
        lon = lon.where(~sole, pl.lon_par.fillna(pl.lon).round(1))
    return pd.DataFrame({"lat": lat, "lon": lon, "region": pl.region, "nombre": pl.nombre, "sole": pl.sole_id.notna()})


def pred_final():
    out = []
    for conj in ("sole", "resto"):
        ps = [pd.read_parquet(R / "pred" / "xm_sin_sole" / f"{conj}__gnn_nwp_estructura_e80_s{s}.parquet") for s in (0, 1)]
        b = ps[0][K].copy()
        for c in ("p10", "p50", "p90"):
            b[c] = np.mean([p.set_index(K)[c].reindex(pd.MultiIndex.from_frame(ps[0][K])).values for p in ps], 0)
        out.append(b)
    return pd.concat(out)


def por_planta(p, ds):
    d = p[p.hora_emision == 0].merge(ds, on=["project_id", "timestamp"])
    d = d[~d.dia_anomalo & d.y.notna() & (d.y_cs > 0.005) & (d.timestamp < "2026-11-09")]
    t = d.assign(e=(d.p50 - d.y).abs() * 100, ancho=(d.p90 - d.p10) * 100,
                 dentro=(d.y >= d.p10) & (d.y <= d.p90)).groupby("project_id").agg(
        error_dia=("e", "mean"), ancho_rango=("ancho", "mean"), cobertura=("dentro", "mean"))
    m = pd.read_parquet(R / "mensual" / "predicciones_mensuales.parquet")
    m = m[(m.lead == 0) & (m.escenario == "existente")]
    t["error_mes"] = (100 * (m.k50 - m.k).abs() / m.k).groupby(m.project_id).median()
    return t


def puntos(ax, df, col, cmap, vmin, vmax, etiqueta, fig):
    o = df.sort_values(col)
    sc = ax.scatter(o.lon, o.lat, c=o[col], cmap=cmap, vmin=vmin, vmax=vmax, s=34, edgecolor="white", linewidth=0.8, zorder=3)
    s = o[o.sole]
    ax.scatter(s.lon, s.lat, s=70, facecolor="none", edgecolor=TEXTO, linewidth=0.9, zorder=4)
    cb = fig.colorbar(sc, ax=ax, orientation="horizontal", fraction=0.045, pad=0.02)
    cb.set_label(etiqueta, color=TEXTO2, fontsize=9)
    cb.outline.set_visible(False)


def mapa_calidad(t, c):
    df = c.join(t, how="inner")
    fig, axs = plt.subplots(1, 3, figsize=(15, 6.6))
    paneles = [("error_dia", "Blues", 8, 18, "Error día siguiente (% kWac por hora de sol)", "Error del pronóstico del día siguiente"),
               ("ancho_rango", "Purples", 20, 50, "Ancho medio del rango P10–P90 (% kWac)", "Incertidumbre: ancho del rango P10–P90"),
               ("error_mes", "Greens", 0, 15, "Error de la energía del mes (%)", "Error del pronóstico mensual")]
    for ax, (col, cmap, a, b, lab, tit) in zip(axs, paneles):
        base(ax)
        puntos(ax, df.dropna(subset=[col]), col, cmap, a, b, lab, fig)
        ax.set_title(tit, fontsize=11)
        for reg, g in df.groupby("region"):
            if reg == "Otra" or g[col].isna().all():
                continue
            pass
    med = df.groupby("region")[["error_dia", "ancho_rango", "error_mes"]].median().round(1)
    nota = "  ·  ".join(f"{r}: {v.error_dia:.1f} % día, {v.error_mes:.1f} % mes" for r, v in med.iterrows() if r != "Otra")
    fig.suptitle(f"Calidad del pronóstico en {len(df)} plantas solares de Colombia (círculo negro: minigranjas de Solé, nunca vistas)",
                 x=0.01, ha="left", fontsize=12, fontweight="bold")
    fig.text(0.01, 0.015, "Mediana por región — " + nota, fontsize=8.5, color=TEXTO2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.96))
    fig.savefig(FIG / "x06_mapa_calidad.png")
    plt.close(fig)
    if not ANONIMO:
        df.to_csv(R / "mapa_por_planta.csv")


def mapa_pronostico(p, ds, c):
    d = p[p.hora_emision == 0].merge(ds, on=["project_id", "timestamp"])
    d = d[~d.dia_anomalo & d.y.notna()]
    d["fecha"] = d.timestamp.dt.date
    dia = d.groupby(["project_id", "fecha"]).agg(p10=("p10", "sum"), p50=("p50", "sum"), p90=("p90", "sum"), y=("y", "sum"),
                                                 n=("y", "size"))
    dia = dia[dia.n == 24].reset_index()
    # el día de prueba con más contraste entre plantas (unas nubladas, otras despejadas)
    var = dia.groupby("fecha").agg(cv=("y", lambda s: s.std() / s.mean()), n=("y", "size"))
    f = var[var.n >= 0.9 * var.n.max()].cv.idxmax()
    x = dia[dia.fecha == f].set_index("project_id").join(c, how="inner")
    x["dentro"] = (x.y >= x.p10) & (x.y <= x.p90)
    fig, axs = plt.subplots(1, 3, figsize=(15, 6.6))
    vmax = float(np.ceil(x[["p90", "y"]].max().max()))
    for ax, col, tit in zip(axs[:2], ("p50", "y"), (f"Pronóstico P50 emitido la víspera", "Generación real")):
        base(ax)
        sc = ax.scatter(x.lon, x.lat, c=x[col], cmap="YlOrBr", vmin=0, vmax=vmax, s=36, edgecolor="white", linewidth=0.8, zorder=3)
        cb = fig.colorbar(sc, ax=ax, orientation="horizontal", fraction=0.045, pad=0.02)
        cb.set_label("Energía del día (kWh por kW AC)", color=TEXTO2, fontsize=9); cb.outline.set_visible(False)
        ax.set_title(tit, fontsize=11)
    ax = axs[2]
    base(ax)
    rel = 100 * (x.p90 - x.p10) / x.p50.clip(lower=0.1)
    sc = ax.scatter(x.lon, x.lat, s=6 + 0.6 * rel, c=np.where(x.dentro, "#257de0", "#f47230"), alpha=0.75,
                    edgecolor="white", linewidth=0.6, zorder=3)
    ax.set_title("Rango P10–P90 y si la realidad cayó dentro", fontsize=11)
    ax.text(EXT[0] + 0.2, EXT[2] + 2.6, "Tamaño del círculo: ancho del rango\nfrente al P50 (más grande = más incierto)",
            fontsize=8.5, color=TEXTO2)
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], marker="o", ls="", color="#257de0", label=f"dentro del rango ({x.dentro.sum()})"),
                       Line2D([], [], marker="o", ls="", color="#f47230", label=f"fuera del rango ({(~x.dentro).sum()})")],
              loc="lower left", fontsize=9)
    fig.suptitle(f"Pronóstico del día siguiente para {len(x)} plantas · {pd.Timestamp(f):%d de %B de %Y}",
                 x=0.01, ha="left", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(FIG / "x07_mapa_pronostico.png")
    plt.close(fig)
    return f, x


def main():
    estilo()
    import locale
    try:
        locale.setlocale(locale.LC_TIME, "es_CO.UTF-8")
    except locale.Error:
        try:
            locale.setlocale(locale.LC_TIME, "Spanish_Colombia")
        except locale.Error:
            pass
    c = coordenadas()
    ds = pd.read_parquet(D / "dataset_xm.parquet", columns=["project_id", "timestamp", "y", "y_cs", "dia_anomalo"])
    ds = ds[ds.timestamp >= "2026-09-01"]
    p = pred_final()
    t = por_planta(p, ds)
    mapa_calidad(t, c)
    f, x = mapa_pronostico(p, ds, c)
    print("día del mapa:", f, "| plantas:", len(x), "| dentro del rango:", int(x.dentro.sum()))


if __name__ == "__main__":
    main()
