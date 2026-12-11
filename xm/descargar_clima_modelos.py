"""Pronóstico de la víspera por modelo meteorológico (ECMWF IFS 0,25° y GFS), Open-Meteo Previous Runs API.
El desacuerdo entre modelos es una medida de la incertidumbre del día. Mismas celdas de 0,25° que
descargar_clima.py (solo las de plantas útiles). Guarda xm/datos/clima_modelos/<modelo>/<celda>.parquet."""
import time
from pathlib import Path
import pandas as pd
import requests

D = Path(__file__).parent / "datos"
URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
MODELOS = ["ecmwf_ifs025", "gfs_seamless"]
VARS = ["shortwave_radiation", "cloud_cover"]
INICIO, FIN = "2024-02-01", "2026-12-02"


def main():
    pl = pd.read_csv(D / "plantas_xm.csv")
    utiles = set(pl[pl.excluida.fillna("").eq("")].codigo)
    cel = pd.read_csv(D / "celdas_clima.csv")
    cel = sorted(cel[cel.codigo.isin(utiles)].celda25.unique())
    print(len(cel), "celdas x", len(MODELOS), "modelos", flush=True)
    for m in MODELOS:
        (D / "clima_modelos" / m).mkdir(parents=True, exist_ok=True)
        for c in cel:
            dest = D / "clima_modelos" / m / f"{c}.parquet"
            if dest.exists():
                continue
            lat, lon = map(float, c.split("_"))
            p = dict(latitude=lat, longitude=lon, start_date=INICIO, end_date=FIN, models=m, timezone="America/Bogota",
                     hourly=",".join(f"{v}_previous_day1" for v in VARS))
            for _ in range(500):
                try:
                    r = requests.get(URL, params=p, timeout=240)
                except requests.RequestException as e:
                    print("sin red:", type(e).__name__, flush=True); time.sleep(60); continue
                if r.status_code == 429:
                    print(time.strftime("%H:%M"), "límite de Open-Meteo, espero 10 min", flush=True); time.sleep(600); continue
                if r.status_code != 200:
                    print("error", r.status_code, r.text[:120], flush=True); time.sleep(60); continue
                break
            df = pd.DataFrame(r.json()["hourly"]).rename(columns={f"{v}_previous_day1": f"{v}_{m}" for v in VARS})
            df["celda25"] = c
            df.to_parquet(dest)
            print(m, c, "nulos rad:", int(df[f"shortwave_radiation_{m}"].isna().sum()), flush=True)
            time.sleep(50)
    print("listo", flush=True)


if __name__ == "__main__":
    main()
