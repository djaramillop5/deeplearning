"""Pronóstico de la energía MENSUAL de cada planta (P10, P50, P90), con 0 y 1 mes de anticipación.

Objetivo: k del mes = energía del mes / energía de cielo despejado del mes (días válidos, sin fallas).
La energía pronosticada es k̂ · (cielo despejado del mes), que se conoce de antemano por física.

Información disponible al emitir el pronóstico del mes M con anticipación L (emisión al cierre del mes I = M-1-L):
  - historia de la planta hasta I: k del último mes, promedio de 3 meses, mismo mes del año anterior, promedio total;
  - climatología de su región para el mes calendario (otras plantas, solo meses <= I) y anomalía regional en I;
  - índice El Niño (ONI de NOAA) de la temporada que termina en I-1 (el último publicado al emitir);
  - diseño PVsyst (k de diseño del mes) para las minigranjas de Solé;
  - mes calendario, latitud, longitud, seguidor o fijo.
Dos escenarios: planta existente (usa su historia) y planta nueva (sin historia propia: diseño + región + ONI).
Validación con origen móvil: para cada mes de prueba se reentrena solo con meses objetivo <= I.

Salida: xm/resultados/mensual/ (predicciones y métricas).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

AQUI = Path(__file__).resolve().parent
D = AQUI / "datos"
OUT = AQUI / "resultados" / "mensual"
OUT.mkdir(parents=True, exist_ok=True)
TAUS = np.array([0.1, 0.5, 0.9])
PRUEBA = pd.period_range("2025-07", "2026-11", freq="M")
MESES_ONI = {"DJF": 1, "JFM": 2, "FMA": 3, "MAM": 4, "AMJ": 5, "MJJ": 6, "JJA": 7, "JAS": 8, "ASO": 9, "SON": 10, "OND": 11, "NDJ": 12}


def tabla_mensual():
    ds = pd.read_parquet(D / "dataset_xm.parquet", columns=["project_id", "timestamp", "y", "y_cs", "dia_anomalo"])
    ds["mes"] = ds.timestamp.dt.tz_localize(None).dt.to_period("M")
    ok = ~ds.dia_anomalo & ds.y.notna()
    v = ds[ok].groupby(["project_id", "mes"]).agg(e=("y", "sum"), ecs=("y_cs", "sum"),
                                                   dias=("timestamp", lambda t: t.dt.date.nunique()))
    tot = ds.groupby(["project_id", "mes"]).agg(e_bruta=("y", "sum"), ecs_mes=("y_cs", "sum"),
                                                horas=("y", "size"))
    m = v.join(tot, how="outer").reset_index()
    m["k"] = m.e / m.ecs
    m = m[(m.dias >= 20) & (m.horas >= 24 * 27)]               # meses con datos suficientes
    m.loc[(m.k < 0.2) | (m.k > 1.3), "k"] = np.nan              # meses con datos defectuosos
    return m.dropna(subset=["k"])


def oni():
    o = pd.read_csv(D / "mensual" / "oni.txt", sep=r"\s+")
    # temporada de 3 meses: se fecha por su ÚLTIMO mes (cuando ya se conoce)
    o["fin"] = [pd.Period(year=int(y) + (1 if s in ("NDJ",) else 0), month=(MESES_ONI[s] % 12) + 1, freq="M")
                for s, y in zip(o.SEAS, o.YR)]
    return o.set_index("fin").ANOM


def rasgos(m, pl, dis, men, o, M, L):
    """Rasgos para pronosticar el mes M con anticipación L (información hasta el mes I = M-1-L)."""
    I = M - 1 - L
    hist = m[m.mes <= I]
    tab = hist.pivot_table(index="project_id", columns="mes", values="k")
    reg = pl.region
    # climatología regional por mes calendario (todas las plantas, meses <= I)
    h = hist.assign(region=hist.project_id.map(reg), mc=hist.mes.dt.month)
    clim = h.groupby(["region", "mc"]).k.median()
    clim_nac = h.groupby("mc").k.median()
    anom_I = (h[h.mes == I].assign(c=lambda x: [clim.get((r, mm), np.nan) for r, mm in zip(x.region, x.mc)])
              .assign(a=lambda x: x.k - x.c).groupby("region").a.median())
    filas = []
    for c in pl.index:
        r = pl.loc[c]
        k_hist = tab.loc[c].dropna() if c in tab.index else pd.Series(dtype=float)
        f = {"project_id": c, "mes": M, "lead": L,
             "k_ult": k_hist.get(I, np.nan),
             "k_3m": k_hist[[p for p in k_hist.index if p > I - 3]].mean() if len(k_hist) else np.nan,
             "k_anio_ant": k_hist.get(M - 12, np.nan),
             "k_media": k_hist.mean() if len(k_hist) else np.nan,
             "n_meses": len(k_hist),
             "clim_region": clim.get((r.region, M.month), clim_nac.get(M.month, np.nan)),
             "anom_region": anom_I.get(r.region, np.nan),
             "oni": o.get(I - 1, np.nan), "oni_tend": o.get(I - 1, np.nan) - o.get(I - 4, np.nan),
             "mes_sin": np.sin(2 * np.pi * M.month / 12), "mes_cos": np.cos(2 * np.pi * M.month / 12),
             "lat": r.lat, "lon": r.lon, "tracker": float(str(r.geometria_cal) == "tracker"),
             "k_diseno": np.nan}
        if pd.notna(r.sole_id):
            pv = men[(men.project_id == int(r.sole_id)) & (men.mes == M.month)]
            if len(pv):
                f["k_diseno_bruto"] = float(pv.yield_kwh_kwp.iloc[0] * dis.kwp[int(r.sole_id)] / dis.kwac[int(r.sole_id)])
        filas.append(f)
    return pd.DataFrame(filas)


PROPIOS = ["k_ult", "k_3m", "k_anio_ant", "k_media", "n_meses"]
COMUNES = ["clim_region", "anom_region", "oni", "oni_tend", "mes_sin", "mes_cos", "lat", "lon", "tracker"]


def ajustar(X, y, semilla=0):
    mod = xgb.XGBRegressor(objective="reg:quantileerror", quantile_alpha=TAUS, n_estimators=300, learning_rate=0.03,
                           max_depth=3, subsample=0.8, colsample_bytree=0.8, min_child_weight=5,
                           tree_method="hist", random_state=semilla, n_jobs=8)
    mod.fit(X, y)
    return mod


def main():
    pl = pd.read_csv(D / "plantas_xm.csv")
    pl = pl[pl.excluida.fillna("").eq("")].set_index("codigo")
    if not (D / "diseno_sole.csv").exists():
        sys.exit("mensual.py necesita el diseño PVsyst de las minigranjas (datos privados de Solé, no incluidos). "
                 "Sus resultados están en xm/resultados/mensual/.")
    dis = pd.read_csv(D / "diseno_sole.csv").set_index("project_id")
    men = pd.read_csv(D / "pvsyst_mensual_sole.csv")
    m = tabla_mensual()
    o = oni()
    print(f"{m.project_id.nunique()} plantas, {len(m)} meses-planta con dato ({m.mes.min()} a {m.mes.max()})", flush=True)
    # energía de cielo despejado por mes (días válidos) para pasar k a energía
    ecs = m.set_index(["project_id", "mes"]).ecs

    # conjunto de rasgos para todos los meses objetivo y anticipaciones 0 y 1
    todos = []
    for M in pd.period_range("2023-01", "2026-11", freq="M"):
        for L in (0, 1):
            todos.append(rasgos(m, pl, dis, men, o, M, L))
    R = pd.concat(todos, ignore_index=True)
    R = R.merge(m[["project_id", "mes", "k", "e", "ecs", "e_bruta", "ecs_mes", "dias"]], on=["project_id", "mes"], how="inner")
    # k de diseño por mes: E_Grid de PVsyst / cielo despejado del mes (en kWh/kWac con días completos)
    R["k_diseno"] = R.k_diseno_bruto / (R.ecs_mes / R.mes.dt.days_in_month * R.mes.dt.days_in_month)
    R.to_parquet(OUT / "rasgos.parquet", index=False)

    preds = []
    for M in PRUEBA:
        for L in (0, 1):
            I = M - 1 - L
            tr = R[(R.mes <= I) & (R.lead == L)]
            te = R[(R.mes == M) & (R.lead == L)]
            if te.empty:
                continue
            for esc, cols in (("existente", PROPIOS + COMUNES), ("nueva", COMUNES)):
                cols_d = cols + ["k_diseno"]
                # planta nueva: se entrena sin rasgos propios; las de Solé además tienen su k de diseño
                mod = ajustar(tr[cols_d], tr.k)
                q = np.sort(mod.predict(te[cols_d]), axis=1)
                p = te[["project_id", "mes", "lead", "k", "e", "ecs"]].copy()
                p["escenario"] = esc
                p[["k10", "k50", "k90"]] = q
                preds.append(p)
        print(M, flush=True)
    P = pd.concat(preds, ignore_index=True)
    # referencias (misma información disponible)
    Rr = R.set_index(["project_id", "mes", "lead"])
    P["ref_mismo_mes_anio_ant"] = Rr.k_anio_ant.reindex(pd.MultiIndex.from_frame(P[["project_id", "mes", "lead"]])).values
    P["ref_clim_region"] = Rr.clim_region.reindex(pd.MultiIndex.from_frame(P[["project_id", "mes", "lead"]])).values
    P["ref_diseno"] = Rr.k_diseno.reindex(pd.MultiIndex.from_frame(P[["project_id", "mes", "lead"]])).values
    P["sole"] = P.project_id.map(pl.sole_id).notna()
    P.to_parquet(OUT / "predicciones_mensuales.parquet", index=False)

    def ape(est, real):
        return 100 * (est - real).abs() / real

    filas = []
    for (L, esc), g in P.groupby(["lead", "escenario"]):
        for grupo, gg in (("todas", g), ("sole", g[g.sole])):
            fila = {"lead": L, "escenario": esc, "grupo": grupo, "meses_planta": len(gg),
                    "modelo_mediana": ape(gg.k50, gg.k).median(), "modelo_media": ape(gg.k50, gg.k).mean(),
                    "cobertura_80": ((gg.k >= gg.k10) & (gg.k <= gg.k90)).mean()}
            for ref in ("ref_mismo_mes_anio_ant", "ref_clim_region", "ref_diseno"):
                x = gg.dropna(subset=[ref])
                fila[f"{ref}_mediana"] = ape(x[ref], x.k).median() if len(x) else np.nan
                fila[f"{ref}_n"] = len(x)
            # portafolio (suma de energía de las plantas del grupo, por mes)
            port = gg.assign(e50=gg.k50 * gg.ecs).groupby("mes")[["e", "e50"]].sum()
            fila["portafolio_mediana"] = ape(port.e50, port.e).median()
            fila["portafolio_media"] = ape(port.e50, port.e).mean()
            filas.append(fila)
    T = pd.DataFrame(filas)
    T.to_csv(OUT / "metricas_mensuales.csv", index=False)
    pd.set_option("display.width", 250)
    print(T.round(2).to_string())


if __name__ == "__main__":
    main()
