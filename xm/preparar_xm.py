"""Conjunto nacional: todas las plantas solares de XM con techo físico, sin fuga de información.

- Generación: XM (Gene, kWh por hora; la hora h es la energía entre h y h+1; XM omite las horas en 0).
- Ubicación y capacidad: PARATEC (cruce por nombre normalizado). Para las 29 minigranjas de Solé se usan
  las coordenadas exactas y el diseño del informe PVsyst (kWp, kWac, seguidor o fijo, factor de pérdidas).
- Objetivo y en kWh por kW AC nominal.
- Techo de cielo despejado: y_cs = min(s · POA_cs / 1000, c)
    Solé (diseño):  s = (kWp/kWac) · f_PVsyst, c = 1,1 (potencia máxima del inversor / nominal)
    resto de XM:    s, c y geometría calibrados SOLO con datos hasta FIN_TRAIN (son plantas de entrenamiento).
  Para Solé también se guardan dos techos calibrados con datos, para medir la fuga:
    y_cs_cal_train (hasta FIN_TRAIN) y y_cs_cal_todo (toda la historia: la trampa que se mide en fuga_techo.csv).
Salidas: xm/datos/dataset_xm.parquet y xm/datos/plantas_xm.csv
"""
import glob
import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import pvlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import protocolo as P  # noqa: E402

D = Path(__file__).parent / "datos"
TZ = "America/Bogota"
RES_MIN = 10
SOLE = {5: "5O14", 8: "5H1M", 11: "3JPM", 13: "3JQC", 14: "3JQE", 15: "3NR8", 16: "3MHB", 17: "3Q9K", 19: "4S1G",
        21: "4ULO", 22: "4S7E", 23: "4SO8", 24: "4RMR", 25: "3RGZ", 26: "4SO2", 27: "5B15", 28: "4ULS", 29: "4Z8P",
        30: "4WWQ", 31: "4XOU", 32: "4Z8N", 33: "4Z8L", 75: "5LSN", 77: "5LSO", 103: "5H1N", 107: "5JJA",
        108: "5H1F", 109: "5E3F", 210: "5TG6", 7: "5QFE", 18: "3NR4", 34: "5E3J"}
REGION = {"CESAR": "Caribe", "LA GUAJIRA": "Caribe", "MAGDALENA": "Caribe", "ATLANTICO": "Caribe", "BOLIVAR": "Caribe",
          "SUCRE": "Caribe", "CORDOBA": "Caribe", "SANTANDER": "Andina", "NORTE DE SANTANDER": "Andina",
          "TOLIMA": "Andina", "HUILA": "Andina", "CUNDINAMARCA": "Andina", "BOYACA": "Andina", "ANTIOQUIA": "Andina",
          "CALDAS": "Andina", "RISARALDA": "Andina", "QUINDIO": "Andina", "VALLE DEL CAUCA": "Pacifica-Valle",
          "CAUCA": "Pacifica-Valle", "NARINO": "Pacifica-Valle", "META": "Orinoquia", "CASANARE": "Orinoquia",
          "ARAUCA": "Orinoquia", "VICHADA": "Orinoquia"}


