"""Figuras del informe y del póster (guardadas en figuras/)."""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import protocolo as P

FIG = P.RAIZ / "figuras"
# Paleta categórica validada (orden fijo) y tintas de texto
AZUL, NARANJA, AQUA, AMARILLO, MAGENTA, VERDE, VIOLETA, ROJO = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
GRIS, TEXTO, TEXTO2 = "#9c9c9c", "#191919", "#666666"
COLOR_MODELO = {
    "persistencia": GRIS, "climatologia": "#c4c4c4", "xgb": AMARILLO,
    "sin_fisica": NARANJA, "fisica_entrada": AQUA, "fisica_estructura": AZUL,
    "transformer_fisica_estructura": VIOLETA,
}
NOMBRE_MODELO = {
    "persistencia": "Persistencia", "climatologia": "Climatología", "xgb": "XGBoost + física",
    "sin_fisica": "LSTM sin física", "fisica_entrada": "LSTM física como entrada",
    "fisica_estructura": "LSTM física en la estructura",
    "transformer_fisica_estructura": "Transformer física en la estructura",
}
COLOR_REGION = {"Cesar": AZUL, "Santander": NARANJA, "Sucre": AQUA, "La Guajira": VIOLETA}


def estilo():
    plt.rcParams.update({
        "figure.dpi": 130, "savefig.dpi": 200, "savefig.bbox": "tight",
        "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.edgecolor": "#d0d0d0", "axes.labelcolor": TEXTO2, "xtick.color": TEXTO2, "ytick.color": TEXTO2,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ececec",
        "grid.linewidth": 0.8, "axes.axisbelow": True, "legend.frameon": False, "text.color": TEXTO,
        "lines.linewidth": 2,
    })


def guardar(fig, nombre):
    FIG.mkdir(exist_ok=True)
    fig.savefig(FIG / f"{nombre}.png")
    plt.close(fig)


def mapa_plantas(pl):
    fig, ax = plt.subplots(figsize=(5.2, 5.6))
    sit = pl.groupby("sitio").agg(lat=("lat", "mean"), lon=("lon", "mean"), n=("project_id", "size"),
                                  region=("region", "first"))
    for reg, g in sit.groupby("region"):
        ax.scatter(g.lon, g.lat, s=45 + 45 * (g.n - 1), color=COLOR_REGION[reg], edgecolor="white",
                   linewidth=2, label=f"{reg} ({pl.region.eq(reg).sum()})", zorder=3, alpha=0.9)
    ax.set_xlabel("Longitud"); ax.set_ylabel("Latitud")
    ax.set_title("29 minigranjas en 17 sitios")
    from matplotlib.lines import Line2D
    reg_h = [Line2D([], [], marker="o", linestyle="", markersize=8, color=COLOR_REGION[r],
                    label=f"{r} ({pl.region.eq(r).sum()})") for r in COLOR_REGION]
    leg = ax.legend(handles=reg_h, loc="lower left", title="Región (plantas)")
    ax.add_artist(leg)
    tam_h = [ax.scatter([], [], s=45 + 45 * (n - 1), color=GRIS, edgecolor="white") for n in (1, 2, 4)]
    ax.legend(tam_h, ["1 planta", "2 plantas", "4 plantas"], loc="upper left", title="Plantas por sitio",
              labelspacing=1.1)
    ax.set_aspect("equal")
    guardar(fig, "01_mapa_plantas")


