"""Corre los escenarios del protocolo y guarda predicciones en resultados/pred/<escenario>/.

Uso:
  python experimentos.py --escenarios temporal --modelos referencias xgb sin_fisica fisica_entrada fisica_estructura --semillas 0 1 2
  python experimentos.py --pocos-datos            # ajuste fino con 0/7/30/90 días en regiones fuera
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np
import pandas as pd

import os

HILOS = int(os.environ.get("HILOS", "0"))
if HILOS:
    import tensorflow as tf
    tf.config.threading.set_intra_op_parallelism_threads(HILOS)
    tf.config.threading.set_inter_op_parallelism_threads(2)

import modelos as M
import protocolo as P

HORAS_EMISION_TEST = [0] + list(range(6, 16))     # 00:00 (día siguiente) y 06:00-15:00 (intradía)
HORAS_EMISION_VAL = [0] + list(range(6, 16))
DIAS_POCOS = [0, 7, 30, 90]


def preparar():
    df, pl = P.cargar()
    ids = pl.project_id.tolist()
    arrs = [M.arreglos_planta(df[df.project_id == pid]) for pid in ids]
    fin_datos = df.timestamp.max()
    return df, pl, ids, arrs, fin_datos


def sub(arrs, ids, plantas):
    keep = [ids.index(p) for p in plantas]
    return [arrs[i] for i in keep]


def persistencia(arrs, pares) -> pd.DataFrame:
    q = np.zeros((len(pares), M.H, 3), "float32")
    for n, (p, t0) in enumerate(pares):
        a = arrs[p]
        k = a["hist"]["fisica"][:, 1]
        t = t0 + np.arange(M.H)
        src = np.where(t - 24 < t0, t - 24, t - 48)
        q[n, :, 1] = k[src] * a["ycs"][t]
    return M.tabla_larga(arrs, pares, q)


def climatologia(arrs_tr, pares_tr, arrs, pares) -> pd.DataFrame:
    """Cuantiles de k por (hora, mes) en train × física de la hora objetivo."""
    k_all, hora_all, mes_all = [], [], []
    for a in arrs_tr:
        ts = pd.DatetimeIndex(a["ts"])
        m = (a["w"] > 0) & (a["ycs"] > P.UMBRAL_SOL) & (ts <= P.FIN_TRAIN)
        k_all.append(a["hist"]["fisica"][m, 1]); hora_all.append(a["hora"][m]); mes_all.append(ts.month[m])
    t = pd.DataFrame({"k": np.concatenate(k_all), "hora": np.concatenate(hora_all), "mes": np.concatenate(mes_all)})
    tab = t.groupby(["hora", "mes"]).k.quantile(list(P.CUANTILES)).unstack()
    q = np.zeros((len(pares), M.H, 3), "float32")
    for n, (p, t0) in enumerate(pares):
        a = arrs[p]
        tt = t0 + np.arange(M.H)
        ts = pd.DatetimeIndex(a["ts"][tt])
        idx = pd.MultiIndex.from_arrays([a["hora"][tt], ts.month])
        kq = tab.reindex(idx).fillna(0).values
        q[n] = kq * a["ycs"][tt, None]
    return M.tabla_larga(arrs, pares, q)


def guardar(df: pd.DataFrame, esc: str, nombre: str, conjunto: str):
    ruta = P.RES / "pred" / esc
    ruta.mkdir(parents=True, exist_ok=True)
    df.to_parquet(ruta / f"{conjunto}__{nombre}.parquet", index=False)


def correr_escenario(esc, ids, arrs, fin_datos, modelos, semillas, log):
    a_tr = sub(arrs, ids, esc["train"])
    a_te = sub(arrs, ids, esc["test"])
    p_tr = M.pares_de(a_tr, pd.Timestamp("2000-01-01", tz="America/Bogota"), P.FIN_TRAIN)
    p_va = M.pares_de(a_tr, P.INI_VAL, P.FIN_VAL, HORAS_EMISION_VAL)
    p_va_es = M.pares_de(a_tr, P.INI_VAL, P.FIN_VAL, [0, 9])          # para parada temprana (más liviano)
    p_te = M.pares_de(a_te, P.INI_TEST, fin_datos, HORAS_EMISION_TEST)
    log(f"[{esc['nombre']}] pares train={len(p_tr):,} val={len(p_va):,} test={len(p_te):,}")

    if "referencias" in modelos:
        guardar(persistencia(a_te, p_te), esc["nombre"], "persistencia", "test")
        guardar(persistencia(a_tr, p_va), esc["nombre"], "persistencia", "val")
        rng = np.random.default_rng(0)
        p_tr_s = p_tr[rng.choice(len(p_tr), min(len(p_tr), 20000), replace=False)]
        guardar(persistencia(a_tr, p_tr_s), esc["nombre"], "persistencia", "train")
        guardar(climatologia(a_tr, p_tr, a_te, p_te), esc["nombre"], "climatologia", "test")
        guardar(climatologia(a_tr, p_tr, a_tr, p_va), esc["nombre"], "climatologia", "val")

    for s in semillas:
        if "xgb" in modelos:
            t = time.time()
            mod = M.entrenar_xgb(a_tr, p_tr, semilla=s)
            guardar(M.predecir_xgb(mod, a_te, p_te), esc["nombre"], f"xgb_s{s}", "test")
            guardar(M.predecir_xgb(mod, a_tr, p_va), esc["nombre"], f"xgb_s{s}", "val")
            log(f"  xgb s{s}: {time.time()-t:.0f}s")
        for arq in ("lstm", "transformer"):
            for v in M.VARIANTES:
                nombre = v if arq == "lstm" else f"transformer_{v}"
                if nombre not in modelos:
                    continue
                t = time.time()
                mod, hist = M.entrenar(a_tr, p_tr, p_va_es, v, semilla=s, arquitectura=arq)
                guardar(M.predecir(mod, a_te, p_te, v), esc["nombre"], f"{nombre}_s{s}", "test")
                guardar(M.predecir(mod, a_tr, p_va, v), esc["nombre"], f"{nombre}_s{s}", "val")
                ruta = P.RES / "modelos" / esc["nombre"]
                ruta.mkdir(parents=True, exist_ok=True)
                mod.save(ruta / f"{nombre}_s{s}.keras")
                json.dump({k: [float(x) for x in vals] for k, vals in hist.items()},
                          open(ruta / f"{nombre}_s{s}_historia.json", "w"))
                log(f"  {nombre} s{s}: {len(hist['loss'])} épocas, val={min(hist.get('val_loss', [np.nan])):.5f}, {time.time()-t:.0f}s")


def pocos_datos(ids, arrs, fin_datos, pl, semillas, log, variantes=("sin_fisica", "fisica_estructura"), regiones=None):
    """Para cada planta de una región dejada fuera: ajuste fino del modelo global con N días previos a la prueba,
    frente a una red igual entrenada desde cero solo con esos N días (lo que haría un modelo por planta)."""
    import keras
    for esc in [e for e in P.escenarios(pl) if e["tipo"] == "region_fuera"
                and (not regiones or any(r in e["nombre"] for r in regiones))]:
        for pid in esc["test"]:
            a = sub(arrs, ids, [pid])
            p_te = M.pares_de(a, P.INI_TEST, fin_datos, HORAS_EMISION_TEST)
            for v in variantes:
                for s in semillas:
                    base = P.RES / "modelos" / esc["nombre"] / f"{v}_s{s}.keras"
                    if not base.exists():
                        log(f"  falta {base.name}; corre primero el escenario {esc['nombre']}")
                        continue
                    for n in DIAS_POCOS:
                        ini = P.INI_TEST - pd.Timedelta(days=n)
                        p_ft = M.pares_de(a, ini, P.INI_TEST - pd.Timedelta(hours=1)) if n else np.zeros((0, 2), int)
                        if n and len(p_ft) < 24:
                            continue
                        dias_reales = int(np.ceil(len(p_ft) / 24)) if n else 0
                        etiqueta = f"pid{pid}_n{n}"
                        glob = keras.models.load_model(base, custom_objects={"perdida_cuantiles": M.perdida_cuantiles}, safe_mode=False)
                        if n:
                            glob, _ = M.entrenar(a, p_ft, np.zeros((0, 2), int), v, semilla=s, epocas=10,
                                                 pasos=30, lr=3e-4, paciencia=3, modelo=glob, tam=256)
                        pr = M.predecir(glob, a, p_te, v); pr["dias_ajuste"] = dias_reales
                        guardar(pr, "pocos_datos", f"global_{v}_{etiqueta}_s{s}", "test")
                        if n:
                            loc, _ = M.entrenar(a, p_ft, np.zeros((0, 2), int), v, semilla=s, epocas=40,
                                                pasos=30, paciencia=5, tam=256)
                            pr = M.predecir(loc, a, p_te, v); pr["dias_ajuste"] = dias_reales
                            guardar(pr, "pocos_datos", f"local_{v}_{etiqueta}_s{s}", "test")
                        log(f"  pocos datos {pid} {v} n={n} ({dias_reales} d) s{s} listo")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--escenarios", nargs="*", default=None)
    ap.add_argument("--modelos", nargs="*", default=["referencias", "xgb", *M.VARIANTES])
    ap.add_argument("--semillas", nargs="*", type=int, default=[0, 1, 2])
    ap.add_argument("--pocos-datos", action="store_true")
    ap.add_argument("--regiones", nargs="*", default=None)
    args = ap.parse_args()

    P.RES.mkdir(exist_ok=True)
    logf = open(P.RES / "log_experimentos.txt", "a", encoding="utf-8")

    def log(msg):
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        print(line, flush=True)
        logf.write(line + "\n"); logf.flush()

    df, pl, ids, arrs, fin_datos = preparar()
    if args.pocos_datos:
        pocos_datos(ids, arrs, fin_datos, pl, args.semillas, log, regiones=args.regiones)
        return
    for esc in P.escenarios(pl):
        if args.escenarios and not any(esc["nombre"].startswith(e) for e in args.escenarios):
            continue
        correr_escenario(esc, ids, arrs, fin_datos, args.modelos, args.semillas, log)


if __name__ == "__main__":
    main()
