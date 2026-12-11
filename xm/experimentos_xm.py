"""Experimentos con el conjunto nacional de XM, mismo protocolo temporal que el modelo de referencia (src/).

  A  xm_sin_sole: entrena con todas las plantas de XM menos las 29 de Solé. Prueba en las 29 de Solé
     (plantas nunca vistas, techo calculado solo con el diseño PVsyst) y en el resto de XM (temporal).
     En Solé también se prueba con techos calibrados con datos (cal_train, cal_todo) para medir la fuga.
  B  xm_con_sole: entrena con todas, incluidas las de Solé; prueba temporal en las 29 de Solé.

Ventana de entrenamiento: desde el 3 de febrero de 2024 (inicio del archivo del pronóstico de la víspera)
hasta FIN_TRAIN, para todas las variantes. Validación jul–ago 2026; prueba 1 sep – 8 nov 2026.

Uso: HILOS=3 python xm/experimentos_xm.py --exp A --modelos clima_estructura --semillas 0
"""
import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HILOS = int(os.environ.get("HILOS", "0"))
if HILOS:
    os.environ["OMP_NUM_THREADS"] = str(HILOS)
    import tensorflow as tf
    tf.config.threading.set_intra_op_parallelism_threads(HILOS)
    tf.config.threading.set_inter_op_parallelism_threads(2)

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "src"))
sys.path.insert(0, str(AQUI))
import modelos as M  # noqa: E402
import modelos_xm as MX  # noqa: E402
import protocolo as P  # noqa: E402
from experimentos import persistencia, climatologia  # noqa: E402

MX.instalar()
D = AQUI / "datos"
R = AQUI / "resultados"
TZ = "America/Bogota"
INI_TRAIN = pd.Timestamp("2024-02-03", tz=TZ)
FIN_TEST = pd.Timestamp("2026-11-08 23:00", tz=TZ)
EMISION = [0] + list(range(6, 16))


def log(msg):
    linea = f"{time.strftime('%H:%M:%S')} {msg}"
    print(linea, flush=True)
    with open(R / "log_xm.txt", "a", encoding="utf-8") as f:
        f.write(linea + "\n")


def guardar(df, exp, conjunto, nombre):
    (R / "pred" / exp).mkdir(parents=True, exist_ok=True)
    df.to_parquet(R / "pred" / exp / f"{conjunto}__{nombre}.parquet", index=False)


ESPACIO = ("sat_estructura", "gnn_estructura", "gnn_nwp_estructura")


def clima_espacial(cl, radio_km=60):
    """Media y desviación del pronóstico (radiación y nubosidad) en las celdas a menos de radio_km de cada celda:
    contexto espacial del pronóstico (si la nube pronosticada está corrida unos km, las celdas vecinas lo muestran)."""
    cel = sorted(cl.celda25.unique())
    la = np.radians([float(c.split("_")[0]) for c in cel])
    lo = np.radians([float(c.split("_")[1]) for c in cel])
    d = 6371 * 2 * np.arcsin(np.sqrt(np.sin((la[:, None] - la[None]) / 2) ** 2 +
                                     np.cos(la[:, None]) * np.cos(la[None]) * np.sin((lo[:, None] - lo[None]) / 2) ** 2))
    W = (d <= radio_km).astype("float32")
    W /= W.sum(1, keepdims=True)
    out = []
    for v, nom in (("shortwave_radiation", "sw"), ("cloud_cover", "cc")):
        X = cl.pivot_table(index="timestamp", columns="celda25", values=v).reindex(columns=cel)
        Xv = np.nan_to_num(X.values.astype("float32"))
        med = Xv @ W.T
        desv = np.sqrt(np.clip((Xv ** 2) @ W.T - med ** 2, 0, None))
        for arr, suf in ((med, "media"), (desv, "desv")):
            t = pd.DataFrame(arr, index=X.index, columns=cel).stack().rename(f"{nom}_esp_{suf}")
            out.append(t)
    e = pd.concat(out, axis=1).reset_index()
    e.columns = ["timestamp", "celda25"] + list(e.columns[2:])
    return e.astype({c: "float32" for c in e.columns[2:]})


