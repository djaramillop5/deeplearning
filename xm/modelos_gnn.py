"""Modelo espacio-temporal: historia de la planta + satélite + red de grafos de plantas vecinas + clima + física.

Variantes (todas con la física en la estructura, y = y_cs · k):
  sat_estructura   clima_estructura + nubosidad observada por satélite (GOES) en la historia de la planta.
  gnn_estructura   sat_estructura + atención sobre las K plantas vecinas (grafo por distancia).

Grafo: cada planta se conecta con sus K vecinas más cercanas a menos de RADIO_KM. Aristas con distancia y
dirección (seno y coseno del rumbo desde la planta a la vecina). Cada vecina aporta sus últimas LV horas de
[k, y_cs, nubosidad satelital a 15 km, día anómalo]; una LSTM compartida las codifica y una capa de atención
(con la arista y el estado de la planta objetivo) decide cuánto pesa cada vecina.
Supuesto operativo: la generación de las vecinas hasta la hora de emisión está disponible (telemetría en
tiempo real; Solé la tiene para sus plantas vía GAIA; para el resto de XM es un supuesto).
"""
import numpy as np
import pandas as pd

import modelos_xm as MX
import modelos as M

K_VEC = 8
RADIO_KM = 150
LV = 12
SAT = ["cf5", "cf15", "cf40"]
NWP = ["shortwave_radiation_ecmwf_ifs025", "cloud_cover_ecmwf_ifs025", "shortwave_radiation_gfs_seamless",
       "cloud_cover_gfs_seamless"]
ESP = ["sw_esp_media", "sw_esp_desv", "cc_esp_media", "cc_esp_desv"]
GRAFO = ("gnn_estructura", "gnn_nwp_estructura")
ESPACIO = ("sat_estructura",) + GRAFO


def agregar_nwp(a, g):
    """Pronósticos de ECMWF y GFS por separado y su desacuerdo (|ECMWF - GFS|) como entradas futuras."""
    v = g[NWP].values.astype("float32") / np.array([1000, 100, 1000, 100], "float32")
    falta = np.isnan(v).any(1, keepdims=True).astype("float32")
    v = np.nan_to_num(v)
    desac = np.abs(v[:, [0, 1]] - v[:, [2, 3]])
    esp = np.nan_to_num(g[ESP].values.astype("float32") / np.array([1000, 1000, 100, 100], "float32"))
    a["fut"]["clima_nwp"] = np.concatenate([a["fut"]["clima_estructura"], v, desac, esp, falta], 1).astype("float32")


def agregar_satelite(a, g):
    """Añade a la historia los rasgos satelitales (0 de noche o sin imagen + bandera de falta)."""
    s = g[SAT].values.astype("float32")
    falta = np.isnan(s).any(1, keepdims=True).astype("float32")
    a["sat"] = np.concatenate([np.nan_to_num(s), falta], 1)
    a["hist"]["sat"] = np.concatenate([a["hist"]["fisica"], a["sat"]], 1).astype("float32")
    a["nb"] = np.stack([a["k"], a["ycs"], a["sat"][:, 1], g.dia_anomalo.values.astype("float32")], 1).astype("float32")
    a["t0"] = pd.Timestamp(g.timestamp.iloc[0])


def construir_grafo(A, coords):
    """coords: DataFrame indexado por código con lat, lon. Guarda en cada arreglo sus vecinas y aristas."""
    cod = [c for c in A if c in coords.index]
    la, lo = np.radians(coords.loc[cod, "lat"].values), np.radians(coords.loc[cod, "lon"].values)
    d = 6371 * 2 * np.arcsin(np.sqrt(np.sin((la[:, None] - la[None]) / 2) ** 2 +
                                     np.cos(la[:, None]) * np.cos(la[None]) * np.sin((lo[:, None] - lo[None]) / 2) ** 2))
    rumbo = np.arctan2(np.sin(lo[None] - lo[:, None]) * np.cos(la[None]),
                       np.cos(la[:, None]) * np.sin(la[None]) - np.sin(la[:, None]) * np.cos(la[None]) * np.cos(lo[None] - lo[:, None]))
    np.fill_diagonal(d, np.inf)
    for i, c in enumerate(cod):
        orden = [j for j in np.argsort(d[i])[:K_VEC] if d[i, j] <= RADIO_KM]
        a = A[c]
        a["vec"] = []
        for j in orden:
            b = A[cod[j]]
            delta = int(round((a["t0"] - b["t0"]) / pd.Timedelta(hours=1)))   # índice en b = índice en a + delta
            a["vec"].append((b["nb"], delta, np.array([d[i, j] / 100, np.sin(rumbo[i, j]), np.cos(rumbo[i, j])], "float32")))


