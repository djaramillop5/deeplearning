"""Prepara el dataset común del proyecto.

Entradas (solo lectura):
  - Energía horaria exportada de 29 minigranjas (GAIA, kWh)      -> fase2/energia/energia_horaria_todos.parquet
  - kWp y días de falla probables (real < 30 % PVsyst P50)        -> fase2/comparacion/
  - Coordenadas e inversores (consulta de solo lectura a la base interna de Solé) -> datos/plantas_base.csv

Salidas:
  - datos/plantas.csv          metadatos por planta (región, sitio, kWp, estación)
  - datos/dataset_horario.parquet  una fila por planta y hora, con la física de cielo despejado
  - resultados/convencion_intervalo.json  evidencia de la convención del timestamp

Supuestos físicos (a confirmar con ingeniería):
  tracker de un eje horizontal, eje norte-sur, ±60°, backtracking, GCR 0,4, albedo 0,2.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pvlib

RAIZ = Path(__file__).resolve().parents[1]
import os
FUENTE = Path(os.environ.get("DATOS_SOLE", "datos_privados_sole"))  # carpeta con los datos privados de Solé (no incluidos)
TZ = "America/Bogota"

TRACKER = dict(axis_tilt=0.0, axis_azimuth=0.0, max_angle=60.0, backtrack=True, gcr=0.4)
ALBEDO = 0.2
RESOLUCION_MIN = 5          # resolución de la integración física dentro de cada hora
UMBRAL_POA_SOL_PLENO = 400  # W/m2: hora "de pleno sol" para detectar paradas
FRACCION_PARADA = 0.01      # energía < 1 % del techo físico en pleno sol = planta detenida
RADIO_SITIO_KM = 3.0        # plantas a menos de esta distancia comparten sitio (mismo clima)


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi, dl = p2 - p1, np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


def asignar_sitios(pl: pd.DataFrame) -> pd.Series:
    """Agrupa por enlace simple: dos plantas a menos de RADIO_SITIO_KM quedan en el mismo sitio."""
    ids = pl.project_id.tolist()
    padre = {i: i for i in ids}

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    for a in range(len(pl)):
        for b in range(a + 1, len(pl)):
            ra, rb = pl.iloc[a], pl.iloc[b]
            if haversine_km(ra.lat, ra.lon, rb.lat, rb.lon) < RADIO_SITIO_KM:
                padre[raiz(rb.project_id)] = raiz(ra.project_id)
    grupos = {i: raiz(i) for i in ids}
    orden = {g: k for k, g in enumerate(sorted(set(grupos.values())))}
    return pl.project_id.map(lambda i: f"S{orden[grupos[i]]:02d}")


def fisica_cielo_despejado(lat: float, lon: float, horas: pd.DatetimeIndex) -> pd.DataFrame:
    """POA de cielo despejado para un tracker de un eje, promediada en dos convenciones de intervalo.

    Devuelve, para cada hora etiquetada t:
      poa_cs_ini: media en [t, t+1h)  (timestamp = inicio del intervalo)
      poa_cs_fin: media en [t-1h, t)  (timestamp = fin del intervalo)
      ghi_cs_ini / ghi_cs_fin, elevacion_ini (elevación solar en el centro de [t, t+1h))
    """
    ini = horas.min() - pd.Timedelta(hours=1)
    fin = horas.max() + pd.Timedelta(hours=2)
    t = pd.date_range(ini, fin, freq=f"{RESOLUCION_MIN}min", tz=TZ, inclusive="left")
    loc = pvlib.location.Location(lat, lon, tz=TZ, altitude=pvlib.location.lookup_altitude(lat, lon))
    sol = loc.get_solarposition(t)
    cs = loc.get_clearsky(t, model="ineichen")
    trk = pvlib.tracking.singleaxis(sol.apparent_zenith, sol.azimuth, **TRACKER)
    tilt = trk.surface_tilt.fillna(0.0)
    azim = trk.surface_azimuth.fillna(90.0)
    poa = pvlib.irradiance.get_total_irradiance(
        tilt, azim, sol.apparent_zenith, sol.azimuth,
        cs.dni, cs.ghi, cs.dhi, dni_extra=pvlib.irradiance.get_extra_radiation(t),
        albedo=ALBEDO, model="haydavies",
    ).poa_global.clip(lower=0).fillna(0.0)
    m = pd.DataFrame({"poa": poa, "ghi": cs.ghi.clip(lower=0), "elev": sol.apparent_elevation}, index=t)
    # promedio por hora con etiqueta de inicio: [t, t+1h)
    h_ini = m.resample("1h", label="left", closed="left").mean()
    out = pd.DataFrame(index=horas)
    out["poa_cs_ini"] = h_ini.poa.reindex(horas).values
    out["ghi_cs_ini"] = h_ini.ghi.reindex(horas).values
    out["elevacion_ini"] = h_ini.elev.reindex(horas).values
    # etiqueta de fin: el valor de [t-1h, t) es el de inicio en t-1h
    out["poa_cs_fin"] = h_ini.poa.reindex(horas - pd.Timedelta(hours=1)).values
    out["ghi_cs_fin"] = h_ini.ghi.reindex(horas - pd.Timedelta(hours=1)).values
    return out


def main():
    (RAIZ / "datos").mkdir(exist_ok=True)
    (RAIZ / "resultados").mkdir(exist_ok=True)

    energia = pd.read_parquet(FUENTE / "fase2/energia/energia_horaria_todos.parquet")
    energia = energia[["project_id", "timestamp", "exported_energy_kwh"]].rename(
        columns={"exported_energy_kwh": "energia_kwh"})
    resumen = pd.read_csv(FUENTE / "fase2/comparacion/resumen_proyectos.csv")[["project_id", "kwp"]]

    plantas = pd.read_csv(RAIZ / "datos/plantas_base.csv").merge(resumen, on="project_id", how="left")
    assert plantas.kwp.notna().all(), "Falta kWp de alguna planta"
    clima = pd.read_parquet(FUENTE / "data/weather/consolidated/all_projects_weather.parquet",
                            columns=["project_id"])
    plantas["tiene_estacion"] = plantas.project_id.isin(clima.project_id.unique())
    plantas["region"] = plantas.departamento
    plantas["sitio"] = asignar_sitios(plantas)

    filas = []
    evidencia = {}
    for _, p in plantas.iterrows():
        e = energia[energia.project_id == p.project_id].set_index("timestamp").sort_index()
        horas = pd.date_range(e.index.min(), e.index.max(), freq="1h", tz=TZ)
        e = e.reindex(horas)
        f = fisica_cielo_despejado(p.lat, p.lon, horas)
        d = pd.concat([e[["energia_kwh"]], f], axis=1)
        d["project_id"] = p.project_id
        # Evidencia de convención: en el 10 % de días más despejados, ¿qué curva se parece más?
        d["y"] = d.energia_kwh / p.kwp
        dia = d.index.date
        ratio = d.groupby(dia).y.sum() / (d.groupby(dia).poa_cs_ini.sum() / 1000)
        despejados = ratio[ratio >= ratio.quantile(0.9)].index
        sel = pd.Index(dia).isin(despejados) & d.y.notna()
        evidencia[int(p.project_id)] = {
            "corr_inicio": float(np.corrcoef(d.y[sel], d.poa_cs_ini[sel])[0, 1]),
            "corr_fin": float(np.corrcoef(d.y[sel], d.poa_cs_fin[sel])[0, 1]),
        }
        filas.append(d.reset_index(names="timestamp"))

    df = pd.concat(filas, ignore_index=True)
    c_ini = np.mean([v["corr_inicio"] for v in evidencia.values()])
    c_fin = np.mean([v["corr_fin"] for v in evidencia.values()])
    convencion = "inicio" if c_ini >= c_fin else "fin"
    json.dump({"convencion_elegida": convencion, "corr_media_inicio": c_ini, "corr_media_fin": c_fin,
               "por_planta": evidencia}, open(RAIZ / "resultados/convencion_intervalo.json", "w"), indent=2)
    suf = "ini" if convencion == "inicio" else "fin"
    df["poa_cs"] = df[f"poa_cs_{suf}"]
    df["ghi_cs"] = df[f"ghi_cs_{suf}"]
    df = df.drop(columns=[c for c in df.columns if c.endswith(("_ini", "_fin")) and c != "elevacion_ini"])
    df = df.rename(columns={"elevacion_ini": "elevacion"})
    if convencion == "fin":
        df["elevacion"] = df.groupby("project_id").elevacion.shift(1)

    df = df.merge(plantas[["project_id", "kwp", "region", "sitio"]], on="project_id")
    df["y"] = df.energia_kwh / df.kwp                    # kWh por kWp en la hora (0 a ~1)
    df["y_cs"] = df.poa_cs / 1000.0                      # cota física: kWh/kWp si todo fuera ideal
    df["fecha"] = df.timestamp.dt.tz_localize(None).dt.normalize()

    # Días anómalos: regla de fase2 (real < 30 % del P50 PVsyst) u horas de pleno sol con cero energía
    fallas = []
    for pid in plantas.project_id:
        ruta = FUENTE / f"fase2/comparacion/diario_{pid}.csv"
        if ruta.exists():
            x = pd.read_csv(ruta, usecols=["timestamp", "falla_probable"])
            x["project_id"] = pid
            fallas.append(x)
    fallas = pd.concat(fallas).rename(columns={"timestamp": "fecha"})
    fallas["fecha"] = pd.to_datetime(fallas.fecha)
    df = df.merge(fallas, on=["project_id", "fecha"], how="left")
    df["falla_probable"] = df.falla_probable.fillna(False).astype(bool)
    # parada: con pleno sol la planta entrega menos del 1 % de su techo físico (nubes densas rara vez bajan tanto)
    df["hora_parada"] = (df.poa_cs > UMBRAL_POA_SOL_PLENO) & (df.y.fillna(0) < FRACCION_PARADA * df.y_cs)
    paradas = df.groupby(["project_id", "fecha"]).hora_parada.transform("sum")
    df["dia_anomalo"] = df.falla_probable | (paradas >= 2) | df.energia_kwh.isna()

    df["hora"] = df.timestamp.dt.hour
    df["doy"] = df.timestamp.dt.dayofyear
    cols = ["project_id", "timestamp", "fecha", "hora", "doy", "region", "sitio", "kwp",
            "energia_kwh", "y", "poa_cs", "ghi_cs", "y_cs", "elevacion",
            "falla_probable", "hora_parada", "dia_anomalo"]
    df = df[cols].sort_values(["project_id", "timestamp"]).reset_index(drop=True)
    df.to_parquet(RAIZ / "datos/dataset_horario.parquet", index=False)
    plantas.to_csv(RAIZ / "datos/plantas.csv", index=False)

    dias = df.groupby(["project_id", "fecha"]).dia_anomalo.first()
    print(f"Convención del intervalo: {convencion} (corr inicio={c_ini:.4f}, fin={c_fin:.4f})")
    print(f"Filas: {len(df):,} | plantas: {df.project_id.nunique()} | "
          f"días anómalos: {dias.sum():,} de {len(dias):,} ({dias.mean():.1%})")
    print(plantas.groupby(["region", "sitio"]).project_id.apply(list).to_string())


if __name__ == "__main__":
    main()
