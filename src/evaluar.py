"""Evalúa todas las predicciones guardadas con el protocolo común.

Salidas en resultados/:
  metricas_detalle.csv   una fila por (tipo de escenario, tarea, modelo, semilla, calibración)
  metricas_resumen.csv   media ± desviación entre semillas
  pocos_datos.csv        curva de pocos datos (global ajustado vs local desde cero)
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

import protocolo as P

CLAVE = ["project_id", "timestamp", "hora_emision", "h"]


def tarea(df: pd.DataFrame, nombre: str) -> pd.DataFrame:
    if nombre == "dia_siguiente":
        return df[df.hora_emision == 0]
    return df[(df.hora_emision.between(6, 15)) & (df.h <= 6)]


def leer(esc_dir, conjunto, nombre):
    r = esc_dir / f"{conjunto}__{nombre}.parquet"
    return pd.read_parquet(r) if r.exists() else None


def evaluar_tipo(tipo: str, dirs: list) -> list[dict]:
    """Une los pliegues de un tipo de escenario y evalúa cada modelo/semilla."""
    nombres = sorted({re.sub(r"^(test|val|train)__", "", f.stem) for d in dirs for f in d.glob("test__*.parquet")})
    filas = []
    for t in ("dia_siguiente", "intradia"):
        ref = pd.concat([tarea(leer(d, "test", "persistencia"), t) for d in dirs]).set_index(CLAVE)
        for nom in nombres:
            partes = [leer(d, "test", nom) for d in dirs]
            if any(p is None for p in partes):
                continue
            pred = pd.concat([tarea(p, t) for p in partes])
            if not {"p10", "p90"} <= set(pred.columns):
                continue
            pred = pred.set_index(CLAVE)
            if nom == "persistencia":
                # intervalos de la persistencia: cuantiles del error relativo en train de cada pliegue
                pr = []
                for d in dirs:
                    tr = leer(d, "train", "persistencia")
                    te = tarea(leer(d, "test", "persistencia"), t)
                    pr.append(P.intervalos_por_error_relativo(tr, te))
                pred = pd.concat(pr).set_index(CLAVE)
            m = re.match(r"(.+)_s(\d+)$", nom)
            modelo, semilla = (m.group(1), int(m.group(2))) if m else (nom, 0)
            base = {"tipo": tipo, "tarea": t, "modelo": modelo, "semilla": semilla}
            filas.append({**base, "calibracion": "original", **P.metricas(pred.reset_index(), ref.reindex(pred.index).reset_index())})
            # recalibración conforme con la validación de las plantas de entrenamiento
            vals = [leer(d, "val", nom) for d in dirs]
            if all(v is not None for v in vals) and nom != "persistencia":
                pr = []
                for d, v in zip(dirs, vals):
                    te = tarea(leer(d, "test", nom), t)
                    pr.append(P.recalibrar_conforme(tarea(v, t), te))
                pc = pd.concat(pr).set_index(CLAVE)
                filas.append({**base, "calibracion": "conforme", **P.metricas(pc.reset_index(), ref.reindex(pc.index).reset_index())})
                pr = []
                for d, v in zip(dirs, vals):
                    te = tarea(leer(d, "test", nom), t)
                    pr.append(P.recalibrar_adaptativo(tarea(v, t), te))
                pa = pd.concat(pr).set_index(CLAVE)
                filas.append({**base, "calibracion": "conforme_adaptativa",
                              **P.metricas(pa.reset_index(), ref.reindex(pa.index).reset_index())})
    return filas


def por_planta(tipo, dirs, modelos=("persistencia", "climatologia", "xgb_s0", "sin_fisica_s0", "fisica_estructura_s0")):
    filas = []
    for nom in modelos:
        partes = [leer(d, "test", nom) for d in dirs]
        if any(p is None for p in partes):
            continue
        pred = tarea(pd.concat(partes), "dia_siguiente")
        if "p10" not in pred:
            pred["p10"] = pred["p90"] = pred["p50"]
        for pid, g in pred.groupby("project_id"):
            filas.append({"tipo": tipo, "modelo": nom, "project_id": pid, **P.metricas(g.reset_index(drop=True))})
    return filas


def main():
    base = P.RES / "pred"
    grupos = {"temporal": ["temporal"], "planta_fuera": [], "region_fuera": []}
    for d in sorted(base.iterdir()):
        if d.name.startswith("planta_fuera"):
            grupos["planta_fuera"].append(d.name)
        elif d.name.startswith("region_fuera"):
            grupos["region_fuera"].append(d.name)
            grupos[d.name] = [d.name]          # también cada región por separado
    filas, plantas = [], []
    for tipo, nombres in grupos.items():
        dirs = [base / n for n in nombres if (base / n).exists()]
        if not dirs:
            continue
        filas += evaluar_tipo(tipo, dirs)
        if tipo in ("temporal", "planta_fuera", "region_fuera"):
            plantas += por_planta(tipo, dirs)
    det = pd.DataFrame(filas)
    det.to_csv(P.RES / "metricas_detalle.csv", index=False)
    pd.DataFrame(plantas).to_csv(P.RES / "metricas_por_planta.csv", index=False)
    num = [c for c in det.columns if c not in ("tipo", "tarea", "modelo", "semilla", "calibracion")]
    res = det.groupby(["tipo", "tarea", "calibracion", "modelo"])[num].agg(["mean", "std"])
    res.columns = [f"{a}_{b}" for a, b in res.columns]
    res["n_semillas"] = det.groupby(["tipo", "tarea", "calibracion", "modelo"]).semilla.nunique()
    res.reset_index().to_csv(P.RES / "metricas_resumen.csv", index=False)

    pd_dir = base / "pocos_datos"
    if pd_dir.exists():
        filas = []
        for f in pd_dir.glob("test__*.parquet"):
            m = re.match(r"test__(global|local)_(.+)_pid(\d+)_n(\d+)_s(\d+)", f.stem)
            if not m:
                continue
            pr = pd.read_parquet(f)
            mt = P.metricas(tarea(pr, "dia_siguiente"))
            filas.append({"enfoque": m.group(1), "variante": m.group(2), "project_id": int(m.group(3)),
                          "n_dias": int(m.group(4)), "dias_reales": int(pr.dias_ajuste.iloc[0]), "semilla": int(m.group(5)), **mt})
        pdd = pd.DataFrame(filas)
        pdd["historia_completa"] = (pdd.n_dias == 0) | (pdd.dias_reales >= pdd.n_dias)
        pdd.to_csv(P.RES / "pocos_datos.csv", index=False)
    print("Evaluación lista:", len(det), "filas")


if __name__ == "__main__":
    main()
