"""Evalúa los experimentos con XM y los compara con el modelo de referencia en las mismas horas.

Unidades: % de la potencia AC nominal (kWac) por hora de sol. Las predicciones del modelo de referencia
(kWh/kWp) se pasan a kWh/kWac con el kWp y el kWac del diseño PVsyst.
Máscara común: horas con techo de diseño > umbral, días no anómalos (definidos en el conjunto de XM).

Salidas en xm/resultados/:
  metricas_sole.csv    las 29 minigranjas de Solé: modelos XM (sin y con Solé en el entrenamiento),
                       modelo de referencia (planta nunca vista y temporal) y referencias.
  metricas_resto.csv   resto de plantas de XM (temporal), total y por región.
  fuga_techo.csv       el mismo modelo con techo de diseño vs techos calibrados con datos.
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "src"))
import protocolo as P  # noqa: E402

R = AQUI / "resultados"
PRED = R / "pred"
CLAVE = ["project_id", "timestamp", "hora_emision", "h"]
SOLE = {5: "5O14", 8: "5H1M", 11: "3JPM", 13: "3JQC", 14: "3JQE", 15: "3NR8", 16: "3MHB", 17: "3Q9K", 19: "4S1G",
        21: "4ULO", 22: "4S7E", 23: "4SO8", 24: "4RMR", 25: "3RGZ", 26: "4SO2", 27: "5B15", 28: "4ULS", 29: "4Z8P",
        30: "4WWQ", 31: "4XOU", 32: "4Z8N", 33: "4Z8L", 75: "5LSN", 77: "5LSO", 103: "5H1N", 107: "5JJA",
        108: "5H1F", 109: "5E3F", 210: "5TG6"}


def tarea(df, t):
    return df[df.hora_emision == 0] if t == "dia_siguiente" else df[df.hora_emision.between(6, 15) & (df.h <= 6)]


def leer(exp, conj, nom):
    f = PRED / exp / f"{conj}__{nom}.parquet"
    return pd.read_parquet(f) if f.exists() else None


def ensamble(partes):
    """Promedio de cuantiles entre semillas (orden P10 ≤ P50 ≤ P90 se conserva)."""
    b = partes[0].set_index(CLAVE)
    for c in ("p10", "p50", "p90"):
        b[c] = np.mean([p.set_index(CLAVE)[c].reindex(b.index).values for p in partes], 0)
    return b.reset_index()


def modelos_de(exp, conj):
    noms = sorted({f.stem.split("__", 1)[1] for f in (PRED / exp).glob(f"{conj}__*.parquet")})
    out = {}
    for n in noms:
        m = re.match(r"(.+)_s(\d+)$", n)
        out.setdefault(m.group(1) if m else n, []).append(n)
    return out


def nuestros():
    """Predicciones del modelo de referencia en las 29 plantas, en kWh/kWac."""
    if not (AQUI / "datos" / "diseno_sole.csv").exists() or not (AQUI.parent / "resultados" / "pred").exists():
        print("Sin el diseño PVsyst (privado) ni las predicciones del modelo de referencia: se omite esa comparación.")
        return {}
    dis = pd.read_csv(AQUI / "datos" / "diseno_sole.csv").set_index("project_id")
    fac = (dis.kwp / dis.kwac).to_dict()
    base = AQUI.parent / "resultados" / "pred"
    out = {}
    for nom, dirs in (("principal_planta_nueva", [d for d in base.glob("planta_fuera_*")] + [d for d in base.glob("region_fuera_*")]),
                      ("principal_temporal", [base / "temporal"])):
        for mod in ("fisica_estructura", "sin_fisica", "xgb"):
            partes = []
            for s in range(3):
                if not all((d / f"test__{mod}_s{s}.parquet").exists() for d in dirs):
                    continue                     # solo semillas completas en todas las plantas
                pp = [pd.read_parquet(d / f"test__{mod}_s{s}.parquet") for d in dirs]
                if pp:
                    x = pd.concat(pp)
                    x = x[x.project_id.isin(SOLE)]
                    f = x.project_id.map(fac)
                    for c in ("p10", "p50", "p90"):
                        x[c] = x[c] * f
                    x["project_id"] = x.project_id.map(SOLE)
                    partes.append(x[CLAVE + ["p10", "p50", "p90"]])
            if partes:
                out[f"{nom}__{mod}"] = partes
    return out


def con_verdad(pred, verdad):
    """Reemplaza y, y_cs y dia_anomalo por los del conjunto de XM con techo de diseño (máscara común)."""
    return pred[CLAVE + ["p10", "p50", "p90"]].merge(verdad, on=["project_id", "timestamp"], how="inner")


def fila(base, pred, ref, val=None):
    out = [{**base, "calibracion": "original", **P.metricas(pred, ref)}]
    if val is not None:
        pa = P.recalibrar_adaptativo(val, pred)
        out.append({**base, "calibracion": "conforme_adaptativa", **P.metricas(pa, ref)})
    return out


def escalas(cand, verdad):
    """Error en distintas escalas y convenciones para los candidatos de Solé (ensamble si hay varias semillas).
    sol: solo horas con sol (techo > umbral); 24h: todas las horas (de noche el error es 0)."""
    filas = []
    for k, (partes, _) in cand.items():
        p = ensamble(partes) if len(partes) > 1 else partes[0]
        p = con_verdad(p, verdad)
        p = p[~p.dia_anomalo & p.y.notna()]
        e = (p.p50 - p.y).abs()
        sol = p.y_cs > P.UMBRAL_SOL
        exp, mod = k.split("__")
        base = {"experimento": exp, "modelo": mod}
        d = p[p.hora_emision == 0]
        ed, sd = e[d.index], sol[d.index]
        agg = d.groupby("timestamp").agg(y=("y", "sum"), p50=("p50", "sum"), n=("project_id", "nunique"))
        agg = agg[agg.n >= agg.n.median()]
        ea = (agg.p50 - agg.y).abs() / agg.n
        dia = d[sd].groupby(["project_id", "fecha"])[["y", "p50"]].sum()
        sem = d[sd].assign(sem=pd.to_datetime(d[sd].fecha).dt.to_period("W")).groupby(["project_id", "sem"])[["y", "p50"]].sum()
        port_dia = agg.groupby(agg.index.date)[["y", "p50"]].sum()
        h1 = p[p.hora_emision.between(6, 15) & (p.h == 1)]
        filas.append({**base,
                      "planta_hora_sol": 100 * ed[sd].mean(), "planta_hora_24h": 100 * ed.mean(),
                      "portafolio_hora_sol": 100 * ea[(agg.y + agg.p50) > 0.01 * agg.n].mean(), "portafolio_hora_24h": 100 * ea.mean(),
                      "planta_dia_wape": 100 * (dia.p50 - dia.y).abs().sum() / dia.y.sum(),
                      "planta_semana_wape": 100 * (sem.p50 - sem.y).abs().sum() / sem.y.sum(),
                      "portafolio_dia_wape": 100 * (port_dia.p50 - port_dia.y).abs().sum() / port_dia.y.sum(),
                      "proxima_hora_sol": 100 * (h1.p50 - h1.y).abs()[h1.y_cs > P.UMBRAL_SOL].mean()})
    return pd.DataFrame(filas)


def main():
    ds = pd.read_parquet(AQUI / "datos" / "dataset_xm.parquet",
                         columns=["project_id", "timestamp", "fecha", "hora", "y", "y_cs", "dia_anomalo", "region"])
    ds = ds[ds.timestamp >= P.INI_VAL]
    verdad = ds.drop(columns=["region"])
    reg = ds.drop_duplicates("project_id").set_index("project_id").region
    filas, fuga, resto = [], [], []

    # ----- Solé: juego de candidatos
    cand = {}
    for exp in ("xm_sin_sole", "xm_con_sole"):
        if (PRED / exp).exists():
            for mod, noms in modelos_de(exp, "sole").items():
                cand[f"{exp}__{mod}"] = ([leer(exp, "sole", n) for n in noms],
                                         [leer(exp, "sole_val", n) for n in noms])
    for k, partes in nuestros().items():
        cand[k] = (partes, None)
    for t in ("dia_siguiente", "intradia"):
        prep = {k: [con_verdad(tarea(p, t), verdad) for p in v[0]] for k, v in cand.items()}
        claves = None
        for v in prep.values():
            for parte in v:
                idx = pd.MultiIndex.from_frame(parte[CLAVE].drop_duplicates())
                claves = idx if claves is None else claves.intersection(idx)
        ref = prep["xm_sin_sole__persistencia"][0].set_index(CLAVE).reindex(claves).reset_index()
        for k, partes in prep.items():
            exp, mod = k.split("__")
            vals = cand[k][1]
            serie = [(f"s{i}", p, vals[i] if vals else None) for i, p in enumerate(partes)]
            if len(partes) > 1:
                serie.append(("ensamble", ensamble(partes), ensamble(vals) if vals else None))
            for sem, p, v in serie:
                p = p.set_index(CLAVE).reindex(claves).reset_index()
                vv = con_verdad(tarea(v, t), verdad) if v is not None and mod not in ("persistencia",) else None
                filas += fila({"conjunto": "sole_29", "tarea": t, "experimento": exp, "modelo": mod, "semilla": sem},
                              p, ref, vv)
        # fuga de información en el techo (mismo modelo, techo distinto)
        for mod in ("clima_estructura", "fisica_estructura"):
            for techo in ("y_cs", "y_cs_cal_train", "y_cs_cal_todo"):
                conj = "sole" if techo == "y_cs" else f"sole_{techo}"
                f = PRED / "xm_sin_sole" / f"{conj}__{mod}_s0.parquet"
                if f.exists():
                    p = con_verdad(tarea(pd.read_parquet(f), t), verdad)
                    fuga.append({"tarea": t, "modelo": mod, "techo": techo, **P.metricas(p)})

    # ----- resto de XM (temporal), total y por región
    exp = "xm_sin_sole"
    if (PRED / exp).exists():
        for t in ("dia_siguiente", "intradia"):
            mods = modelos_de(exp, "resto")
            refp = con_verdad(tarea(leer(exp, "resto", "persistencia"), t), verdad)
            for mod, noms in mods.items():
                partes = [con_verdad(tarea(leer(exp, "resto", n), t), verdad) for n in noms]
                p = ensamble(partes) if len(partes) > 1 else partes[0]
                p = p.merge(refp[CLAVE], on=CLAVE)
                r = refp.set_index(CLAVE).reindex(pd.MultiIndex.from_frame(p[CLAVE])).reset_index()
                for region, idx in [("todas", slice(None))] + [(g, p.project_id.map(reg).eq(g).values) for g in sorted(reg.unique())]:
                    pp, rr = p[idx], r[idx]
                    if len(pp):
                        resto.append({"tarea": t, "modelo": mod, "region": region, "plantas": pp.project_id.nunique(),
                                      **P.metricas(pp, rr)})

    pd.DataFrame(filas).to_csv(R / "metricas_sole.csv", index=False)
    esc = escalas({k: v for k, v in cand.items() if k.startswith("xm_") or k.endswith("fisica_estructura")}, verdad)
    esc.to_csv(R / "metricas_escalas.csv", index=False)
    print(esc.round(2).to_string())
    pd.DataFrame(fuga).to_csv(R / "fuga_techo.csv", index=False)
    pd.DataFrame(resto).to_csv(R / "metricas_resto.csv", index=False)
    s = pd.DataFrame(filas)
    cols = ["tarea", "experimento", "modelo", "semilla", "calibracion", "n_horas", "MAE_pct_kwp", "skill_RMSE_pct",
            "cobertura_80", "WAPE_diario_pct"]
    pd.set_option("display.width", 250)
    print(s[cols].round(3).to_string())
    print(pd.DataFrame(fuga).round(3).to_string())
    print(pd.DataFrame(resto)[["tarea", "modelo", "region", "plantas", "MAE_pct_kwp", "cobertura_80"]].round(3).to_string())


if __name__ == "__main__":
    main()