def sin_tildes(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper().strip()


def norm(s):
    s = sin_tildes(s)
    s = re.sub(r"^(AUTOG|GD|MINIGRANJA|PLANTA SOLAR|PARQUE SOLAR|GRANJA SOLAR)\s+", "", s)
    return re.sub(r"[^A-Z0-9]", "", s)


def poa_horaria(lat, lon, alt, horas, geometria, tilt=None):
    """POA de cielo despejado promediada en [t, t+1h) y elevación solar en el centro de la hora."""
    t = pd.date_range(horas.min(), horas.max() + pd.Timedelta(hours=1), freq=f"{RES_MIN}min", tz=TZ, inclusive="left")
    loc = pvlib.location.Location(lat, lon, tz=TZ, altitude=alt)
    sol = loc.get_solarposition(t)
    cs = loc.get_clearsky(t, model="ineichen")
    if geometria == "tracker":
        trk = pvlib.tracking.singleaxis(sol.apparent_zenith, sol.azimuth, axis_tilt=0, axis_azimuth=0,
                                        max_angle=60, backtrack=True, gcr=0.4)
        st, sa = trk.surface_tilt.fillna(0.0), trk.surface_azimuth.fillna(90.0)
    else:
        st, sa = (abs(lat) if tilt is None else tilt), 180.0
    poa = pvlib.irradiance.get_total_irradiance(st, sa, sol.apparent_zenith, sol.azimuth, cs.dni, cs.ghi, cs.dhi,
                                                dni_extra=pvlib.irradiance.get_extra_radiation(t), albedo=0.2,
                                                model="haydavies").poa_global.clip(lower=0).fillna(0.0)
    m = pd.DataFrame({"poa": poa, "elev": sol.apparent_elevation}, index=t).resample("1h", label="left", closed="left").mean()
    return m.poa.reindex(horas).values, m.elev.reindex(horas).values


def calibrar(y, poa, hora, m_train):
    """Pendiente s (kWh/kWac por kW/m2) y techo c, solo con horas de entrenamiento válidas."""
    yy, pp = y[m_train], poa[m_train]
    c = np.nanquantile(yy[(hora[m_train] >= 9) & (hora[m_train] <= 14)], 0.995)
    sel = (pp > 500) & (yy > 0) & (yy < 0.95 * c)
    if sel.sum() < 50:
        return np.nan, c
    return float(np.quantile(yy[sel] / (pp[sel] / 1000), 0.99)), float(c)


def exceso(y, ycs, poa, m):
    s = m & (poa > 100)
    return float(np.mean(y[s] > ycs[s] * 1.05 + 0.01)) if s.any() else 1.0


def procesar(args):
    p, x, alt_p = args
    dias = x.fecha.drop_duplicates()
    horas = pd.date_range(dias.min(), dias.max() + pd.Timedelta(hours=23), freq="1h", tz=TZ)
    e = pd.Series(np.nan, index=horas)
    idx = pd.DatetimeIndex(x.fecha + pd.to_timedelta(x.hora, unit="h")).tz_localize(TZ)
    dia_con = pd.DatetimeIndex(horas.normalize().tz_localize(None)).isin(dias)
    e[dia_con] = 0.0                                    # día con datos: la hora ausente vale 0
    e.loc[idx] = x.kwh.values
    y = (e / (p.cap_mw * 1000)).values
    hora = horas.hour.values
    m_train = (horas <= P.FIN_TRAIN) & ~np.isnan(y)
    poa_t, elev = poa_horaria(p.lat, p.lon, alt_p, horas, "tracker")
    poa_f, _ = poa_horaria(p.lat, p.lon, alt_p, horas, "fijo",
                           tilt=p.tilt if p.geometria == "fijo" else None)
    cand = {}
    for geo, poa in (("tracker", poa_t), ("fijo", poa_f)):
        s, c = calibrar(y, poa, hora, m_train) if m_train.sum() > 24 * 60 else (np.nan, np.nan)
        cand[geo] = (s, c, poa)
    reg = dict(codigo=p.codigo, n_horas=len(horas), dias_train=int(m_train.sum() / 24))
    noche = (hora < 5) | (hora >= 20)
    cmax = np.nanquantile(y[(hora >= 9) & (hora <= 14)], 0.995)
    reg["noche_frac"] = float(np.nanmean(y[noche] > 0.02 * cmax))
    reg["cap_obs_rel"] = float(cmax)
    if pd.notna(p.sole_id):
        diseno = pd.notna(p.get("s_diseno", np.nan))
        if diseno:
            geo = p.geometria
        else:   # sin el diseño PVsyst (privado): geometría y techo calibrados con datos hasta FIN_TRAIN
            ok = {k: v for k, v in cand.items() if pd.notna(v[0])}
            if not ok:
                return None, {**reg, "excluida": "sin datos de entrenamiento"}
            geo = min(ok, key=lambda k: exceso(y, np.minimum(ok[k][0] * ok[k][2] / 1000, ok[k][1]), ok[k][2], m_train))
        poa = poa_t if geo == "tracker" else poa_f
        s_tr, c_tr = cand[geo][0], cand[geo][1]
        ycs = np.minimum(p.s_diseno * poa / 1000, p.c_diseno) if diseno else np.minimum(s_tr * poa / 1000, c_tr)
        m_all = ~np.isnan(y)
        s_all, c_all = calibrar(y, poa, hora, m_all)
        ycs_tr = np.minimum(s_tr * poa / 1000, c_tr) if pd.notna(s_tr) else np.full(len(y), np.nan)
        ycs_all = np.minimum(s_all * poa / 1000, c_all)
        reg.update(geometria=geo, s=p.s_diseno if diseno else s_tr, c=p.c_diseno if diseno else c_tr,
                   s_cal_train=s_tr, s_cal_todo=s_all, c_cal_todo=c_all)
    else:
        ok = {k: v for k, v in cand.items() if pd.notna(v[0])}
        if not ok:
            return None, {**reg, "excluida": "sin datos de entrenamiento"}
        exc = {k: exceso(y, np.minimum(v[0] * v[2] / 1000, v[1]), v[2], m_train) for k, v in ok.items()}
        geo = min(exc, key=exc.get)
        s, c, poa = ok[geo]
        ycs = np.minimum(s * poa / 1000, c)
        ycs_tr = ycs_all = ycs
        reg.update(geometria=geo, s=s, c=c, exceso=exc[geo])
    excl = ""
    if reg["noche_frac"] > 0.02:
        excl = "genera de noche"
    elif not (0.5 <= cmax <= 1.6) and pd.isna(p.sole_id):
        excl = "capacidad no coincide"
    reg["excluida"] = excl
    if excl:
        return None, reg
    df = pd.DataFrame({"project_id": p.codigo, "timestamp": horas, "y": y, "y_cs": ycs.astype("float32"),
                       "y_cs_cal_train": ycs_tr.astype("float32"), "y_cs_cal_todo": ycs_all.astype("float32"),
                       "poa_cs": poa.astype("float32"), "elevacion": elev.astype("float32")})
    df["fecha"] = df.timestamp.dt.date
    df["hora"] = hora
    df["doy"] = horas.dayofyear
    parada = (df.poa_cs > 400) & (df.y < 0.01 * df.y_cs)
    dd = df.assign(parada=parada, falta=df.y.isna()).groupby("fecha")[["parada", "falta"]].sum()
    mala = (dd.parada >= 2) | (dd.falta > 0)
    df["dia_anomalo"] = df.fecha.map(mala).values
    df["region"] = p.region
    df.to_parquet(D / "tmp" / f"{p.codigo}.parquet", index=False)
    return p.codigo, reg



def main():
    lst = pd.read_parquet(D / "listado_recursos.parquet")
    g = pd.concat(pd.read_parquet(f) for f in sorted(glob.glob(str(D / "gene" / "*.parquet"))))
    g = g.drop_duplicates(["codigo", "fecha", "hora"])
    g["fecha"] = pd.to_datetime(g.fecha).dt.tz_localize(None).dt.normalize()

    par = pd.DataFrame(json.loads((D / "paratec_mapa.json").read_text(encoding="utf-8"))["data"])
    par = par[par.type == "solar"].copy()
    par["k"] = par.elementName.map(norm)
    par = par.drop_duplicates("k")
    pl = lst[lst.Code.isin(g.codigo.unique())][["Code", "Name", "RecType"]].copy()
    pl["k"] = pl.Name.map(norm)
    pl = pl.merge(par[["k", "lat", "lng", "netEffectiveCapacity", "department", "municipality"]], on="k", how="left")
    pl = pl.rename(columns={"Code": "codigo", "Name": "nombre", "lng": "lon", "netEffectiveCapacity": "cap_mw",
                            "department": "depto", "municipality": "municipio"})
    pl["depto"] = pl.depto.map(sin_tildes)
    pl["sole_id"] = pl.codigo.map({v: k for k, v in SOLE.items()})

    # diseño de Solé (PVsyst) y coordenadas exactas
    # Datos privados de Solé (no incluidos en el repositorio): sin ellos, las minigranjas usan las coordenadas y la
    # capacidad públicas de PARATEC y un techo calibrado con datos hasta FIN_TRAIN, como el resto de plantas.
    import os
    privado = Path(os.environ.get("DATOS_SOLE", "datos_privados_sole"))
    sim = privado / "fase2" / "simulaciones"
    tiene_diseno = (D / "diseno_sole.csv").exists() and sim.exists()
    if not tiene_diseno:
        print("Sin el diseño PVsyst de las minigranjas (privado): se usa el techo calibrado con datos.")
    dis = pd.read_csv(D / "diseno_sole.csv") if tiene_diseno else pd.DataFrame(columns=["project_id"])
    f_pv = {}
    for _, r in dis.iterrows():
        m = pd.read_csv(sim / str(r.project_id) / "pvsyst_mensual.csv")
        m = m[(m.archivo == r.informe)] if (m.archivo == r.informe).any() else m[m.anio_simulado == m.anio_simulado.min()]
        # eficiencia DC sobre la irradiancia incidente, con 2,5 % de pérdidas AC (inversor y cableado)
        f_pv[r.project_id] = float(m.EArray.sum() / (m.GlobInc.sum() * r.kwp) * 0.975)
    nuestras = pd.read_csv(P.DATOS / "plantas.csv").set_index("project_id") if (P.DATOS / "plantas.csv").exists() else pd.DataFrame()
    for pid, cod in (SOLE.items() if tiene_diseno else []):
        r = dis.set_index("project_id").loc[pid]
        i = pl.index[pl.codigo == cod]
        if pid in nuestras.index:
            pl.loc[i, ["lat", "lon", "depto"]] = [nuestras.lat[pid], nuestras.lon[pid], sin_tildes(nuestras.departamento[pid])]
        else:
            pl.loc[i, ["lat", "lon"]] = [r.lat_pvsyst, r.lon_pvsyst]
        pl.loc[i, "cap_mw"] = r.kwac / 1000
        pl.loc[i, ["kwp", "kwac", "geometria", "tilt", "s_diseno", "c_diseno"]] = [
            r.kwp, r.kwac, "tracker" if r.seguidor else "fijo", r.inclinacion_fija, r.kwp / r.kwac * f_pv[pid], 1.1]
    for c in ("kwp", "kwac", "geometria", "tilt", "s_diseno", "c_diseno"):
        if c not in pl:
            pl[c] = np.nan
    # celda de clima: coordenadas públicas de PARATEC redondeadas a 0,1° (para Solé sin PARATEC, las propias redondeadas)
    pl["lat_pub"], pl["lon_pub"] = pl.lat, pl.lon
    pl = pl.merge(par[["k", "lat", "lng"]].rename(columns={"lat": "lat_par", "lng": "lon_par"}), on="k", how="left")
    pl["celda"] = (pl.lat_par.fillna(pl.lat).round(1).astype(str) + "_" + pl.lon_par.fillna(pl.lon).round(1).astype(str))
    gx = pd.read_csv(D / "gaia_xm.csv")
    gx = gx[gx.estado.eq("ok") & gx["corr"].gt(0.99)]
    pl["gaia"] = pl.codigo.isin(gx.codigo_xm)
    pl["region"] = pl.depto.map(REGION).fillna("Otra")
    pl = pl[pl.lat.notna() & pl.cap_mw.gt(0)].reset_index(drop=True)
    alt = {c: pvlib.location.lookup_altitude(a, b) for c, a, b in zip(pl.codigo, pl.lat, pl.lon)}

    from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
    (D / "tmp").mkdir(exist_ok=True)
    grupos = dict(tuple(g.groupby("codigo")))
    del g
    filas, info, pend = [], [], set()
    pendientes = list(pl.iterrows())
    with ProcessPoolExecutor(max_workers=4) as ex:
        while pendientes or pend:
            while pendientes and len(pend) < 6:          # pocas plantas en vuelo: poca memoria
                _, p = pendientes.pop(0)
                pend.add(ex.submit(procesar, (p, grupos.pop(p.codigo), alt[p.codigo])))
            hechos, pend = wait(pend, return_when=FIRST_COMPLETED)
            for h in hechos:
                cod, reg = h.result()
                info.append(reg)
                if cod is not None:
                    filas.append(D / "tmp" / f"{cod}.parquet")
                if len(info) % 25 == 0:
                    print(f"  {len(info)}/{len(pl)} plantas", flush=True)

    ds = pd.concat((pd.read_parquet(f) for f in filas), ignore_index=True)
    inf = pd.DataFrame(info)
    pl = pl.merge(inf, on="codigo", how="left", suffixes=("", "_cal"))
    pl.to_csv(D / "plantas_xm.csv", index=False)
    ds.to_parquet(D / "dataset_xm.parquet", index=False)
    u = pl[pl.excluida.eq("")]
    print(f"{len(pl)} plantas con ubicación; útiles {len(u)}; filas {len(ds):,}")
    print("excluidas:", pl.excluida.value_counts().to_dict())
    print(u.groupby("region").codigo.count().to_dict(), "| geometría:", u.geometria_cal.value_counts().to_dict() if "geometria_cal" in u else u.geometria.value_counts().to_dict())
    s = pl[pl.sole_id.notna()]
    print(s[["sole_id", "codigo", "geometria", "s", "s_cal_train", "s_cal_todo", "c_cal_todo"]].round(3).to_string())


if __name__ == "__main__":
    main()