def clave(v):
    return {"sat_estructura": ("sat", "clima_estructura"), "gnn_estructura": ("sat", "clima_estructura"),
            "gnn_nwp_estructura": ("sat", "clima_nwp")}.get(v) or MX.clave(v)


def armar_lote(arrs, pares, variante):
    if variante not in ESPACIO:
        return MX._armar_lote_base(arrs, pares, variante)
    ch, cf = clave(variante)
    xh, xf, yt, xn, xe, xm = [], [], [], [], [], []
    for p, t0 in pares:
        a = arrs[p]
        xh.append(a["hist"][ch][t0 - M.L:t0])
        xf.append(a["fut"][cf][t0:t0 + M.H])
        yt.append(np.stack([a["y"][t0:t0 + M.H], a["w"][t0:t0 + M.H]], 1))
        if variante in GRAFO:
            n = np.zeros((K_VEC, LV, 4), "float32")
            e = np.zeros((K_VEC, 3), "float32")
            m = np.zeros((K_VEC,), "float32")
            for k, (nb, delta, arista) in enumerate(a.get("vec", [])):
                i0, i1 = t0 - LV + delta, t0 + delta
                if i0 >= 0 and i1 <= len(nb):
                    n[k] = nb[i0:i1]
                    e[k] = arista
                    m[k] = 1.0
            xn.append(n); xe.append(e); xm.append(m)
    x = [np.asarray(xh, "float32"), np.asarray(xf, "float32")]
    if variante in GRAFO:
        x += [np.asarray(xn), np.asarray(xe), np.asarray(xm)]
    return tuple(x), np.asarray(yt, "float32")


def construir_red(variante, unidades=64, fh=None, ff=None):
    import keras
    from keras import layers, ops
    xh = keras.Input((M.L, fh), name="historia")
    xf = keras.Input((M.H, ff), name="futuro")
    entradas = [xh, xf]
    _, h, c = layers.LSTM(unidades, return_state=True, name="codificador")(xh)
    zf = xf
    if variante in GRAFO:
        xn = keras.Input((K_VEC, LV, 4), name="vecinas")
        xe = keras.Input((K_VEC, 3), name="aristas")
        xm = keras.Input((K_VEC,), name="mascara")
        entradas += [xn, xe, xm]
        en = layers.TimeDistributed(layers.LSTM(32), name="codificador_vecinas")(xn)        # (B, K, 32)
        msg = layers.Dense(32, activation="relu", name="mensaje")(layers.Concatenate()([en, xe]))
        hq = layers.RepeatVector(K_VEC)(h)
        s = layers.Dense(1, name="puntaje")(layers.Dense(32, activation="tanh")(layers.Concatenate()([msg, hq])))[..., 0]
        s = s + (xm - 1.0) * 1e9                                                            # vecinas ausentes
        alfa = ops.softmax(s, axis=-1) * ops.minimum(ops.sum(xm, -1, keepdims=True), 1.0)
        ctx = ops.sum(msg * alfa[..., None], axis=1)                                        # (B, 32)
        zf = layers.Concatenate()([xf, layers.RepeatVector(M.H)(ctx)])
    z = layers.LSTM(unidades, return_sequences=True, name="decodificador")(zf, initial_state=[h, c])
    z = layers.Dense(32, activation="relu")(z)
    raw = layers.Dense(3, name="crudo")(z)
    a_, b_, c_ = raw[..., 0], raw[..., 1], raw[..., 2]
    ycs = xf[..., 0]
    k50 = M.K_MAX * ops.sigmoid(a_)
    k10 = k50 * ops.sigmoid(b_)
    k90 = k50 + (M.K_MAX - k50) * ops.sigmoid(c_)
    return keras.Model(entradas, ops.stack([k10 * ycs, k50 * ycs, k90 * ycs], -1), name=variante)


def instalar():
    MX._armar_lote_base = MX.armar_lote
    M.armar_lote = armar_lote


def entrenar(arrs, pares_tr, pares_va, variante, semilla=0, unidades=64, **kw):
    if variante not in ESPACIO:
        return MX.entrenar(arrs, pares_tr, pares_va, variante, semilla=semilla, unidades=unidades, **kw)
    x, _ = armar_lote(arrs, pares_tr[:2], variante)
    red = construir_red(variante, unidades=unidades, fh=x[0].shape[-1], ff=x[1].shape[-1])
    return M.entrenar(arrs, pares_tr, pares_va, variante, semilla=semilla, modelo=red, **kw)
