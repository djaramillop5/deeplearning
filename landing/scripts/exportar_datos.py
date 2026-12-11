"""Exporta las cifras de la landing a src/data/generado.json, ya anonimizadas.

Lee los resultados del proyecto (no incluidos en este repositorio) en ../../Proyecto_Final/xm, o en la
ruta de la variable de entorno PROYECTO_XM. Escribe además la lista local de términos prohibidos en
../../anonimato/terminos_prohibidos.txt (fuera del repositorio) para `npm run check`.

Correr: python -X utf8 scripts/exportar_datos.py
"""
import json
import os
import re
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
XM = Path(os.environ.get("PROYECTO_XM", RAIZ.parents[1] / "Proyecto_Final" / "xm"))
R = XM / "resultados"
PRED = R / "pred" / "xm_sin_sole"
sys.path.insert(0, str(XM.parent / "src"))
import protocolo as P  # noqa: E402

SALIDA = RAIZ / "src" / "data" / "generado.json"
IMG = RAIZ / "public" / "img"
ANON = RAIZ.parents[1] / "anonimato" / "terminos_prohibidos.txt"
# Código de la minigranja de la semana de ejemplo (la misma de x05_abanico.png); vive fuera del repo.
PLANTA_EJEMPLO = RAIZ.parents[1] / "anonimato" / "planta_ejemplo.txt"
CLAVE = ["project_id", "timestamp", "hora_emision", "h"]
FINAL = "gnn_nwp_estructura_e80"

# Día del mapa de pronóstico (salida impresa por mapa_xm.py al generar x07_mapa_pronostico.png)
DIA_MAPA = {"fecha": "2026-09-26", "dentro": 215, "total": 235}

ESCALERA = [
    ("xm_sin_sole", "persistencia", "Persistencia"),
    ("xm_sin_sole", "climatologia", "Climatología"),
    ("principal_temporal", "fisica_estructura", "Referencia: entrenada con cada planta"),
    ("xm_sin_sole", "fisica_estructura_e80", "Historia + física"),
    ("xm_sin_sole", "clima_estructura_e80", "+ clima"),
    ("xm_sin_sole", "sat_estructura_e80", "+ satélite"),
    ("xm_sin_sole", "gnn_estructura_e80", "+ grafos"),
    ("xm_sin_sole", FINAL, "Modelo final"),
]
REGIONES = {"todas": "Todas", "Andina": "Andina", "Caribe": "Caribe", "Pacifica-Valle": "Pacífico y Valle",
            "Orinoquia": "Orinoquía", "Pacifico-Valle": "Pacífico y Valle"}
DEPTOS = {"ATLANTICO": "Atlántico", "BOLIVAR": "Bolívar", "CAUCA": "Cauca", "CESAR": "Cesar", "CORDOBA": "Córdoba",
          "LA GUAJIRA": "La Guajira", "META": "Meta", "NORTE DE SANTANDER": "Norte de Santander",
          "SANTANDER": "Santander", "SUCRE": "Sucre"}


def una(s, exp, mod, tarea, calib="original"):
    """Fila del ensamble si existe; si no, la de la semilla 0 (igual que figuras_xm.py)."""
    x = s[(s.experimento == exp) & (s.modelo == mod) & (s.tarea == tarea) & (s.calibracion == calib)]
    e = x[x.semilla == "ensamble"]
    return (e if len(e) else x[x.semilla == "s0"]).iloc[0]


def ensamble(partes):
    b = partes[0].set_index(CLAVE)
    for c in ("p10", "p50", "p90"):
        b[c] = np.mean([p.set_index(CLAVE)[c].reindex(b.index).values for p in partes], 0)
    return b.reset_index()


def escalera(s):
    return [{"modelo": lab, "dia": una(s, e, m, "dia_siguiente").MAE_pct_kwp,
             "intradia": una(s, e, m, "intradia").MAE_pct_kwp} for e, m, lab in ESCALERA]


def cobertura(s):
    return {"antes": una(s, "xm_sin_sole", FINAL, "dia_siguiente").cobertura_80,
            "despues": una(s, "xm_sin_sole", FINAL, "dia_siguiente", "conforme_adaptativa").cobertura_80,
            "sin_fisica": una(s, "xm_sin_sole", "clima_sin_fisica_e80", "dia_siguiente").cobertura_80,
            "con_fisica": una(s, "xm_sin_sole", "clima_estructura_e80", "dia_siguiente").cobertura_80}


def controles(s):
    def v(exp, mod):
        return una(s, exp, mod, "dia_siguiente").MAE_pct_kwp
    return [
        {"clave": "fisica", "texto": "Física en la estructura de la red", "con": v("xm_sin_sole", "clima_estructura_e80"),
         "sin": v("xm_sin_sole", "clima_sin_fisica_e80"), "etiquetaCon": "Con física", "etiquetaSin": "Sin física"},
        {"clave": "xgboost", "texto": "Red LSTM frente a XGBoost con las mismas entradas",
         "con": v("xm_sin_sole", "clima_estructura_e80"), "sin": v("xm_sin_sole", "xgb_clima"),
         "etiquetaCon": "LSTM", "etiquetaSin": "XGBoost"},
        {"clave": "datos_sole", "texto": "Entrenar también con las minigranjas de Solé",
         "con": v("xm_con_sole", FINAL), "sin": v("xm_sin_sole", FINAL),
         "etiquetaCon": "Con minigranjas", "etiquetaSin": "Sin minigranjas"},
    ]


