"""Extiende src/modelos.py con el pronóstico del clima de la víspera y variables del sitio.

Variantes (la red es la misma codificador-decodificador LSTM con salida de 3 cuantiles):
  sin_fisica         historia de la planta, sin techo físico ni clima           (modelo de referencia)
  fisica_estructura  historia + techo físico, y = y_cs · k                       (modelo de referencia)
  clima_sin_fisica   historia + pronóstico del clima + sitio, sin techo físico    (red con clima, sin física)
  clima_estructura   historia + techo físico + pronóstico del clima + sitio       (lo mejor de ambos)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import modelos as M  # noqa: E402
from protocolo import UMBRAL_SOL, CUANTILES, indice_cs  # noqa: E402

CLIMA = ["shortwave_radiation", "direct_radiation", "diffuse_radiation", "cloud_cover", "temperature_2m",
         "relative_humidity_2m", "precipitation"]
ESCALA = np.array([1000, 1000, 1000, 100, 40, 100, 10], "float32")
VARIANTES = ("sin_fisica", "fisica_estructura", "clima_sin_fisica", "clima_estructura")


def arreglos_planta(g: pd.DataFrame, variantes, sitio) -> dict:
    """Como M.arreglos_planta, pero solo arma las entradas de las variantes pedidas (ahorra memoria)."""
    g = g.sort_values("timestamp").reset_index(drop=True)
    hora, doy = g.hora.values, g.doy.values
    y = g.y.fillna(0).values.astype("float32")
    ycs = g.y_cs.values.astype("float32")
    k = indice_cs(g).fillna(0).values.astype("float32")
    anom = g.dia_anomalo.values.astype("float32")
    sh, ch = np.sin(2 * np.pi * hora / 24), np.cos(2 * np.pi * hora / 24)
    sd, cd = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)
    elev = np.clip(g.elevacion.fillna(0).values / 90.0, -1, 1)
    w = ((~g.dia_anomalo.values) & g.y.notna().values).astype("float32")
    a = {"g": g[["project_id", "timestamp", "fecha", "hora", "y", "y_cs", "dia_anomalo"]], "y": y, "w": w, "ycs": ycs,
         "hora": hora, "ts": pd.DatetimeIndex(g.timestamp), "hist": {}, "fut": {}, "k": k}
    if any(v in variantes for v in ("sin_fisica", "clima_sin_fisica")):
        a["hist"]["sin_fisica"] = np.stack([y, sh, ch, anom], 1).astype("float32")
    if any(v in variantes for v in ("fisica_estructura", "clima_estructura", "xgb_clima")):
        a["hist"]["fisica"] = np.stack([y, k, ycs, sh, ch, anom], 1).astype("float32")
    if "sin_fisica" in variantes:
        a["fut"]["sin_fisica"] = np.stack([sh, ch, sd, cd], 1).astype("float32")
    if "fisica_estructura" in variantes:
        a["fut"]["fisica"] =np.stack([ycs, elev, sh, ch, sd, cd], 1).astype("float32")
    if any(v.startswith("clima") or v == "xgb_clima" for v in variantes):
        wx = (g[CLIMA].values.astype("float32") / ESCALA)
        falta = np.isnan(wx).any(1, keepdims=True).astype("float32")
        wx = np.nan_to_num(wx)
        st = np.tile(np.asarray(sitio, "float32"), (len(g), 1))
        base = np.stack([sh, ch, sd, cd], 1)
        a["wx"] = wx
        if "clima_estructura" in variantes or "xgb_clima" in variantes:
            a["fut"]["clima_estructura"] = np.concatenate([np.stack([ycs, elev], 1), base, wx, falta, st], 1).astype("float32")
        if "clima_sin_fisica" in variantes:
            a["fut"]["clima_sin_fisica"] = np.concatenate([np.stack([elev], 1), base, wx, falta, st], 1).astype("float32")
    return a


def clave(v):
    return {"sin_fisica": ("sin_fisica", "sin_fisica"), "fisica_estructura": ("fisica", "fisica"),
            "clima_sin_fisica": ("sin_fisica", "clima_sin_fisica"),
            "clima_estructura": ("fisica", "clima_estructura")}[v]


def armar_lote(arrs, pares, variante):
    ch, cf = clave(variante)
    xh, xf, yt = [], [], []
    for p, t0 in pares:
        a = arrs[p]
        xh.append(a["hist"][ch][t0 - M.L:t0])
        xf.append(a["fut"][cf][t0:t0 + M.H])
        yt.append(np.stack([a["y"][t0:t0 + M.H], a["w"][t0:t0 + M.H]], 1))
    return (np.asarray(xh, "float32"), np.asarray(xf, "float32")), np.asarray(yt, "float32")


def construir_red(variante, unidades=64, arquitectura="lstm", fh=None, ff=None):
    import keras
    from keras import layers, ops
    xh = keras.Input((M.L, fh), name="historia")
    xf = keras.Input((M.H, ff), name="futuro")
    _, h, c = layers.LSTM(unidades, return_state=True, name="codificador")(xh)
    z = layers.LSTM(unidades, return_sequences=True, name="decodificador")(xf, initial_state=[h, c])
    z = layers.Dense(32, activation="relu")(z)
    raw = layers.Dense(3, name="crudo")(z)
    a_, b_, c_ = raw[..., 0], raw[..., 1], raw[..., 2]
    if variante.endswith("estructura"):
        ycs = xf[..., 0]
        k50 = M.K_MAX * ops.sigmoid(a_)
        k10 = k50 * ops.sigmoid(b_)
        k90 = k50 + (M.K_MAX - k50) * ops.sigmoid(c_)
        out = ops.stack([k10 * ycs, k50 * ycs, k90 * ycs], -1)
    else:
        y50 = ops.softplus(a_)
        out = ops.stack([y50 * ops.sigmoid(b_), y50, y50 + ops.softplus(c_)], -1)
    return keras.Model([xh, xf], out, name=variante)


def instalar():
    """Hace que M.entrenar / M.predecir / M.Lotes usen estas versiones."""
    M.armar_lote = armar_lote


def entrenar(arrs, pares_tr, pares_va, variante, semilla=0, unidades=64, **kw):
    (xh, xf), _ = armar_lote(arrs, pares_tr[:2], variante)
    red = construir_red(variante, unidades=unidades, fh=xh.shape[-1], ff=xf.shape[-1])
    return M.entrenar(arrs, pares_tr, pares_va, variante, semilla=semilla, modelo=red, **kw)


# ----------------------------------------------------------------------------- XGBoost con clima

def rasgos_tabulares(arrs, pares):
    X, Y, W = [], [], []
    for p, t0 in pares:
        a = arrs[p]
        k = a["k"]
        kh = k[t0 - M.L:t0]
        sol = a["ycs"][t0 - M.L:t0] > UMBRAL_SOL
        m24 = kh[-24:][sol[-24:]].mean() if sol[-24:].any() else 0.0
        m72 = kh[sol].mean() if sol.any() else 0.0
        ult = kh[sol][-1] if sol.any() else 0.0
        f = a["fut"]["clima_estructura"]
        for h in range(1, M.H + 1):
            t = t0 + h - 1
            k24 = k[t - 24] if t - 24 < t0 else k[t - 48]
            X.append([h, a["hora"][t], *f[t], k24, k[t - 48], m24, m72, ult])
            Y.append(a["y"][t] / a["ycs"][t] if a["ycs"][t] > UMBRAL_SOL else 0.0)
            W.append(a["w"][t] * (a["ycs"][t] > UMBRAL_SOL))
    return np.asarray(X, "float32"), np.clip(np.asarray(Y, "float32"), 0, 1.5), np.asarray(W, "float32")


def entrenar_xgb(arrs, pares_tr, semilla=0, max_pares=60000):
    import xgboost as xgb
    rng = np.random.default_rng(semilla)
    if len(pares_tr) > max_pares:
        pares_tr = pares_tr[rng.choice(len(pares_tr), max_pares, replace=False)]
    X, Y, W = rasgos_tabulares(arrs, pares_tr)
    m = W > 0
    mod = xgb.XGBRegressor(objective="reg:quantileerror", quantile_alpha=np.array(CUANTILES), n_estimators=500,
                           learning_rate=0.05, max_depth=7, subsample=0.8, colsample_bytree=0.8,
                           tree_method="hist", random_state=semilla, n_jobs=4)
    mod.fit(X[m], Y[m])
    return mod


def predecir_xgb(mod, arrs, pares):
    X, _, _ = rasgos_tabulares(arrs, pares)
    kq = np.sort(np.clip(mod.predict(X), 0, 1.5), axis=1)
    q = (kq * X[:, 2:3]).reshape(len(pares), M.H, 3)
    return M.tabla_larga(arrs, pares, q)
