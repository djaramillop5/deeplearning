"""Lleva el techo de diseño (rendimiento típico PVsyst) a la misma definición que el de las plantas de
entrenamiento (envolvente: percentil 99 de lo observado). Para cada planta de Solé:
    s_env = s_diseño · mediana_{otras plantas de Solé}(s_cal_train / s_diseño)
(dejar-una-fuera: la planta nueva no aporta datos propios; solo se usan datos hasta FIN_TRAIN de las demás).
Se conserva el techo de diseño sin ajustar en y_cs_diseno_bruto."""
from pathlib import Path
import numpy as np
import pandas as pd

D = Path(__file__).parent / "datos"
pl = pd.read_csv(D / "plantas_xm.csv")
so = pl[pl.sole_id.notna() & pl.excluida.fillna("").eq("")].copy()
so["razon"] = so.s_cal_train / so.s
fac = {}
for _, r in so.iterrows():
    otras = so[(so.codigo != r.codigo) & so.razon.notna()].razon
    fac[r.codigo] = float(otras.median())
ds = pd.read_parquet(D / "dataset_xm.parquet")
m = ds.project_id.isin(fac)
if "y_cs_diseno_bruto" not in ds:
    ds["y_cs_diseno_bruto"] = ds.y_cs
s = ds.loc[m, "project_id"].map(so.set_index("codigo").s) * ds.loc[m, "project_id"].map(fac)
c = ds.loc[m, "project_id"].map(so.set_index("codigo").c)
ds.loc[m, "y_cs"] = np.minimum(s * ds.loc[m, "poa_cs"] / 1000, c).astype("float32")
ds.to_parquet(D / "dataset_xm.parquet", index=False)
pl["factor_envolvente"] = pl.codigo.map(fac)
pl.to_csv(D / "plantas_xm.csv", index=False)
print("factor envolvente/diseño (dejar-una-fuera):", pd.Series(fac).describe().round(3).to_dict())
print("razón por planta:", so.razon.round(3).describe().to_dict())
