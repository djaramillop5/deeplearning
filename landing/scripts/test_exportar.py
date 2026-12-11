"""Comprueba que src/data/generado.json tiene las cifras del diseño y nada que identifique una minigranja.

Correr: python -m pytest scripts/test_exportar.py
"""
import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
JSON = RAIZ / "src" / "data" / "generado.json"
PROHIBIDOS = RAIZ.parents[1] / "anonimato" / "terminos_prohibidos.txt"


@pytest.fixture(scope="module")
def d():
    return json.loads(JSON.read_text(encoding="utf-8"))


def r(v):
    return round(v, 1)


def test_escalera(d):
    esperado = {
        "Persistencia": (20.5, 21.4), "Climatología": (17.0, 17.7), "Referencia: entrenada con cada planta": (15.7, 14.4),
        "Historia + física": (15.7, 14.4), "+ clima": (14.5, 13.6), "+ satélite": (14.3, 13.5),
        "+ grafos": (14.3, 13.2), "Modelo final": (13.8, 12.9),
    }
    got = {f["modelo"]: (r(f["dia"]), r(f["intradia"])) for f in d["escalera"]}
    assert got == esperado
    assert [f["modelo"] for f in d["escalera"]] == list(esperado)


def test_escalas(d):
    e = {f["clave"]: r(f["valor"]) for f in d["escalas"]}
    assert e == {"planta_hora_sol": 13.8, "planta_hora_24h": 6.9, "portafolio_hora_sol": 7.1,
                 "portafolio_hora_24h": 3.5, "portafolio_dia": 7.6, "planta_dia": 14.5,
                 "planta_semana": 6.9, "proxima_hora": 10.6}


def test_cobertura(d):
    c = d["cobertura"]
    assert round(c["antes"] * 100) == 74 and round(c["despues"] * 100) == 79
    assert round(c["sin_fisica"] * 100) == 69 and round(c["con_fisica"] * 100) == 75


def test_controles(d):
    c = {f["clave"]: (r(f["con"]), r(f["sin"])) for f in d["controles"]}
    assert c == {"fisica": (14.5, 14.8), "xgboost": (14.5, 15.0), "datos_sole": (13.8, 13.8)}


def test_regiones(d):
    g = {f["region"]: (f["plantas"], r(f["modelo"]), r(f["clim"]), round(f["cobertura"] * 100)) for f in d["regiones"]}
    assert g["Todas"] == (238, 11.7, 14.0, 77)
    assert g["Andina"] == (70, 11.0, 13.0, 80)
    assert g["Caribe"] == (112, 11.9, 14.5, 77)
    assert g["Pacífico y Valle"] == (37, 11.9, 14.5, 74)
    assert g["Orinoquía"] == (19, 13.1, 14.4, 76)  # CSV: 13,15 (la guía decía 13,2)


def test_techo(d):
    t = {f["techo"]: (r(f["dia"]), r(f["intradia"]), round(f["cobertura"] * 100)) for f in d["techo"]}
    assert t == {"Diseño (PVsyst)": (14.6, 13.9, 76), "Calibrado con entrenamiento": (14.1, 13.6, 59),
                 "Toda la historia": (14.4, 13.7, 75)}


def test_departamentos(d):
    filas = d["departamentos"]
    assert len(filas) == 10 and sum(f["plantas"] for f in filas) == 45
    cesar = next(f for f in filas if f["depto"] == "Cesar")
    assert (cesar["plantas"], r(cesar["horaSol"]), r(cesar["hora24"]), r(cesar["semana"])) == (24, 13.9, 7.0, 6.0)
    assert d["resumenGaia"] == {"plantas": 45, "bajo10_24h": 45, "bajo10_semana": 39}


def test_mensual(d):
    m = {f["clave"]: (r(f["planta"]), None if f["portafolio"] is None else r(f["portafolio"])) for f in d["mensual"]}
    assert m == {"existente_0": (5.6, 2.3), "existente_1": (6.5, 2.8), "nueva_0": (6.8, 3.0),
                 "nueva_1": (6.6, 4.0), "pvsyst": (9.3, None), "clim_region": (8.1, None)}


def test_mapa(d):
    g = {f["region"]: (r(f["dia"]), r(f["mes"])) for f in d["mapaRegiones"]}
    assert g == {"Andina": (10.8, 5.0), "Pacífico y Valle": (11.6, 5.1), "Caribe": (12.4, 5.7), "Orinoquía": (12.4, 6.1)}
    assert d["diaMapa"] == {"fecha": "2026-09-26", "dentro": 215, "total": 235}


def test_semana(d):
    s = d["semana"]
    assert len(s) == 168
    assert all(p["p10"] <= p["p50"] <= p["p90"] for p in s)
    assert set(s[0]) == {"t", "p10", "p50", "p90", "real"}


def test_horizonte(d):
    h = d["horizonte"]
    assert [p["h"] for p in h] == [1, 2, 3, 4, 5, 6]
    assert all(p["final"] <= p["clima"] for p in h)


def test_json_valido_sin_nan():
    texto = JSON.read_text(encoding="utf-8")
    json.loads(texto, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))


def test_sin_identificadores(d):
    texto = JSON.read_text(encoding="utf-8")
    assert "GAIA" not in texto
    for t in PROHIBIDOS.read_text(encoding="utf-8").splitlines():
        t = t.strip()
        if t:
            assert t.lower() not in texto.lower(), t