def dias_ejemplo(df, pid=22):
    g = df[df.project_id == pid].copy()
    d = g.groupby("fecha").agg(y=("y", "sum"), ycs=("y_cs", "sum"), an=("dia_anomalo", "first"))
    d = d[~d.an]
    d["k"] = d.y / d.ycs
    despejado, nublado = d.k.idxmax(), d.k.quantile(0.1)
    nublado = (d.k - nublado).abs().idxmin()
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.2), sharey=True)
    for ax, dia, tit in zip(axs, [despejado, nublado], ["Día despejado", "Día nublado"]):
        h = g[g.fecha == dia]
        ax.fill_between(h.hora, 0, h.y_cs, color=AZUL, alpha=0.12, step="post", label="Máximo físico (cielo despejado)")
        ax.step(h.hora, h.y_cs, where="post", color=AZUL, linewidth=1.2)
        ax.step(h.hora, h.y, where="post", color=NARANJA, label="Energía real")
        ax.set_title(f"{tit} · {pd.Timestamp(dia):%d-%b-%Y}")
        ax.set_xlabel("Hora (inicio del intervalo)"); ax.set_xlim(5, 19)
    axs[0].set_ylabel("kWh por kWp")
    axs[0].legend(loc="upper left", fontsize=8)
    fig.suptitle(f"La física da el techo; la red aprende cuánto lo reducen las nubes (planta {pid})",
                 x=0.01, ha="left", fontsize=11, fontweight="bold", y=1.04)
    guardar(fig, "02_fisica_dias_ejemplo")


def convencion():
    ev = json.load(open(P.RES / "convencion_intervalo.json"))
    pp = pd.DataFrame(ev["por_planta"]).T
    fig, ax = plt.subplots(figsize=(5, 3.2))
    ax.scatter(pp.corr_fin, pp.corr_inicio, s=40, color=AZUL, edgecolor="white", linewidth=1.5, zorder=3)
    lo = min(pp.min()) - 0.01
    ax.plot([lo, 1], [lo, 1], color=GRIS, linewidth=1, linestyle="--")
    ax.set_xlabel("Correlación si la hora marca el FIN"); ax.set_ylabel("Correlación si marca el INICIO")
    ax.set_title("La hora de la base marca el inicio del intervalo")
    ax.text(0.98, 0.04, f"29 de 29 plantas sobre la diagonal\nmedia {ev['corr_media_inicio']:.3f} vs {ev['corr_media_fin']:.3f}",
            transform=ax.transAxes, ha="right", fontsize=8, color=TEXTO2)
    guardar(fig, "03_convencion_intervalo")


def particiones(pl):
    esc = P.escenarios(pl)
    filas = []
    for e in esc:
        for pid in pl.project_id:
            estado = "prueba" if (pid in e["test"] and e["tipo"] != "temporal") else ("entrenamiento" if pid in e["train"] else "")
            filas.append((e["nombre"], pid, estado))
    t = pd.DataFrame(filas, columns=["esc", "pid", "estado"]).pivot(index="esc", columns="pid", values="estado")
    t = t.loc[[e["nombre"] for e in esc if e["tipo"] != "temporal"]]
    orden = pl.sort_values(["region", "sitio"]).project_id.tolist()
    t = t[orden]
    fig, ax = plt.subplots(figsize=(10, 3.2))
    m = (t == "prueba").astype(int).values
    ax.imshow(m, cmap=matplotlib.colors.ListedColormap(["#e8eef7", NARANJA]), aspect="auto")
    ax.set_yticks(range(len(t)), [n.replace("_", " ") for n in t.index], fontsize=8)
    ax.set_xticks(range(len(orden)), [str(p) for p in orden], fontsize=7, rotation=90)
    ax.set_xlabel("Planta (ordenadas por región y sitio)")
    ax.grid(False)
    ax.set_title("Plantas en prueba (naranja) por escenario; las del mismo sitio siempre van juntas")
    guardar(fig, "04_particiones")


TIPOS = {"temporal": "Plantas conocidas\n(prueba temporal)", "planta_fuera": "Planta nueva\n(mismo Cesar)",
         "region_fuera": "Región nueva\n(Santander, Sucre, Guajira)"}
ORDEN_MODELOS = ["persistencia", "climatologia", "xgb", "sin_fisica", "fisica_entrada", "fisica_estructura",
                 "transformer_fisica_estructura"]


def _resumen():
    r = pd.read_csv(P.RES / "metricas_resumen.csv")
    return r[r.modelo.isin(ORDEN_MODELOS)]


