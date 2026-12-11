"""Cruza cada frontera de generación de GAIA con su serie de XM (solo lectura en GAIA).

Descarga de GAIA la energía horaria exportada (eae) de cada frontera entre INI y FIN y busca, entre todas
las series solares de XM, la que coincide hora a hora. Reutiliza las funciones de
`fase2/descargar_energia_gaia.py` dentro de DATOS_SOLE (privado, con credenciales propias).
Corre con el Python del sistema (tiene python-dotenv):  python xm/gaia_mapear.py
Salida: xm/datos/gaia_xm.csv
"""
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

import os
FASE2 = Path(os.environ.get("DATOS_SOLE", "datos_privados_sole")) / "fase2"  # carpeta con los datos privados de Solé (no incluidos)
sys.path.insert(0, str(FASE2))
import descargar_energia_gaia as G  # noqa: E402

D = Path(__file__).parent / "datos"
INI, FIN = date(2026, 10, 1), date(2026, 12, 3)


def main():
    energia_fase2 = G.SALIDA
    G.SALIDA = D                      # gaia_fronteras.json se escribe aquí, no en fase2
    fr = G.fronteras()
    G.SALIDA = energia_fase2          # mapa_proyectos solo lee archivos de fase2
    fr["project_id"] = fr.frt_code.map(G.mapa_proyectos(fr)).astype("Int64")
    print(len(fr), "fronteras de generación", flush=True)

    xm = pd.concat(pd.read_parquet(D / "gene" / f) for f in ("gene_2026_10.parquet", "gene_2026_11.parquet", "gene_2026_12.parquet"))
    xm["fecha"] = pd.to_datetime(xm.fecha).dt.tz_localize(None).dt.normalize()
    dias = xm[["codigo", "fecha"]].drop_duplicates()
    full = dias.merge(pd.DataFrame({"hora": range(24)}), how="cross").merge(xm, how="left", on=["codigo", "fecha", "hora"]).fillna({"kwh": 0})
    full["ts"] = full.fecha + pd.to_timedelta(full.hora, unit="h")
    X = full.pivot_table(index="ts", columns="codigo", values="kwh")
    lst = pd.read_parquet(D / "listado_recursos.parquet").set_index("Code")

    meds, filas = None, []
    for _, f in fr.iterrows():
        datos = G.medir(f.frt_code, INI, FIN)
        via = "frt"
        if not datos:
            meds = meds or G.medidores()
            nodo = G.nodo_de_medidor(f.main_meter, meds)
            datos = G.medir(nodo, INI, FIN) if nodo else None
            via = "nodo"
        base = dict(frt_code=f.frt_code, nombre=f.nombre, project_id=f.project_id, capacidad_mw=f.capacidad_mw,
                    init_date=f.init_date, via=via)
        df = pd.DataFrame(datos or [])
        if df.empty or "eae" not in df or not (df.eae.fillna(0) > 0).any():
            filas.append({**base, "estado": "sin_energia"})
            print(filas[-1]["nombre"], "sin energía", flush=True)
            continue
        df["ts"] = pd.to_datetime(df.time, utc=True).dt.tz_convert("America/Bogota").dt.tz_localize(None)
        o = df.drop_duplicates("ts").set_index("ts").eae.astype(float)
        mejores = []
        for c in X.columns:
            j = pd.concat([o, X[c]], axis=1, join="inner").dropna()
            j = j[(j.iloc[:, 0] > 0) | (j.iloc[:, 1] > 0)]
            if len(j) < 48 or j.iloc[:, 0].std() == 0 or j.iloc[:, 1].std() == 0:
                continue
            mejores.append((j.corr().iloc[0, 1], c, len(j), j.iloc[:, 1].sum() / j.iloc[:, 0].sum()))
        mejores.sort(reverse=True)
        if not mejores:
            filas.append({**base, "estado": "sin_cruce", "horas_gaia": len(o)})
            continue
        r, c, n, rat = mejores[0]
        filas.append({**base, "estado": "ok", "codigo_xm": c, "nombre_xm": lst.Name.get(c), "corr": round(r, 5),
                      "energia_xm_sobre_gaia": round(rat, 4), "horas": n,
                      "segunda_corr": round(mejores[1][0], 3) if len(mejores) > 1 else np.nan})
        print(f.nombre, "→", c, lst.Name.get(c), round(r, 4), round(rat, 3), flush=True)
    out = pd.DataFrame(filas)
    out.to_csv(D / "gaia_xm.csv", index=False)
    ok = out[out.estado.eq("ok") & out["corr"].gt(0.99)]
    print(f"\n{len(out)} fronteras; con energía {out.estado.eq('ok').sum()}; cruce exacto (corr > 0,99): {len(ok)}; "
          f"con project_id: {ok.project_id.notna().sum()}")


if __name__ == "__main__":
    main()
