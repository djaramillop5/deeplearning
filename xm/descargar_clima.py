"""Pronóstico meteorológico emitido la víspera (Open-Meteo Previous Runs API, variables *_previous_day1).

Se usa el mismo pronóstico de la víspera para entrenar y para probar: es lo que existiría en la práctica
al emitir el pronóstico del día siguiente. El archivo empieza el 1 de febrero de 2024.
Celdas de 0,25° (resolución de los modelos globales); para Solé se parte de coordenadas públicas (PARATEC)
cuando existen. Guarda xm/datos/clima/<celda>.parquet. Respeta el límite gratuito (≈5 000 llamadas/hora).
"""
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

D = Path(__file__).parent / "datos"
DEST = D / "clima"
DEST.mkdir(exist_ok=True)
URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
BASE = ["shortwave_radiation", "direct_radiation", "diffuse_radiation", "cloud_cover", "temperature_2m",
        "relative_humidity_2m", "precipitation"]
INICIO, FIN = "2024-02-01", "2026-12-02"


def celda(lat, lon):
    return f"{np.round(lat * 4) / 4:.2f}_{np.round(lon * 4) / 4:.2f}"


def main():
    import json, sys
    sys.path.insert(0, str(Path(__file__).parent))
    from preparar_xm import norm, SOLE
    par = pd.DataFrame(json.loads((D / "paratec_mapa.json").read_text(encoding="utf-8"))["data"])
    par = par[par.type == "solar"].assign(k=lambda d: d.elementName.map(norm)).drop_duplicates("k")
    lst = pd.read_parquet(D / "listado_recursos.parquet")
    lst = lst[lst.EnerSource.str.upper().str.contains("RAD", na=False) & (lst.RecType != "AUTOG PEQ. ESCALA")]
    pl = lst[["Code", "Name"]].rename(columns={"Code": "codigo"}).assign(k=lambda d: d.Name.map(norm))
    pl = pl.merge(par[["k", "lat", "lng"]], on="k", how="left").rename(columns={"lng": "lon"})
    f = D / "diseno_sole.csv"   # privado: sin él, las minigranjas usan las coordenadas públicas de PARATEC
    dis = pd.read_csv(f).set_index("project_id") if f.exists() else pd.DataFrame(columns=["lat_pvsyst", "lon_pvsyst"])
    pl["sole_id"] = pl.codigo.map({v: k for k, v in SOLE.items()})
    for pid, cod in SOLE.items():
        if pl.loc[pl.codigo == cod, "lat"].isna().all() and pid in dis.index:
            pl.loc[pl.codigo == cod, ["lat", "lon"]] = [dis.lat_pvsyst[pid], dis.lon_pvsyst[pid]]
    pl = pl.dropna(subset=["lat"])
    la, lo = pl.lat, pl.lon
    pl["celda25"] = [celda(a, b) for a, b in zip(la, lo)]
    pl[["codigo", "celda25"]].to_csv(D / "celdas_clima.csv", index=False)
    cel = sorted(pl.celda25.unique())
    # primero las celdas de Solé
    sole = set(pl[pl.sole_id.notna()].celda25)
    cel = sorted(cel, key=lambda c: c not in sole)
    print(len(pl), "plantas en", len(cel), "celdas", flush=True)
    for c in cel:
        dest = DEST / f"{c}.parquet"
        if dest.exists():
            continue
        lat, lon = map(float, c.split("_"))
        params = dict(latitude=lat, longitude=lon, start_date=INICIO, end_date=FIN,
                      hourly=",".join(f"{v}_previous_day1" for v in BASE), timezone="America/Bogota")
        for _ in range(80):
            try:
                r = requests.get(URL, params=params, timeout=240)
            except requests.exceptions.RequestException as e:
                print("sin red, espero:", type(e).__name__, flush=True); time.sleep(60); continue
            if r.status_code == 429:
                print("límite (429), espero 10 min", flush=True); time.sleep(600); continue
            if r.status_code != 200:
                print("error", r.status_code, r.text[:150], flush=True); time.sleep(60); continue
            break
        else:
            raise RuntimeError("Open-Meteo no responde")
        df = pd.DataFrame(r.json()["hourly"]).rename(columns={f"{v}_previous_day1": v for v in BASE})
        df["celda25"] = c
        df.to_parquet(dest)
        print(c, len(df), "nulos rad:", int(df.shortwave_radiation.isna().sum()), flush=True)
        time.sleep(50)   # ~74 llamadas equivalentes por celda → < 5 000 por hora
    print("listo", flush=True)


if __name__ == "__main__":
    main()
