"""Protocolo común: periodos, particiones por planta/región, métricas y modelos de referencia.

Unidad de trabajo: y = energía exportada en la hora / kWp  (kWh/kWp, entre 0 y ~1).
Pronóstico: en una hora de emisión t0 se pronostican las 24 horas siguientes (t0 ... t0+23).
  - Día siguiente: emisión a las 00:00 -> curva completa del día (convención usual del día siguiente).
  - Intradía: emisiones entre 06:00 y 15:00, horizontes 1 a 6 h.
Las métricas se calculan solo en horas de sol (y_cs > 0) de días no anómalos.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos"
RES = RAIZ / "resultados"

FIN_TRAIN = pd.Timestamp("2026-06-30 23:00", tz="America/Bogota")
INI_VAL, FIN_VAL = pd.Timestamp("2026-07-01", tz="America/Bogota"), pd.Timestamp("2026-08-31 23:00", tz="America/Bogota")
INI_TEST = pd.Timestamp("2026-09-01", tz="America/Bogota")
CUANTILES = (0.1, 0.5, 0.9)
H = 24            # horizonte (horas)
UMBRAL_SOL = 0.005  # y_cs mínimo (kWh/kWp) para considerar una hora "de sol"

REGIONES_FUERA = ["Santander", "Sucre", "La Guajira"]   # regiones que se dejan fuera completas
N_PLIEGUES_SITIO = 5                                    # pliegues por sitio dentro del Cesar


def cargar():
    df = pd.read_parquet(DATOS / "dataset_horario.parquet")
    pl = pd.read_csv(DATOS / "plantas.csv")
    return df, pl


def periodo(ts: pd.Series) -> pd.Series:
    return pd.Series(np.select([ts <= FIN_TRAIN, ts <= FIN_VAL], ["train", "val"], "test"), index=ts.index)


def pliegues_por_sitio(pl: pd.DataFrame, semilla: int = 0) -> list[list[int]]:
    """Reparte los sitios del Cesar en N pliegues balanceados por número de plantas.

    Las plantas del mismo sitio (a < 3 km, mismo clima) quedan siempre en el mismo pliegue,
    igual que los pacientes en un estudio médico: así no hay fuga de clima entre train y test.
    """
    ces = pl[pl.region == "Cesar"]
    sitios = ces.groupby("sitio").project_id.apply(list)
    rng = np.random.default_rng(semilla)
    orden = sorted(sitios.index, key=lambda s: (-len(sitios[s]), rng.random()))
    pliegues = [[] for _ in range(N_PLIEGUES_SITIO)]
    for s in orden:
        min(pliegues, key=len).extend(sitios[s])
    return [sorted(p) for p in pliegues]


def escenarios(pl: pd.DataFrame) -> list[dict]:
    """Lista de escenarios de evaluación: cada uno define plantas de entrenamiento y de prueba."""
    todas = pl.project_id.tolist()
    esc = [{"nombre": "temporal", "tipo": "temporal", "train": todas, "test": todas}]
    for k, fuera in enumerate(pliegues_por_sitio(pl)):
        esc.append({"nombre": f"planta_fuera_{k}", "tipo": "planta_fuera",
                    "train": [p for p in todas if p not in fuera], "test": fuera})
    for reg in REGIONES_FUERA:
        fuera = pl[pl.region == reg].project_id.tolist()
        esc.append({"nombre": f"region_fuera_{reg.replace(' ', '_')}", "tipo": "region_fuera",
                    "train": [p for p in todas if p not in fuera], "test": fuera})
    return esc


# ----------------------------------------------------------------------------- métricas

def pinball(y, q, tau):
    d = y - q
    return np.mean(np.maximum(tau * d, (tau - 1) * d))


def metricas(pred: pd.DataFrame, ref: pd.DataFrame | None = None) -> dict:
    """pred: columnas y, y_cs, p10, p50, p90, dia_anomalo (+ fecha, project_id).

    ref (opcional): predicción de referencia con la misma indexación para el skill score.
    """
    m = (pred.y_cs > UMBRAL_SOL) & (~pred.dia_anomalo) & pred.y.notna()
    p = pred[m]
    err = p.p50 - p.y
    out = {
        "n_horas": int(m.sum()),
        "MAE_pct_kwp": 100 * np.mean(np.abs(err)),       # % de la capacidad instalada por hora
        "RMSE_pct_kwp": 100 * np.sqrt(np.mean(err ** 2)),
        "sesgo_pct_kwp": 100 * np.mean(err),
        "pinball_pct_kwp": 100 * np.mean([pinball(p.y, p[f"p{int(t*100)}"], t) for t in CUANTILES]),
        "cobertura_80": float(np.mean((p.y >= p.p10) & (p.y <= p.p90))),
        "ancho_80_pct_kwp": 100 * np.mean(p.p90 - p.p10),
    }
    if p.duplicated(["project_id", "timestamp"]).any():
        # intradía: cada hora objetivo aparece en varias emisiones; el total diario no aplica
        out["MAE_diario_kwh_kwp"] = out["WAPE_diario_pct"] = np.nan
    else:
        diario = p.groupby(["project_id", "fecha"])[["y", "p50"]].sum()
        out["MAE_diario_kwh_kwp"] = float(np.mean(np.abs(diario.p50 - diario.y)))
        out["WAPE_diario_pct"] = float(100 * np.sum(np.abs(diario.p50 - diario.y)) / np.sum(diario.y))
    if ref is not None:
        r = ref.loc[p.index]
        out["skill_RMSE_pct"] = float(100 * (1 - np.sqrt(np.mean(err ** 2)) / np.sqrt(np.mean((r.p50 - p.y) ** 2))))
    return out


# ----------------------------------------------------------------------------- referencias

def indice_cs(df: pd.DataFrame) -> pd.Series:
    """Índice de cielo despejado k = y / y_cs (solo en horas de sol, recortado a [0, 1.5])."""
    k = df.y / df.y_cs.where(df.y_cs > UMBRAL_SOL)
    return k.clip(0, 1.5)


def tabla_pronosticos(df: pd.DataFrame, horas_emision=(0,), horizontes=range(1, H + 1)) -> pd.DataFrame:
    """Construye la tabla larga (planta, emisión t0, horizonte h, objetivo t) para evaluar."""
    filas = []
    for pid, g in df.groupby("project_id"):
        ts = g.timestamp.values
        idx = np.arange(len(g))
        emis = idx[np.isin(g.hora.values, horas_emision)]
        for h in horizontes:
            obj = emis + (h - 1)
            ok = obj < len(g)
            filas.append(pd.DataFrame({"project_id": pid, "i_emision": emis[ok], "i_obj": obj[ok], "h": h}))
    t = pd.concat(filas, ignore_index=True)
    return t


def persistencia_inteligente(df: pd.DataFrame, tabla: pd.DataFrame) -> pd.DataFrame:
    """Referencia: el índice de cielo despejado de la última hora comparable conocida, por la física de hoy.

    Para cada objetivo t con emisión t0: usa k de la misma hora del último día observado
    (t-24h si t-24h < t0; si no, t-48h). Intervalos: cuantiles del error relativo en train.
    """
    out = []
    for pid, g in df.groupby("project_id"):
        g = g.reset_index(drop=True)
        k = indice_cs(g).fillna(0).values
        tb = tabla[tabla.project_id == pid]
        i_obj, i_em = tb.i_obj.values, tb.i_emision.values
        lag = np.where(i_obj - 24 < i_em, 24, 48)
        src = i_obj - lag
        ok = src >= 0
        p50 = np.where(ok, k[np.clip(src, 0, None)] * g.y_cs.values[i_obj], np.nan)
        o = g.loc[i_obj, ["project_id", "timestamp", "fecha", "hora", "y", "y_cs", "dia_anomalo"]].copy()
        o["h"] = tb.h.values
        o["p50"] = p50
        out.append(o)
    o = pd.concat(out, ignore_index=True)
    return o


def intervalos_por_error_relativo(pred_train: pd.DataFrame, pred: pd.DataFrame) -> pd.DataFrame:
    """Agrega p10/p90 a una predicción puntual con cuantiles del error escalado por y_cs (en train)."""
    m = (pred_train.y_cs > UMBRAL_SOL) & (~pred_train.dia_anomalo) & pred_train.p50.notna()
    e = ((pred_train.y - pred_train.p50) / pred_train.y_cs)[m]
    q10, q90 = np.quantile(e, 0.1), np.quantile(e, 0.9)
    pred = pred.copy()
    pred["p10"] = (pred.p50 + q10 * pred.y_cs).clip(lower=0)
    pred["p90"] = (pred.p50 + q90 * pred.y_cs).clip(lower=0)
    return pred


def climatologia(df_train: pd.DataFrame, df_obj: pd.DataFrame) -> pd.DataFrame:
    """Referencia probabilística: cuantiles de k por hora del día y mes, aprendidos en train × física de hoy.

    Si la planta no está en train (plantas/regiones fuera), usa la climatología conjunta.
    """
    tr = df_train[(~df_train.dia_anomalo) & (df_train.y_cs > UMBRAL_SOL)].copy()
    tr["k"] = indice_cs(tr)
    tr["mes"] = tr.timestamp.dt.month
    q = tr.groupby(["hora", "mes"]).k.quantile(list(CUANTILES)).unstack()
    q.columns = ["p10", "p50", "p90"]
    o = df_obj.copy()
    o["mes"] = o.timestamp.dt.month
    o = o.merge(q, left_on=["hora", "mes"], right_index=True, how="left")
    for c in ["p10", "p50", "p90"]:
        o[c] = (o[c].fillna(0) * o.y_cs).clip(lower=0)
    return o.drop(columns="mes")


def recalibrar_conforme(val: pd.DataFrame, pred: pd.DataFrame, alfa: float = 0.2) -> pd.DataFrame:
    """Recalibración conforme (CQR) del intervalo [p10, p90] con puntaje escalado por la física.

    Puntaje en validación: s = max(p10 - y, y - p90) / y_cs. Se amplía (o estrecha) el intervalo
    en el cuantil (1-alfa)(1+1/n) de s, multiplicado por y_cs de cada hora.
    """
    m = (val.y_cs > UMBRAL_SOL) & (~val.dia_anomalo) & val.y.notna()
    v = val[m]
    s = np.maximum(v.p10 - v.y, v.y - v.p90) / v.y_cs
    n = len(s)
    qhat = np.quantile(s, min(1.0, (1 - alfa) * (1 + 1 / n)))
    pred = pred.copy()
    pred["p10"] = (pred.p10 - qhat * pred.y_cs).clip(lower=0)
    pred["p90"] = pred.p90 + qhat * pred.y_cs
    pred["p50"] = pred.p50.clip(pred.p10, pred.p90)
    return pred


def recalibrar_adaptativo(val: pd.DataFrame, pred: pd.DataFrame, alfa: float = 0.2, ventana_dias: int = 30) -> pd.DataFrame:
    """Recalibración conforme con ventana móvil: el día d usa los puntajes de los `ventana_dias` días previos.

    Es operativamente válida: al emitir el pronóstico del día d (00:00) ya se conocen los errores
    hasta d-1. Al inicio de la prueba la ventana toma los últimos días de validación; luego, los
    errores reales de las plantas pronosticadas (también las nuevas, que ya están operando).
    Así el intervalo se adapta a cambios de temporada que una calibración fija no ve.
    """
    def puntajes(df):
        m = (df.y_cs > UMBRAL_SOL) & (~df.dia_anomalo) & df.y.notna()
        d = df[m]
        return pd.DataFrame({"fecha": d.fecha.values,
                             "s": (np.maximum(d.p10 - d.y, d.y - d.p90) / d.y_cs).values})
    pool = pd.concat([puntajes(val), puntajes(pred)], ignore_index=True).sort_values("fecha")
    fechas = np.sort(pred.fecha.unique())
    qd = {}
    for d in fechas:
        w = pool.s[(pool.fecha < d) & (pool.fecha >= d - pd.Timedelta(days=ventana_dias))].values
        qd[d] = np.quantile(w, min(1.0, (1 - alfa) * (1 + 1 / len(w)))) if len(w) > 50 else 0.0
    q = pred.fecha.map(qd).values
    pred = pred.copy()
    pred["p10"] = (pred.p10 - q * pred.y_cs).clip(lower=0)
    pred["p90"] = pred.p90 + q * pred.y_cs
    pred["p50"] = pred.p50.clip(pred.p10, pred.p90)
    return pred
