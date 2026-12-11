"""Extrae el diseño de cada minigranja de su informe PVsyst (descargado de Drive en fase2/simulaciones).
Salida: xm/datos/diseno_sole.csv (una fila por planta)."""
import re, subprocess, glob, unicodedata
from pathlib import Path
import pandas as pd

import os
SIM = Path(os.environ.get("DATOS_SOLE", "datos_privados_sole")) / "fase2" / "simulaciones"  # carpeta con los datos privados de Solé (no incluidos)
OUT = Path(__file__).parent / "datos" / "diseno_sole.csv"
PIDS = [7,18,34,5,8,11,13,14,15,16,17,19,21,22,23,24,25,26,27,28,29,30,31,32,33,75,77,103,107,108,109,210]

def texto(pdf):
    return subprocess.run(["pdftotext", "-raw", "-l", "8", str(pdf), "-"], capture_output=True).stdout.decode("utf-8", "replace")

def num(pat, t, f=float, flags=0):
    m = re.search(pat, t, flags)
    return f(m.group(1).replace(",", "")) if m else None

filas = []
for pid in PIDS:
    cat = pd.read_csv(SIM / str(pid) / "catalogo_informes.csv")
    cat["pref"] = cat.anio_simulado.map({1: 0, 0: 1}).fillna(9)
    c = cat[cat.seleccionado].sort_values(["pref", "modificado"], ascending=[True, False]).iloc[0]
    pdfs = [p for p in glob.glob(str(SIM / str(pid) / "**" / "*.pdf"), recursive=True) if unicodedata.normalize("NFC", Path(p).name) == unicodedata.normalize("NFC", c.archivo)]
    t = texto(pdfs[0]) if pdfs else ""
    m = re.search(r"Time zone\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)", t)
    inv = re.search(r"Inverters\s+Nb\. of units\s+(?:Pnom total|Total power)\s+Pnom ratio\s+(\d+)\s+([\d.,]+)\s+([\d.]+)", t)
    filas.append(dict(
        project_id=pid, informe=c.archivo, anio_simulado=c.anio_simulado,
        lat_pvsyst=float(m.group(1)) if m else None, lon_pvsyst=float(m.group(2)) if m else None, alt_pvsyst=float(m.group(3)) if m else None,
        kwp=num(r"System power:\s*([\d.,]+)\s*kWp", t) or c.kwp,
        n_inversores=int(inv.group(1)) if inv else None, kwac=float(inv.group(2).replace(",", "")) if inv else None, dc_ac=float(inv.group(3)) if inv else None,
        seguidor=("Tracking" in t[:4000]) and ("Fixed plane" not in t[:4000]), inclinacion_fija=num(r"Tilt/Azimuth\s+([\d.]+)", t), phi_max=num(r"Phi min / max\.[\s\S]{0,80}?-/\+\s*([\d.]+)", t),
        gcr_pct=num(r"Average GCR\s+([\d.]+)", t) or num(r"GCR\s+([\d.]+)\s*%", t),
        bifacial="Bifacial system" in t, bifacialidad_pct=num(r"Bifaciality factor\s+([\d.]+)", t),
        suciedad_pct=num(r"Soiling Losses[\s\S]{0,120}?Loss Fraction\s+([\d.]+)\s*%", t),
        prod_especifica_kwh_kwp=num(r"Specific production\s+(?:\(P50\)\s+)?([\d.]+)\s*kWh/kWp/year", t),
        PR_pct=num(r"Perf\. Ratio PR\s+([\d.]+)\s*%", t),
        P50_kwh=c.P50_kwh, P90_kwh=c.P90_kwh,
        modulo=(re.search(r"Model\s+(\S+)", t[t.find("PV module"):]) or [None, None])[1] if "PV module" in t else None,
        meteo=(re.search(r"(Meteonorm[^\n]*|NASA[^\n]*|Solargis[^\n]*|PVGIS[^\n]*)", t) or [None])[0],
    ))
d = pd.DataFrame(filas).drop(columns=["gcr_pct"])
d["kwac_supuesto"] = d.kwac.isna()
d["kwac"] = d.kwac.fillna(990.0)
d["dc_ac"] = d.dc_ac.fillna((d.kwp / d.kwac).round(3))
# irradiación mensual del clima de diseño (GlobHor) y producción mensual esperada por kWp
men = []
for pid in PIDS:
    m = pd.read_csv(SIM / str(pid) / "pvsyst_mensual.csv")
    a = d.set_index("project_id").anio_simulado[pid]
    m = m[m.anio_simulado == a] if (m.anio_simulado == a).any() else m[m.anio_simulado == m.anio_simulado.min()]
    m = m[m.archivo == m.archivo.iloc[0]]
    k = d.set_index("project_id").kwp[pid]
    men.append(pd.DataFrame({"project_id": pid, "mes": m.mes, "GlobHor": m.GlobHor, "GlobInc": m.GlobInc, "yield_kwh_kwp": m.E_Grid / k}))
pd.concat(men).to_csv(OUT.with_name("pvsyst_mensual_sole.csv"), index=False)
d.to_csv(OUT, index=False)
pd.set_option("display.width", 250)
print(d.drop(columns=["informe", "P50_kwh", "P90_kwh"]).to_string())