def cargar(satelite=False, nwp=False):
    cols = ["project_id", "timestamp", "fecha", "hora", "doy", "y", "y_cs", "y_cs_cal_train", "y_cs_cal_todo",
            "elevacion", "dia_anomalo"]
    ds = pd.read_parquet(D / "dataset_xm.parquet", columns=cols)
    ds = ds[ds.timestamp >= INI_TRAIN - pd.Timedelta(days=3)].reset_index(drop=True)
    ds["y"] = ds.y.astype("float32")
    pl = pd.read_csv(D / "plantas_xm.csv")
    pl = pl[pl.excluida.fillna("").eq("")]
    cel = pd.read_csv(D / "celdas_clima.csv").set_index("codigo").celda25
    cl = pd.concat(pd.read_parquet(f) for f in sorted((D / "clima").glob("*.parquet")))
    cl[MX.CLIMA] = cl[MX.CLIMA].astype("float32")
    # la radiación de Open-Meteo a la hora T es el promedio de [T-1, T]; la hora t de XM es [t, t+1] → t = T - 1
    cl["timestamp"] = pd.to_datetime(cl.time).dt.tz_localize(TZ, ambiguous="NaT", nonexistent="NaT") - pd.Timedelta(hours=1)
    ds["celda25"] = ds.project_id.map(cel)
    if nwp:
        ds = ds.merge(clima_espacial(cl), on=["celda25", "timestamp"], how="left")
    ds = ds.merge(cl.drop(columns="time"), on=["celda25", "timestamp"], how="left")
    del cl
    if satelite:
        sat = pd.concat(pd.read_parquet(f) for f in sorted((D / "satelite").glob("*.parquet")))
        # imagen que empieza a las HH:40 UTC → hora local (HH-5):40 → cae en la hora t (energía de t a t+1)
        sat["timestamp"] = pd.to_datetime(sat.t_utc).dt.tz_convert(TZ).dt.floor("h")
        sat = sat.rename(columns={"codigo": "project_id"}).drop(columns="t_utc").drop_duplicates(["project_id", "timestamp"])
        sat[["cf5", "cf15", "cf40", "prob15"]] = sat[["cf5", "cf15", "cf40", "prob15"]].astype("float32")
        ds = ds.merge(sat, on=["project_id", "timestamp"], how="left")
        del sat
    if nwp:
        for m in ("ecmwf_ifs025", "gfs_seamless"):
            x = pd.concat(pd.read_parquet(f) for f in sorted((D / "clima_modelos" / m).glob("*.parquet")))
            x["timestamp"] = pd.to_datetime(x.time).dt.tz_localize(TZ, ambiguous="NaT", nonexistent="NaT") - pd.Timedelta(hours=1)
            cols = [c for c in x.columns if c.endswith(m)]
            x[cols] = x[cols].astype("float32")
            ds = ds.merge(x[["celda25", "timestamp"] + cols], on=["celda25", "timestamp"], how="left")
    geo = pl.set_index("codigo")
    sitio = {c: [geo.lat[c] / 15, (geo.lon[c] + 74) / 4, float(str(geo.geometria_cal[c]) == "tracker")] for c in geo.index}
    return ds, pl, sitio


