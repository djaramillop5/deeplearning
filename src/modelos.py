"""Ventanas de datos, redes globales (3 variantes) y referencia XGBoost.

Variantes de red (misma arquitectura codificador-decodificador LSTM, distinta física):
  - sin_fisica:        la red solo ve energía pasada y la hora/día del año; aprende el sol desde cero.
  - fisica_entrada:    además recibe la curva de cielo despejado (pasada y futura) y el índice k.
  - fisica_estructura: mismas entradas, pero la salida se construye como  y = y_cs × k(cuantil),
                       con k acotado en [0, 1.2]: de noche da 0 y nunca supera el máximo físico.
Todas entregan P10, P50 y P90 sin cruces (P10 <= P50 <= P90).
"""
from __future__ import annotations

import os

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import numpy as np
import pandas as pd

from protocolo import CUANTILES, H, UMBRAL_SOL, indice_cs

L = 48                     # horas de historia (incluye la misma hora de ayer)
K_MAX = 1.2
VARIANTES = ("sin_fisica", "fisica_entrada", "fisica_estructura")


# ----------------------------------------------------------------------------- arreglos

def arreglos_planta(g: pd.DataFrame) -> dict:
    """Convierte la serie de una planta en matrices alineadas por hora."""
    g = g.sort_values("timestamp").reset_index(drop=True)
    hora = g.hora.values
    doy = g.doy.values
    y = g.y.fillna(0).values.astype("float32")
    ycs = g.y_cs.values.astype("float32")
    k = indice_cs(g).fillna(0).values.astype("float32")
    anom = g.dia_anomalo.values.astype("float32")
    sh, ch = np.sin(2 * np.pi * hora / 24), np.cos(2 * np.pi * hora / 24)
    sd, cd = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)
    elev = np.clip(g.elevacion.fillna(0).values / 90.0, -1, 1)
    w = ((~g.dia_anomalo.values) & g.y.notna().values).astype("float32")
    hist = {
        "sin_fisica": np.stack([y, sh, ch, anom], 1),
        "fisica": np.stack([y, k, ycs, sh, ch, anom], 1),
    }
    fut = {
        "sin_fisica": np.stack([sh, ch, sd, cd], 1),
        "fisica": np.stack([ycs, elev, sh, ch, sd, cd], 1),
    }
    return {"g": g, "y": y, "w": w, "ycs": ycs, "hist": hist, "fut": fut,
            "hora": hora, "ts": pd.DatetimeIndex(g.timestamp)}


def clave(variante: str) -> str:
    return "sin_fisica" if variante == "sin_fisica" else "fisica"


def indices_emision(a: dict, ini, fin, horas=None) -> np.ndarray:
    """Índices t0 válidos con historia completa y cuyo horizonte cae dentro de [ini, fin]."""
    ts = pd.DatetimeIndex(a["ts"])
    n = len(ts)
    i = np.arange(L, n - H + 1)
    ok = (ts[i] >= ini) & (ts[i + H - 1] <= fin)
    if horas is not None:
        ok &= np.isin(a["hora"][i], horas)
    return i[ok]


def armar_lote(arrs: list[dict], pares: np.ndarray, variante: str):
    """pares: matriz (n, 2) con (índice de planta, t0). Devuelve entradas y objetivo [y, w]."""
    c = clave(variante)
    xh, xf, yt = [], [], []
    for p, t0 in pares:
        a = arrs[p]
        xh.append(a["hist"][c][t0 - L:t0])
        xf.append(a["fut"][c][t0:t0 + H])
        yt.append(np.stack([a["y"][t0:t0 + H], a["w"][t0:t0 + H]], 1))
    return (np.asarray(xh, "float32"), np.asarray(xf, "float32")), np.asarray(yt, "float32")


def pares_de(arrs, ini, fin, horas=None) -> np.ndarray:
    out = [np.stack([np.full(len(ix), p), ix], 1) for p, a in enumerate(arrs)
           if len(ix := indices_emision(a, ini, fin, horas))]
    return np.concatenate(out) if out else np.zeros((0, 2), int)


# ----------------------------------------------------------------------------- redes