def barras_metrica(metrica="MAE_pct_kwp", tarea="dia_siguiente", nombre="05_mae_por_escenario",
                   titulo="Error medio absoluto del pronóstico del día siguiente", ylabel="MAE (% de kWp por hora)"):
    r = _resumen()
    r = r[(r.tarea == tarea) & (r.calibracion == "original") & (r.tipo.isin(TIPOS))]
    mods = [m for m in ORDEN_MODELOS if m in r.modelo.unique()]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ancho = 0.8 / len(mods)
    for j, m in enumerate(mods):
        vals = [r[(r.tipo == t) & (r.modelo == m)] for t in TIPOS]
        y = [v[f"{metrica}_mean"].iloc[0] if len(v) else np.nan for v in vals]
        e = [v[f"{metrica}_std"].fillna(0).iloc[0] if len(v) else 0 for v in vals]
        x = np.arange(len(TIPOS)) + (j - (len(mods) - 1) / 2) * ancho
        ax.bar(x, y, ancho * 0.92, yerr=e, color=COLOR_MODELO[m], label=NOMBRE_MODELO[m],
               error_kw=dict(ecolor=TEXTO2, lw=1, capsize=2))
    ax.set_xticks(range(len(TIPOS)), TIPOS.values())
    ax.set_ylabel(ylabel); ax.set_title(titulo)
    ax.legend(ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.18))
    guardar(fig, nombre)


def cobertura():
    r = _resumen()
    r = r[(r.tarea == "dia_siguiente") & (r.tipo.isin(TIPOS)) &
          (r.modelo.isin(["xgb", "sin_fisica", "fisica_estructura"]))]
    estilos = {"original": ("o", "white", "Original"), "conforme": ("s", "white", "Conforme fija (jul–ago)"),
               "conforme_adaptativa": ("D", None, "Conforme adaptativa (30 días)")}
    fig, axs = plt.subplots(1, 3, figsize=(10, 3.4), sharey=True)
    for ax, m in zip(axs, ["xgb", "sin_fisica", "fisica_estructura"]):
        for k, t in enumerate(TIPOS):
            for j, (cal, (mk, relleno, etiqueta)) in enumerate(estilos.items()):
                v = r[(r.modelo == m) & (r.tipo == t) & (r.calibracion == cal)]
                if len(v):
                    ax.scatter(k + (j - 1) * 0.18, 100 * v.cobertura_80_mean.iloc[0], marker=mk, s=55,
                               color=relleno or COLOR_MODELO[m], edgecolor=COLOR_MODELO[m], linewidth=2, zorder=3,
                               label=etiqueta if k == 0 else None)
        ax.axhline(80, color=TEXTO2, linestyle="--", linewidth=1)
        ax.set_xticks(range(3), ["Conocidas", "Planta\nnueva", "Región\nnueva"], fontsize=8)
        ax.set_title(NOMBRE_MODELO[m], fontsize=9)
    axs[0].set_ylabel("Cobertura real del intervalo P10–P90 (%)")
    from matplotlib.lines import Line2D
    h = [Line2D([], [], marker=mk, linestyle="", markersize=8, markerfacecolor=rel or GRIS, markeredgecolor=GRIS,
                markeredgewidth=2, label=et) for mk, rel, et in estilos.values()]
    axs[1].legend(handles=h, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3)
    fig.suptitle("¿El 80 % prometido se cumple? (línea punteada = 80 %)", x=0.01, ha="left",
                 fontweight="bold", y=1.03)
    guardar(fig, "07_cobertura_intervalos")


