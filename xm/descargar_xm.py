"""Descarga la generación horaria (Gene, kWh) de todas las plantas solares de XM (sin autogeneradores
a pequeña escala), el listado de recursos y el mapa de PARATEC. API pública, sin token.
Guarda un parquet por mes en xm/datos/gene/ y no repite meses ya descargados (salvo el último)."""
import datetime as dt, json, time
from pathlib import Path
import pandas as pd, requests

D = Path(__file__).parent / "datos"; (D / "gene").mkdir(parents=True, exist_ok=True)
API = "https://servapibi.xm.com.co/{}"

def post(tipo, body):
    for i in range(8):
        try:
            r = requests.post(API.format(tipo), json=body, timeout=300); r.raise_for_status(); return r.json()
        except Exception as e:
            print("reintento", tipo, type(e).__name__, flush=True); time.sleep(10 * (i + 1))
    raise RuntimeError("XM no responde")

def listado():
    f = D / "listado_recursos.parquet"
    if f.exists(): return pd.read_parquet(f)
    filas = []
    for a, b in [("2023-01-01", "2023-01-30"), ("2024-06-01", "2024-06-30"), ("2025-10-01", "2025-10-30"), ("2026-10-01", "2026-11-05")]:
        js = post("lists", {"MetricId": "ListadoRecursos", "Entity": "Sistema", "StartDate": a, "EndDate": b, "Filter": []})
        filas += [{**e["Values"], "Date": it["Date"]} for it in js["Items"] for e in it["ListEntities"]]
    r = pd.DataFrame(filas).sort_values("Date").drop_duplicates("Code", keep="last")
    r.to_parquet(f); return r

def paratec():
    f = D / "paratec_mapa.json"
    if not f.exists():
        r = requests.get("https://paratecbackend.xm.com.co/mapas/api/GenerationMap/GenerationMapInfo", timeout=120)
        r.raise_for_status(); f.write_text(r.text, encoding="utf-8")

def main():
    paratec()
    r = listado()
    sol = r[r.EnerSource.str.upper().str.contains("RAD", na=False) & (r.RecType != "AUTOG PEQ. ESCALA")]
    codes = sorted(sol.Code.unique()); print(len(codes), "recursos solares", flush=True)
    a = dt.date(2022, 1, 1); fin = dt.date.today() - dt.timedelta(days=3)
    while a <= fin:
        b = min((a.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1), fin)
        dest = D / "gene" / f"gene_{a:%Y_%m}.parquet"
        if not dest.exists() or b == fin:
            filas = []
            for i in range(0, len(codes), 100):
                js = post("hourly", {"MetricId": "Gene", "StartDate": str(a), "EndDate": str(b), "Entity": "Recurso", "Filter": codes[i:i + 100]})
                for it in js.get("Items", []):
                    for ent in it.get("HourlyEntities", []):
                        v = ent["Values"]
                        for h in range(1, 25):
                            val = v.get(f"Hour{h:02d}")
                            if val not in (None, ""): filas.append((v.get("code"), it["Date"], h - 1, float(val)))
            g = pd.DataFrame(filas, columns=["codigo", "fecha", "hora", "kwh"]); g.to_parquet(dest)
            print(a, len(g), g.codigo.nunique(), flush=True)
        a = b + dt.timedelta(days=1)
    print("listo", flush=True)

if __name__ == "__main__":
    main()