def construir_red(variante: str, unidades: int = 64, arquitectura: str = "lstm"):
    import keras
    from keras import layers, ops

    fh = 4 if variante == "sin_fisica" else 6
    ff = 4 if variante == "sin_fisica" else 6
    xh = keras.Input((L, fh), name="historia")
    xf = keras.Input((H, ff), name="futuro")

    if arquitectura == "lstm":
        _, h, c = layers.LSTM(unidades, return_state=True, name="codificador")(xh)
        z = layers.LSTM(unidades, return_sequences=True, name="decodificador")(xf, initial_state=[h, c])
    else:  # transformer: atención del futuro sobre la historia
        eh = layers.Dense(unidades)(xh) + layers.Embedding(L, unidades)(ops.arange(L))
        ef = layers.Dense(unidades)(xf) + layers.Embedding(H, unidades)(ops.arange(H))
        for _ in range(2):
            a = layers.MultiHeadAttention(4, unidades // 4, dropout=0.1)(eh, eh)
            eh = layers.LayerNormalization()(eh + a)
            eh = layers.LayerNormalization()(eh + layers.Dense(unidades, activation="relu")(eh))
        a = layers.MultiHeadAttention(4, unidades // 4, dropout=0.1)(ef, ef)
        ef = layers.LayerNormalization()(ef + a)
        a = layers.MultiHeadAttention(4, unidades // 4, dropout=0.1)(ef, eh)
        z = layers.LayerNormalization()(ef + a)
    z = layers.Dense(32, activation="relu")(z)
    raw = layers.Dense(3, name="crudo")(z)
    a_, b_, c_ = raw[..., 0], raw[..., 1], raw[..., 2]
    if variante == "fisica_estructura":
        ycs = xf[..., 0]
        k50 = K_MAX * ops.sigmoid(a_)
        k10 = k50 * ops.sigmoid(b_)
        k90 = k50 + (K_MAX - k50) * ops.sigmoid(c_)
        out = ops.stack([k10 * ycs, k50 * ycs, k90 * ycs], -1)
    else:
        y50 = ops.softplus(a_)
        y10 = y50 * ops.sigmoid(b_)
        y90 = y50 + ops.softplus(c_)
        out = ops.stack([y10, y50, y90], -1)
    modelo = keras.Model([xh, xf], out, name=f"{arquitectura}_{variante}")
    return modelo


def perdida_cuantiles(y_true, y_pred):
    from keras import ops
    y, w = y_true[..., 0:1], y_true[..., 1:2]
    tau = ops.convert_to_tensor(np.array(CUANTILES, "float32"))
    d = y - y_pred
    pb = ops.maximum(tau * d, (tau - 1) * d)
    return ops.sum(pb * w) / (ops.sum(w) * len(CUANTILES) + 1e-6)


class Lotes:
    """Generador de lotes aleatorios (PyDataset) a partir de pares (planta, t0)."""

    def __new__(cls, arrs, pares, variante, tam=256, pasos=None, mezclar=True, semilla=0):
        import keras

        class _L(keras.utils.PyDataset):
            def __init__(s):
                super().__init__()
                s.rng = np.random.default_rng(semilla)
                s.orden = np.arange(len(pares))
                s.pasos = pasos or int(np.ceil(len(pares) / tam))
                s.on_epoch_end()

            def __len__(s):
                return s.pasos

            def on_epoch_end(s):
                if mezclar:
                    s.rng.shuffle(s.orden)

            def __getitem__(s, i):
                j = s.orden[(i * tam) % len(pares):(i * tam) % len(pares) + tam]
                return armar_lote(arrs, pares[j], variante)

        return _L()


def entrenar(arrs, pares_tr, pares_va, variante, semilla=0, arquitectura="lstm", epocas=25,
             pasos=100, lr=1e-3, paciencia=4, modelo=None, verbose=0, tam=512, respaldo=None):
    import keras
    keras.utils.set_random_seed(semilla)
    if modelo is None:
        modelo = construir_red(variante, arquitectura=arquitectura)
    modelo.compile(keras.optimizers.Adam(lr, clipnorm=1.0), loss=perdida_cuantiles)
    tr = Lotes(arrs, pares_tr, variante, tam=tam, pasos=min(pasos, int(np.ceil(len(pares_tr) / tam))), semilla=semilla)
    va = armar_lote(arrs, pares_va, variante) if len(pares_va) else None
    cb = [keras.callbacks.EarlyStopping(patience=paciencia, restore_best_weights=True,
                                        monitor="val_loss" if va else "loss")]
    if respaldo:   # guarda el estado al final de cada época; si el proceso se corta, retoma desde ahí
        cb.append(keras.callbacks.BackupAndRestore(str(respaldo)))
    hist = modelo.fit(tr, validation_data=va, epochs=epocas, callbacks=cb, verbose=verbose)
    return modelo, hist.history


def predecir(modelo, arrs, pares, variante, tam=2048) -> pd.DataFrame:
    """Devuelve tabla larga: planta, t0, h, timestamp objetivo y cuantiles."""
    if len(pares) == 0:
        return pd.DataFrame()
    outs = []
    for i in range(0, len(pares), tam):
        x, _ = armar_lote(arrs, pares[i:i + tam], variante)
        outs.append(modelo.predict(x, verbose=0))
    q = np.concatenate(outs)                      # (n, H, 3)
    return tabla_larga(arrs, pares, q)


def tabla_larga(arrs, pares, q) -> pd.DataFrame:
    n = len(pares)
    p_idx = np.repeat(pares[:, 0], H)
    t0 = np.repeat(pares[:, 1], H)
    h = np.tile(np.arange(1, H + 1), n)
    tobj = t0 + h - 1
    filas = []
    for p in np.unique(p_idx):
        m = p_idx == p
        g = arrs[p]["g"]
        o = g.loc[tobj[m], ["project_id", "timestamp", "fecha", "hora", "y", "y_cs", "dia_anomalo"]].reset_index(drop=True)
        o["h"] = h[m]
        o["hora_emision"] = arrs[p]["hora"][t0[m]]
        qq = q.reshape(-1, 3)[m]
        o["p10"], o["p50"], o["p90"] = qq[:, 0], qq[:, 1], qq[:, 2]
        filas.append(o)
    return pd.concat(filas, ignore_index=True)


# ----------------------------------------------------------------------------- XGBoost

def rasgos_tabulares(arrs, pares) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Rasgos por (emisión, horizonte) para XGBoost: persistencias de k, medias recientes y física."""
    X, Y, W = [], [], []
    for p, t0 in pares:
        a = arrs[p]
        k = a["hist"]["fisica"][:, 1]
        kh = k[t0 - L:t0]
        sol = a["ycs"][t0 - L:t0] > UMBRAL_SOL
        m24 = kh[-24:][sol[-24:]].mean() if sol[-24:].any() else 0.0
        m72 = kh[sol].mean() if sol.any() else 0.0
        ult = kh[sol][-1] if sol.any() else 0.0
        for h in range(1, H + 1):
            t = t0 + h - 1
            k24 = k[t - 24] if t - 24 < t0 else k[t - 48]
            f = a["fut"]["fisica"][t]
            X.append([h, a["hora"][t], f[0], f[1], f[4], f[5], k24, k[t - 48], m24, m72, ult])
            Y.append(a["y"][t] / a["ycs"][t] if a["ycs"][t] > UMBRAL_SOL else 0.0)
            W.append(a["w"][t] * (a["ycs"][t] > UMBRAL_SOL))
    return np.asarray(X, "float32"), np.clip(np.asarray(Y, "float32"), 0, 1.5), np.asarray(W, "float32")


def entrenar_xgb(arrs, pares_tr, semilla=0, max_pares=40000):
    import xgboost as xgb
    rng = np.random.default_rng(semilla)
    if len(pares_tr) > max_pares:
        pares_tr = pares_tr[rng.choice(len(pares_tr), max_pares, replace=False)]
    X, Y, W = rasgos_tabulares(arrs, pares_tr)
    m = W > 0
    mod = xgb.XGBRegressor(objective="reg:quantileerror", quantile_alpha=np.array(CUANTILES),
                           n_estimators=400, learning_rate=0.05, max_depth=6, subsample=0.8,
                           colsample_bytree=0.8, tree_method="hist", random_state=semilla, n_jobs=8)
    mod.fit(X[m], Y[m])
    return mod


def predecir_xgb(mod, arrs, pares) -> pd.DataFrame:
    X, _, _ = rasgos_tabulares(arrs, pares)
    kq = np.sort(np.clip(mod.predict(X), 0, 1.5), axis=1)     # (n*H, 3), ordenado = sin cruces
    ycs = X[:, 2:3]
    q = (kq * ycs).reshape(len(pares), H, 3)
    return tabla_larga(arrs, pares, q)