def escalas(e):
    f = e[(e.experimento == "xm_sin_sole") & (e.modelo == FINAL)].iloc[0]
    filas = [("planta_hora_sol", "Una planta, cada hora", "horas de sol", f.planta_hora_sol),
             ("planta_hora_24h", "Una planta, cada hora", "24 horas", f.planta_hora_24h),
             ("proxima_hora", "Una planta, la próxima hora", "horas de sol", f.proxima_hora_sol),
             ("planta_dia", "Una planta, energía del día", "día", f.planta_dia_wape),
             ("planta_semana", "Una planta, energía de la semana", "semana", f.planta_semana_wape),
             ("portafolio_hora_sol", "Portafolio, cada hora", "horas de sol", f.portafolio_hora_sol),
             ("portafolio_hora_24h", "Portafolio, cada hora", "24 horas", f.portafolio_hora_24h),
             ("portafolio_dia", "Portafolio, energía del día", "día", f.portafolio_dia_wape)]
    return [{"clave": k, "escala": t, "convencion": c, "valor": v} for k, t, c, v in filas]


def regiones(r):
    out = []
    for reg in ("todas", "Andina", "Caribe", "Pacifica-Valle", "Orinoquia"):
        def fila(mod):
            x = r[(r.tarea == "dia_siguiente") & (r.modelo == mod) & (r.region == reg)]
            return x.iloc[0]
        m, c = fila(FINAL), fila("climatologia")
        out.append({"region": REGIONES[reg], "plantas": int(m.plantas), "modelo": m.MAE_pct_kwp,
                    "clim": c.MAE_pct_kwp, "cobertura": m.cobertura_80})
    return out


def techo(f):
    nombres = {"y_cs": "Diseño (PVsyst)", "y_cs_cal_train": "Calibrado con entrenamiento", "y_cs_cal_todo": "Toda la historia"}
    x = f[f.modelo == "clima_estructura"]
    out = []
    for t, nom in nombres.items():
        d = x[(x.techo == t) & (x.tarea == "dia_siguiente")].iloc[0]
        i = x[(x.techo == t) & (x.tarea == "intradia")].iloc[0]
        out.append({"techo": nom, "dia": d.MAE_pct_kwp, "intradia": i.MAE_pct_kwp, "cobertura": d.cobertura_80})
    return out


def departamentos(m):
    g = m[m.gaia == True]  # noqa: E712
    t = g.groupby("depto").agg(plantas=("project_id", "size"), horaSol=("hora_sol", "median"),
                               hora24=("hora_24h", "median"), semana=("semana", "median")).reset_index()
    t["depto"] = t.depto.map(DEPTOS)
    assert t.depto.notna().all(), "departamento sin nombre con tildes"
    filas = t.sort_values("horaSol").to_dict("records")
    resumen = {"plantas": int(len(g)), "bajo10_24h": int((g.hora_24h < 10).sum()), "bajo10_semana": int((g.semana < 10).sum())}
    return [{**f, "plantas": int(f["plantas"])} for f in filas], resumen


def mensual(mm):
    s = mm[(mm.grupo == "sole")].set_index(["lead", "escenario"])
    out = [{"clave": f"{esc}_{lead}", "planta": s.loc[(lead, esc)].modelo_mediana,
            "portafolio": s.loc[(lead, esc)].portafolio_mediana} for esc in ("existente", "nueva") for lead in (0, 1)]
    ref = s.loc[(0, "existente")]
    out += [{"clave": "pvsyst", "planta": ref.ref_diseno_mediana, "portafolio": None},
            {"clave": "clim_region", "planta": ref.ref_clim_region_mediana, "portafolio": None}]
    cob = mm[mm.grupo == "sole"].cobertura_80
    return out, {"coberturaMin": cob.min(), "coberturaMax": cob.max()}


def mapa_regiones(mp):
    g = mp.groupby("region").agg(dia=("error_dia", "median"), mes=("error_mes", "median")).reset_index()
    g["region"] = g.region.map(REGIONES)
    return g.sort_values("dia").to_dict("records")


def verdad():
    ds = pd.read_parquet(XM / "datos" / "dataset_xm.parquet",
                         columns=["project_id", "timestamp", "fecha", "y", "y_cs", "dia_anomalo"])
    return ds[ds.timestamp >= P.INI_VAL]


def leer(conj, mod):
    return [pd.read_parquet(f) for f in sorted(PRED.glob(f"{conj}__{mod}_s*.parquet"))]