def curva_pocos_datos():
    ruta = P.RES / "pocos_datos.csv"
    if not ruta.exists():
        return
    d = pd.read_csv(ruta)
    d = d[d.historia_completa]                 # sin puntos con menos historia de la indicada (planta 210)
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
    for ax, v in zip(axs, ["sin_fisica", "fisica_estructura"]):
        x = d[d.variante == v]
        for enf, col, ls in (("global", COLOR_MODELO[v], "-"), ("local", GRIS, "--")):
            g = x[x.enfoque == enf].groupby("n_dias").MAE_pct_kwp.agg(["mean", "std"]).reset_index()
            if len(g):
                ax.errorbar(g.n_dias, g["mean"], yerr=g["std"].fillna(0), color=col, linestyle=ls, marker="o",
                            markersize=7, capsize=3,
                            label="Modelo global + ajuste fino" if enf == "global" else "Red solo con esos días")
        ax.set_xticks([0, 7, 30, 90]); ax.set_xlabel("Días de historia de la planta nueva")
        ax.set_title(NOMBRE_MODELO[v], fontsize=9)
    axs[0].set_ylabel("MAE día siguiente (% de kWp)")
    axs[0].legend(fontsize=8)
    fig.text(0.01, -0.1, f"Media de {d.project_id.nunique()} plantas de Santander, Sucre y La Guajira; barras = dispersión entre plantas. "
             "La planta 210 solo entra en 0 y 7 días (tenía 18 días antes de la prueba).", fontsize=8, color=TEXTO2)
    fig.suptitle("¿Cuánta historia necesita una planta nueva? (regiones no vistas)", x=0.01, ha="left",
                 fontweight="bold", y=1.03)
    guardar(fig, "08_pocos_datos")


def abanico(pid=27, esc="region_fuera_Santander", modelo="fisica_estructura_s0", dias=7):
    ruta = P.RES / "pred" / esc / f"test__{modelo}.parquet"
    if not ruta.exists():
        return
    p = pd.read_parquet(ruta)
    p = p[(p.project_id == pid) & (p.hora_emision == 0)].sort_values("timestamp")
    ini = p.fecha.min() + pd.Timedelta(days=14)
    p = p[(p.fecha >= ini) & (p.fecha < ini + pd.Timedelta(days=dias))]
    fig, ax = plt.subplots(figsize=(10, 3.2))
    for i, f in enumerate(p[p.dia_anomalo].fecha.unique()):
        f = pd.Timestamp(f).tz_localize("America/Bogota")
        ax.axvspan(f, f + pd.Timedelta(days=1), color="#efefef", zorder=0,
                   label="Día con parada (excluido de las métricas)" if i == 0 else None)
    ax.fill_between(p.timestamp, p.p10, p.p90, color=AZUL, alpha=0.18, step="post", label="Intervalo P10–P90")
    ax.step(p.timestamp, p.p50, where="post", color=AZUL, linewidth=1.5, label="Pronóstico P50")
    ax.step(p.timestamp, p.y, where="post", color=NARANJA, linewidth=1.5, label="Energía real")
    ax.set_ylabel("kWh por kWp")
    ax.set_title(f"Planta {pid} (Santander), nunca vista en el entrenamiento: pronóstico emitido cada día a las 00:00")
    ax.legend(ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    guardar(fig, "09_abanico_planta_nueva")


def main():
    estilo()
    df, pl = P.cargar()
    mapa_plantas(pl)
    dias_ejemplo(df)
    convencion()
    particiones(pl)
    if (P.RES / "metricas_resumen.csv").exists():
        barras_metrica()
        barras_metrica("skill_RMSE_pct", "intradia", "06_skill_intradia",
                       "Mejora frente a la persistencia, intradía 1–6 h", "Skill RMSE (%)")
        barras_metrica("skill_RMSE_pct", "dia_siguiente", "06b_skill_dia_siguiente",
                       "Mejora frente a la persistencia, día siguiente", "Skill RMSE (%)")
        barras_metrica("pinball_pct_kwp", "dia_siguiente", "06c_pinball",
                       "Calidad probabilística (pérdida pinball, menor es mejor)", "Pinball (% de kWp)")
        cobertura()
        curva_pocos_datos()
        abanico()
    print("Figuras listas en", FIG)


if __name__ == "__main__":
    main()
