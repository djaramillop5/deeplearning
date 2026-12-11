"""Figuras del proyecto ampliado (XM + diseño PVsyst + clima + satélite + red de grafos). Guarda en xm/figuras/."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "src"))
from figuras import AZUL, NARANJA, AQUA, AMARILLO, VIOLETA, VERDE, GRIS, TEXTO, TEXTO2, estilo  # noqa: E402

R = AQUI / "resultados"
FIG = AQUI / "figuras"
FIG.mkdir(exist_ok=True)
K = ["project_id", "timestamp", "hora_emision", "h"]

# escalera: (experimento, modelo, etiqueta, color)
ESCALERA = [
    ("xm_sin_sole", "persistencia", "Persistencia (repetir ayer)", GRIS),
    ("xm_sin_sole", "climatologia", "Climatología", "#c4c4c4"),
    ("principal_temporal", "fisica_estructura", "Referencia: entrenada con cada planta", "#8fb8ea"),
    ("xm_sin_sole", "fisica_estructura_e80", "XM: historia + física", AMARILLO),
    ("xm_sin_sole", "clima_estructura_e80", "+ clima de la víspera", AQUA),
    ("xm_sin_sole", "sat_estructura_e80", "+ satélite GOES", VIOLETA),
    ("xm_sin_sole", "gnn_estructura_e80", "+ red de grafos (vecinas)", NARANJA),
    ("xm_sin_sole", "gnn_nwp_estructura_e80", "Modelo final (+ ECMWF/GFS y contexto espacial)", AZUL),
]


def una(s, exp, mod, tarea, calib="original"):
    x = s[(s.experimento == exp) & (s.modelo == mod) & (s.tarea == tarea) & (s.calibracion == calib)]
    e = x[x.semilla == "ensamble"]
    return (e if len(e) else x[x.semilla == "s0"]).iloc[0] if len(x) else None


def guardar(fig, nombre):
    fig.savefig(FIG / f"{nombre}.png")
    plt.close(fig)


def escalera(s):
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    for ax, tarea, tit in zip(axs, ("dia_siguiente", "intradia"), ("Día siguiente", "Próximas 1–6 horas")):
        filas = [(lab, una(s, e, m, tarea), c) for e, m, lab, c in ESCALERA]
        filas = [(lab, r.MAE_pct_kwp, c) for lab, r, c in filas if r is not None]
        y = np.arange(len(filas))[::-1]
        ax.barh(y, [v for _, v, _ in filas], color=[c for *_, c in filas], height=0.62, edgecolor="white", linewidth=2)
        for yi, (_, v, _) in zip(y, filas):
            ax.text(v + 0.2, yi, f"{v:.1f} %", va="center", fontsize=9, color=TEXTO)
        ax.set_yticks(y, [lab for lab, *_ in filas])
        ax.set_xlim(0, 24)
        ax.set_title(tit)
        ax.set_xlabel("Error medio por hora de sol (% de la potencia AC)")
        ax.grid(axis="y", visible=False)
    fig.suptitle("Cada pieza baja el error en las 29 minigranjas de Solé que el modelo nunca vio", x=0.01, ha="left",
                 fontsize=12, fontweight="bold")
    fig.tight_layout()
    guardar(fig, "x01_escalera_mejoras")


def escalas(e):
    f = e[(e.experimento == "xm_sin_sole") & (e.modelo == "gnn_nwp_estructura_e80")].iloc[0]
    p = e[(e.experimento == "principal_temporal") & (e.modelo == "fisica_estructura")].iloc[0]
    items = [("Planta, hora\n(solo sol)", "planta_hora_sol"), ("Planta, hora\n(24 h)", "planta_hora_24h"),
             ("Planta,\nsemana", "planta_semana_wape"), ("Portafolio, hora\n(solo sol)", "portafolio_hora_sol"),
             ("Portafolio, hora\n(24 h)", "portafolio_hora_24h"), ("Portafolio,\ndía", "portafolio_dia_wape")]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    x = np.arange(len(items))
    ax.bar(x - 0.19, [p[c] for _, c in items], 0.36, color="#8fb8ea", label="Referencia: entrenada con cada planta", edgecolor="white", linewidth=2)
    ax.bar(x + 0.19, [f[c] for _, c in items], 0.36, color=AZUL, label="Modelo final", edgecolor="white", linewidth=2)
    for xi, (_, c) in zip(x, items):
        ax.text(xi + 0.19, f[c] + 0.25, f"{f[c]:.1f}", ha="center", fontsize=9, color=TEXTO)
    ax.axhline(5, color=NARANJA, lw=1.5, ls="--")
    ax.text(-0.45, 5.25, "meta 5 %", color=NARANJA, ha="left", fontsize=9)
    ax.set_xticks(x, [lab for lab, _ in items])
    ax.set_ylabel("Error (%)")
    ax.set_title("El error depende de la escala: el portafolio ya está bajo el 5 %")
    ax.legend(loc="upper right")
    ax.grid(axis="x", visible=False)
    guardar(fig, "x02_escalas")


def horizonte(ds):
    mods = [("principal", None, "Referencia", "#8fb8ea"), ("xm_sin_sole", "clima_estructura_e80", "+ clima", AQUA),
            ("xm_sin_sole", "sat_estructura_e80", "+ satélite", VIOLETA), ("xm_sin_sole", "gnn_estructura_e80", "+ grafos", NARANJA),
            ("xm_sin_sole", "gnn_nwp_estructura_e80", "Modelo final", AZUL)]
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    for exp, mod, lab, c in mods:
        if exp == "principal":
            continue
        fs = sorted((R / "pred" / exp).glob(f"sole__{mod}_s*.parquet"))
        if not fs:
            continue
        ps = [pd.read_parquet(f) for f in fs]
        b = ps[0][K].copy()
        b["p50"] = np.mean([q.set_index(K).p50.reindex(pd.MultiIndex.from_frame(b)).values for q in ps], 0)
        b = b.merge(ds, on=["project_id", "timestamp"])
        b = b[b.hora_emision.between(6, 15) & (b.h <= 6) & ~b.dia_anomalo & b.y.notna() & (b.y_cs > 0.005)]
        err = b.assign(e=(b.p50 - b.y).abs() * 100).groupby("h").e.mean()
        ax.plot(err.index, err.values, marker="o", ms=7, color=c, label=lab, markeredgecolor="white", markeredgewidth=2)
    ax.set_xlabel("Horas hacia adelante")
    ax.set_ylabel("Error por hora de sol (% kWac)")
    ax.set_title("Dentro del día: la primera hora es la más fácil; vecinas y satélite bajan el error en todo horizonte")
    ax.legend(ncol=2)
    guardar(fig, "x03_horizonte")


def regiones(r):
    d = r[r.tarea == "dia_siguiente"].pivot_table(index="region", columns="modelo", values="MAE_pct_kwp")
    d = d.drop(index="todas").sort_values("gnn_nwp_estructura_e80")
    n = r[(r.tarea == "dia_siguiente") & (r.modelo == "climatologia")].set_index("region").plantas
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    y = np.arange(len(d))[::-1]
    for col, c, lab in (("climatologia", "#c4c4c4", "Climatología"), ("gnn_nwp_estructura_e80", AZUL, "Modelo final")):
        ax.scatter(d[col], y, s=90, color=c, zorder=3, label=lab, edgecolor="white", linewidth=2)
    for yi, (reg, row) in zip(y, d.iterrows()):
        ax.plot([row.gnn_nwp_estructura_e80, row.climatologia], [yi, yi], color="#d0d0d0", lw=3, zorder=2)
        ax.text(row.gnn_nwp_estructura_e80 - 0.15, yi, f"{row.gnn_nwp_estructura_e80:.1f}", ha="right", va="center", fontsize=9)
    ax.set_yticks(y, [f"{reg} ({int(n.get(reg, 0))})" for reg in d.index])
    ax.set_xlabel("Error día siguiente (% kWac, horas de sol)")
    ax.set_title("Resto del país (plantas de XM): mejora en todas las regiones")
    ax.set_xlim(d.gnn_nwp_estructura_e80.min() - 0.8, d.climatologia.max() + 0.3)
    ax.set_ylim(-0.6, len(d) - 0.2)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2)
    guardar(fig, "x04_regiones")


def abanico(ds):
    fs = sorted((R / "pred" / "xm_sin_sole").glob("sole__gnn_nwp_estructura_e80_s*.parquet"))
    p = pd.read_parquet(fs[0])
    p = p[p.hora_emision == 0].drop(columns=["y", "y_cs", "dia_anomalo"], errors="ignore").merge(ds, on=["project_id", "timestamp"])
    cod = "4S7E"   # El Son (Valledupar)
    g = p[(p.project_id == cod) & (p.timestamp >= "2026-10-05") & (p.timestamp < "2026-10-12")].sort_values("timestamp")
    fig, ax = plt.subplots(figsize=(10, 3.6))
    t = g.timestamp.dt.tz_localize(None)
    ax.fill_between(t, g.p10, g.p90, color=AZUL, alpha=0.18, lw=0, label="P10–P90")
    ax.plot(t, g.p50, color=AZUL, lw=1.8, label="P50 pronosticado")
    ax.plot(t, g.y, color=TEXTO, lw=1.2, label="Generación real")
    ax.set_ylabel("kWh por kWac")
    ax.set_title("Pronóstico del día siguiente para una minigranja que el modelo nunca vio (una semana de octubre de 2026)")
    ax.legend(ncol=3, loc="upper left")
    guardar(fig, "x05_abanico")


def main():
    estilo()
    s = pd.read_csv(R / "metricas_sole.csv")
    escalera(s)
    escalas(pd.read_csv(R / "metricas_escalas.csv"))
    regiones(pd.read_csv(R / "metricas_resto.csv"))
    ds = pd.read_parquet(AQUI / "datos" / "dataset_xm.parquet", columns=["project_id", "timestamp", "y", "y_cs", "dia_anomalo"])
    ds = ds[ds.timestamp >= "2026-09-01"]
    horizonte(ds)
    abanico(ds)
    print("figuras en", FIG)


if __name__ == "__main__":
    main()