def horizonte(ds):
    mods = {"clima": "clima_estructura_e80", "satelite": "sat_estructura_e80", "grafos": "gnn_estructura_e80", "final": FINAL}
    filas = {}
    for k, mod in mods.items():
        b = ensamble(leer("sole", mod))[CLAVE + ["p50"]].merge(ds, on=["project_id", "timestamp"])
        b = b[b.hora_emision.between(6, 15) & (b.h <= 6) & ~b.dia_anomalo & b.y.notna() & (b.y_cs > 0.005)]
        err = b.assign(e=(b.p50 - b.y).abs() * 100).groupby("h").e.mean()
        for h, v in err.items():
            filas.setdefault(int(h), {"h": int(h)})[k] = float(v)
    return [filas[h] for h in sorted(filas)]


def semana(ds):
    """Una semana de octubre de una minigranja nunca vista: ensamble calibrado, día siguiente."""
    def prep(partes):
        p = ensamble(partes)
        p = p[p.hora_emision == 0][CLAVE + ["p10", "p50", "p90"]]
        return p.merge(ds, on=["project_id", "timestamp"], how="inner")
    pred, val = prep(leer("sole", FINAL)), prep(leer("sole_val", FINAL))
    cal = P.recalibrar_adaptativo(val, pred)
    g = cal[(cal.project_id == PLANTA_EJEMPLO.read_text(encoding="utf-8").strip()) & (cal.timestamp >= "2026-10-05") & (cal.timestamp < "2026-10-12")]
    g = g.sort_values("timestamp")
    return [{"t": t.strftime("%Y-%m-%dT%H:00"), "p10": round(float(a), 4), "p50": round(float(b), 4),
             "p90": round(float(c), 4), "real": None if pd.isna(y) else round(float(y), 4)}
            for t, a, b, c, y in zip(g.timestamp.dt.tz_localize(None), g.p10, g.p50, g.p90, g.y)]


def terminos_prohibidos(m):
    dis = pd.read_csv(XM / "datos" / "diseno_sole.csv")
    nombres = set()
    for inf in dis.informe.dropna():
        n = re.sub(r"\.pdf$", "", inf, flags=re.I)
        n = re.sub(r"_V\d+$|\(\d+\)", "", n).replace("_", " ")
        nombres.add(re.sub(r"\s+", " ", n).strip())
    g = m[m.gaia == True]  # noqa: E712
    for nom in g.nombre.dropna():
        nombres.add(nom.strip())
        partes = re.split(r"\s+-\s+", nom)
        if len(partes) > 1:
            nombres.add(partes[-1].strip())
    nombres |= set(g.project_id)
    nombres |= {str(x) for x in dis.project_id}
    # Los números de project_id (1, 7, 22…) chocarían con cualquier cifra: solo códigos y nombres.
    return sorted(n for n in nombres if not n.isdigit() and len(n) >= 4)


def sin_nan(x):
    """NaN e infinitos pasan a null: el JSON debe ser válido y la página trata null como «—»."""
    if isinstance(x, dict):
        return {k: sin_nan(v) for k, v in x.items()}
    if isinstance(x, list):
        return [sin_nan(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return float(x) if np.isfinite(x) else None
    if isinstance(x, np.integer):
        return int(x)
    return x


def main():
    s = pd.read_csv(R / "metricas_sole.csv")
    m = pd.read_csv(R / "metricas_por_planta_final.csv")
    mp = pd.read_csv(R / "mapa_por_planta.csv")
    deptos, resumen = departamentos(m)
    mens, mens_cob = mensual(pd.read_csv(R / "mensual" / "metricas_mensuales.csv"))
    ds = verdad()
    datos = {
        "escalera": escalera(s),
        "cobertura": cobertura(s),
        "controles": controles(s),
        "escalas": escalas(pd.read_csv(R / "metricas_escalas.csv")),
        "regiones": regiones(pd.read_csv(R / "metricas_resto.csv")),
        "techo": techo(pd.read_csv(R / "fuga_techo.csv")),
        "departamentos": deptos,
        "resumenGaia": resumen,
        "mensual": mens,
        "mensualCobertura": mens_cob,
        "mapaRegiones": mapa_regiones(mp),
        "diaMapa": DIA_MAPA,
        "horizonte": horizonte(ds),
        "semana": semana(ds),
    }
    SALIDA.write_text(json.dumps(sin_nan(datos), ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8")
    IMG.mkdir(parents=True, exist_ok=True)
    # Mapas de la versión pública: generados con MAPA_ANONIMO=1 MAPA_SALIDA=<xm>/figuras_publicas python mapa_xm.py
    shutil.copy(XM / "figuras_publicas" / "x06_mapa_calidad.png", IMG / "mapa_calidad.png")
    shutil.copy(XM / "figuras_publicas" / "x07_mapa_pronostico.png", IMG / "mapa_dia.png")
    ANON.parent.mkdir(exist_ok=True)
    ANON.write_text("\n".join(terminos_prohibidos(m)) + "\n", encoding="utf-8")
    print("escrito", SALIDA, "y", ANON)


if __name__ == "__main__":
    main()