def arreglos(ds, variantes, sitio, techo="y_cs"):
    out = {}
    espacio = any(v in ESPACIO for v in variantes)
    for pid, g in ds.groupby("project_id", sort=False):
        if techo != "y_cs":
            g = g.assign(y_cs=g[techo])
        out[pid] = MX.arreglos_planta(g, variantes | ({"clima_estructura"} if espacio else set()), sitio[pid])
        if espacio:
            MG.agregar_satelite(out[pid], g)
        if "gnn_nwp_estructura" in variantes:
            MG.agregar_nwp(out[pid], g)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", default="A")
    ap.add_argument("--modelos", nargs="+", default=["clima_estructura"])
    ap.add_argument("--semillas", nargs="+", type=int, default=[0])
    ap.add_argument("--referencias", action="store_true")
    ap.add_argument("--epocas", type=int, default=25)
    ap.add_argument("--paciencia", type=int, default=4)
    ap.add_argument("--unidades", type=int, default=64)
    ap.add_argument("--tag", default="", help="sufijo del nombre del modelo, p. ej. _e80")
    a = ap.parse_args()
    R.mkdir(parents=True, exist_ok=True)
    espacio = any(v in ESPACIO for v in a.modelos)
    if espacio:
        global MG
        import modelos_gnn as MG
        MG.instalar()
    ds, pl, sitio = cargar(satelite=espacio, nwp="gnn_nwp_estructura" in a.modelos)
    sole = pl[pl.sole_id.notna()].codigo.tolist()
    resto = [c for c in ds.project_id.unique() if c not in sole]
    variantes = set(a.modelos) | ({"fisica_estructura"} if a.referencias else set())
    if "xgb_clima" in variantes:
        variantes.add("clima_estructura")
    A = arreglos(ds, variantes, sitio)
    if espacio:
        MG.construir_grafo(A, pl.set_index("codigo")[["lat", "lon"]])
        log(f"  grafo: vecinas por planta (mediana) = {np.median([len(x.get('vec', [])) for x in A.values()]):.0f}")
    ds = ds[ds.project_id.isin(sole)].copy()          # solo se necesita para los techos alternativos de Solé
    exp = "xm_sin_sole" if a.exp == "A" else "xm_con_sole"
    entren = resto if a.exp == "A" else resto + sole
    a_tr = [A[c] for c in entren]
    a_so = [A[c] for c in sole]
    a_re = [A[c] for c in resto]
    p_tr = M.pares_de(a_tr, INI_TRAIN, P.FIN_TRAIN)
    p_va = M.pares_de(a_tr, P.INI_VAL, P.FIN_VAL, [0, 9])
    p_so = M.pares_de(a_so, P.INI_TEST, FIN_TEST, EMISION)
    p_so_va = M.pares_de(a_so, P.INI_VAL, P.FIN_VAL, EMISION)
    p_re = M.pares_de(a_re, P.INI_TEST, FIN_TEST, EMISION)
    p_re_va = M.pares_de(a_re, P.INI_VAL, P.FIN_VAL, EMISION)
    log(f"[{exp}] {a.modelos} plantas train={len(a_tr)} pares train={len(p_tr):,} val={len(p_va):,} "
        f"test Solé={len(p_so):,} test resto={len(p_re):,}")

    if a.referencias:
        for nom, arr, pp, pv in (("sole", a_so, p_so, p_so_va), ("resto", a_re, p_re, p_re_va)):
            guardar(persistencia(arr, pp), exp, nom, "persistencia")
            guardar(persistencia(arr, pv), exp, nom + "_val", "persistencia")
            guardar(climatologia(a_tr, p_tr, arr, pp), exp, nom, "climatologia")
            guardar(climatologia(a_tr, p_tr, arr, pv), exp, nom + "_val", "climatologia")
        log("  referencias listas")

    alt = {}
    if a.exp == "A" and any(v.endswith("estructura") for v in a.modelos):
        for techo in ("y_cs_cal_train", "y_cs_cal_todo"):
            B = arreglos(ds[ds.project_id.isin(sole)], variantes, sitio, techo)
            if espacio:
                for c in B:
                    B[c]["vec"] = A[c].get("vec", [])
            alt[techo] = [B[c] for c in sole]

    for s in a.semillas:
        for v in a.modelos:
            t = time.time()
            if v == "xgb_clima":
                mod = MX.entrenar_xgb(a_tr, p_tr, semilla=s)
                pred = lambda arr, pp: MX.predecir_xgb(mod, arr, pp)  # noqa: E731
                info = ""
            else:
                entrenar = MG.entrenar if espacio else MX.entrenar
                mod, hist = entrenar(a_tr, p_tr, p_va, v, semilla=s, epocas=a.epocas, paciencia=a.paciencia,
                                     unidades=a.unidades, respaldo=R / "respaldos" / f"{exp}_{v}{a.tag}_s{s}")
                import json
                (R / "historias").mkdir(exist_ok=True)
                json.dump({k: [float(x) for x in vs] for k, vs in hist.items()},
                          open(R / "historias" / f"{exp}_{v}{a.tag}_s{s}.json", "w"))
                pred = lambda arr, pp: M.predecir(mod, arr, pp, v)  # noqa: E731
                (R / "modelos").mkdir(exist_ok=True)
                mod.save(R / "modelos" / f"{exp}_{v}{a.tag}_s{s}.keras")
                info = f"{len(hist['loss'])} épocas, val={min(hist['val_loss']):.5f}, "
            nom = f"{v}{a.tag}_s{s}"
            guardar(pred(a_so, p_so), exp, "sole", nom)
            guardar(pred(a_so, p_so_va), exp, "sole_val", nom)
            if a.exp == "A":
                guardar(pred(a_re, p_re), exp, "resto", nom)
                guardar(pred(a_re, p_re_va), exp, "resto_val", nom)
                if v.endswith("estructura"):
                    for techo, arr in alt.items():
                        guardar(pred(arr, p_so), exp, f"sole_{techo}", nom)
            log(f"  {exp} {v}{a.tag} s{s}: {info}{time.time()-t:.0f}s")


if __name__ == "__main__":
    main()
