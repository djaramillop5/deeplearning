"""Construye y ejecuta el notebook final del proyecto: notebook/Proyecto_Final_Completo.ipynb.
Carga resultados guardados (los entrenamientos tardan horas; el notebook explica cómo reproducirlos)."""
import os
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

RAIZ = Path(__file__).resolve().parents[1]
NB = RAIZ / "notebook" / "Proyecto_Final_Completo.ipynb"
KERNEL = os.environ.get("KERNEL", "python3")   # kernel de Jupyter con requirements.txt instalado
celdas = []


def md(t):
    celdas.append(nbf.v4.new_markdown_cell(t.strip("\n")))


def py(t):
    celdas.append(nbf.v4.new_code_cell(t.strip("\n")))


md(r"""
# Un pronóstico para todas las plantas

**Pronóstico probabilístico de generación solar con física, clima, satélite y red de grafos, evaluado en plantas que el modelo nunca vio**

Proyecto final · Deep Learning 2026-2 · Universidad Nacional de Colombia · Grupo 14

**Integrantes:** Maria del Pilar Mira · Brahian Serna · Daniel Jaramillo · Mariana Osorio Mejía · Cristian Josue Espinal Maya

---

**Resumen.** Un solo modelo de deep learning, entrenado con 239 plantas solares de todo el país (datos públicos de XM), pronostica la energía horaria de 32 minigranjas de Solé que **nunca vio**, usando solo su diseño (PVsyst) y su ubicación. Su error del día siguiente es de **13,8 %** de la potencia AC por hora de sol, frente a 15,7 % de un modelo de referencia entrenado con la historia de cada planta. Para el portafolio el error es de **3,5 %** por hora (convención de 24 horas). Un modelo complementario pronostica la **energía del mes** con 5,6 % de error por planta y 2,3 % para el portafolio.

**Contenido**
1. Problema, objetivo y preguntas
2. Datos y su verificación
3. Física: el techo de cielo despejado
4. Modelos
5. Protocolo de evaluación
6. Resultados: modelo de referencia, cuánto aporta cada pieza, escalas, horizonte, por planta y región, mapas, calibración, fuga de información y pronóstico mensual
7. Conclusiones, limitaciones y trabajo futuro
8. Cómo reproducir
""")

py(r"""
import os
from pathlib import Path
import json, inspect, sys
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from IPython.display import Image, display, Markdown
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30)
RAIZ = Path("..").resolve()
XM = RAIZ / "xm"; RES = XM / "resultados"; FIG = XM / "figuras"
sys.path.insert(0, str(RAIZ / "src")); sys.path.insert(0, str(XM))
def fig(nombre, ancho=1000):
    display(Image(filename=str(nombre), width=ancho))
""")

md(r"""
## 1. Problema, objetivo y preguntas

Una planta solar necesita saber cuánta energía generará mañana y en las próximas horas: para operar, detectar fallas y comercializar la energía. Hay cuatro obstáculos:

- **Un modelo por planta no escala.** Una planta recién conectada no tiene historia para entrenar el suyo.
- **En el Caribe las nubes cambian en minutos.** La nubosidad de una hora se parece poco a la de la siguiente (correlación ~0,5).
- **El pronóstico del tiempo es débil hora a hora.** Distingue días buenos de malos (correlación diaria 0,53), pero no ubica la nube en la hora.
- **Un solo número no basta.** Hace falta un rango P10–P90 que acierte el 80 % de las veces.

**Objetivo.** Un solo modelo que pronostique la energía horaria de cualquier planta solar de Colombia, con P10, P50 y P90 calibrados, y medir cuánto aporta cada fuente de información.

**Preguntas**
1. ¿Un modelo entrenado con otras plantas pronostica una planta nueva tan bien como uno que ya la conoce?
2. ¿Qué aporta cada pieza: física, clima de la víspera, satélite y plantas vecinas? ¿Hace falta deep learning o basta XGBoost?
3. ¿El rango P10–P90 es confiable fuera de lo visto al entrenar?

**El reto.** La forma directa de pronosticar una planta es entrenar un modelo con su propia historia. Ese enfoque tiene dos problemas que este proyecto resuelve:
- no sirve para una planta nueva, que todavía no tiene historia. Lo usamos como **modelo de referencia**: una LSTM con física entrenada con las 29 minigranjas de Solé, sin clima;
- es fácil medirlo mal: si la escala de cada planta se calibra con toda su historia, incluidas las fechas de prueba, el error se ve menor de lo real.

**Lo que construye este proyecto:** un solo modelo, entrenado con 239 plantas de todo el país, que pronostica plantas que nunca vio a partir de su diseño PVsyst. Le agrega el clima de la víspera, el satélite y las plantas vecinas; corrige la fuga; recalibra el rango P10–P90, y suma un modelo para la energía del mes.
""")

md(r"""
## 2. Datos y su verificación

| Fuente | Qué aporta |
|---|---|
| XM (API pública) | Generación horaria (kWh) de las plantas solares del país, 2022–2026 |
| PARATEC (XM) | Ubicación y capacidad pública de cada planta |
| GAIA (medidores de frontera de Solé) | Verificación de los datos de XM y cruce con los proyectos de Solé |
| Informes PVsyst (Drive de Solé) | Diseño de 32 minigranjas: kWp, kWac, seguidor o fijo, pérdidas y E_Grid mensual |
| Open-Meteo | Pronóstico emitido la víspera: radiación, nubosidad, temperatura, humedad y lluvia; ECMWF y GFS por separado |
| GOES-16/19 (NOAA, AWS) | Máscara de nubes de 2 km → fracción nublada a 5, 15 y 40 km de cada planta |
| NOAA CPC | Índice de El Niño (ONI) para el pronóstico mensual |
""")

py(r"""
pl = pd.read_csv(XM / "datos" / "plantas_xm.csv")
utiles = pl[pl.excluida.fillna("").eq("")]
print(f"Plantas solares de XM con ubicación: {len(pl)} · útiles para el estudio: {len(utiles)}")
print("Motivos de exclusión:", pl.excluida.fillna("").replace("", "útil").value_counts().to_dict())
display(utiles.groupby("region").agg(plantas=("codigo", "size"), de_sole=("sole_id", lambda s: s.notna().sum()),
                                     seguidor=("geometria_cal", lambda s: (s == "tracker").sum())))
""")

md(r"""
### 2.1 ¿Los datos de XM son reales? Verificación contra la medición de frontera de Solé

Se descargó de XM la generación de las 29 minigranjas y se comparó hora a hora con la energía exportada que registra GAIA. Las 29 coinciden exactamente. Las únicas diferencias son de 1 a 4 kWh al amanecer, por el consumo propio de la planta.
""")

py(r"""
v = pd.read_csv(XM / "datos" / "verificacion_xm_vs_sole.csv")
print(f"Correlación horaria: mín {v['corr'].min():.4f} · energía XM / Solé: {v.energia_xm_sobre_sole.min():.4f}–{v.energia_xm_sobre_sole.max():.4f}")
display(v[["project_id", "codigo_xm", "nombre_xm", "dias_comunes", "corr", "energia_xm_sobre_sole", "pct_horas_dif_menor_1kwh"]].head(10))
g = pd.read_csv(XM / "datos" / "gaia_xm.csv")
ok = g[g.estado.eq("ok") & g["corr"].gt(0.99)]
print(f"Fronteras de GAIA: {len(g)} · con energía: {g.estado.eq('ok').sum()} · cruce exacto con XM: {len(ok)} · con proyecto en Sun Factory: {ok.project_id.notna().sum()}")
""")

md(r"""
### 2.2 Diseño de las minigranjas (PVsyst)

Del informe PVsyst de cada minigranja se tomaron la simulación del **año 1** y **E_Grid**, que es la energía que llega a la red de media tensión. Dos minigranjas resultaron de **estructura fija** y no con seguidor: La Mesa y El Olimpo, en Santander.
""")

py(r"""
f = XM / "datos" / "diseno_sole.csv"   # privado de Solé: no está en el repositorio
if f.exists():
    dis = pd.read_csv(f)
    display(dis[["project_id", "kwp", "kwac", "dc_ac", "seguidor", "inclinacion_fija", "bifacial", "suciedad_pct", "prod_especifica_kwh_kwp"]].describe(include="all").T[["count", "mean", "min", "max"]].round(2))
    print("Estructura fija:", dis[~dis.seguidor].project_id.tolist())
else:
    print("La tabla de diseño PVsyst es privada de Solé y no está en el repositorio.")
""")

md(r"""
### 2.3 Clima de la víspera y satélite

- **Clima.** Se usa el pronóstico que existía la víspera (Open-Meteo *Previous Runs*, variables `*_previous_day1`), tanto para entrenar como para probar. Así no se usa información del futuro. Las celdas son de 0,25° (~28 km).
- **Validación del clima.** Los días que el pronóstico daba como "muy nublados", la planta produjo el 52 % de su máximo; los "muy despejados", el 73 %. La correlación diaria, quitando la estación, es 0,53.
- **Satélite.** De la máscara de nubes de GOES (ABI-L2-ACMF, 2 km) se leyó por HTTP solo el recorte de Colombia: unas 13.000 imágenes, una por hora de luz entre febrero de 2024 y noviembre de 2026. Para cada planta se calcula la fracción nublada a 5, 15 y 40 km.
""")

py(r"""
sat = pd.concat(pd.read_parquet(f) for f in sorted((XM / "datos" / "satelite").glob("*.parquet")))
print(f"Imágenes satelitales procesadas: {sat.t_utc.nunique():,} · registros planta-hora: {len(sat):,}")
ej = sat[sat.codigo == "4S7E"].sort_values("t_utc").tail(13)[["t_utc", "cf5", "cf15", "cf40"]]
print("Ejemplo: El Son (Valledupar), último día de la serie (UTC):"); display(ej.round({"cf5": 2, "cf15": 2, "cf40": 2}))
""")

md(r"""
## 3. Física: el techo de cielo despejado

Con `pvlib` se calcula, hora a hora, la irradiancia de cielo despejado (modelo Ineichen) sobre el plano de los paneles, con seguidor de un eje o estructura fija. El techo de cada planta es:

$$y_{cs}(t) = \min\big(s \cdot \mathrm{POA}_{cs}(t)/1000,\; c\big)$$

- $s$ es la pendiente: relación DC/AC multiplicada por la eficiencia.
- $c$ es el recorte del inversor.

Cómo se obtienen $s$ y $c$:
- **Minigranjas de Solé (plantas nuevas):** $s$ y $c$ salen **solo del diseño PVsyst**. Un factor de 1,076, estimado dejando fuera la propia planta, los lleva a la misma definición de envolvente que usan las demás.
- **Resto de plantas:** $s$, $c$ y la geometría se calibran **solo con datos de entrenamiento**, hasta junio de 2026.

La red no predice la energía directamente sino $k = y / y_{cs}$, con $k \in [0; 1{,}2]$. Así nunca da potencias imposibles ni producción de noche.
""")

py(r"""
import preparar_xm
print(inspect.getsource(preparar_xm.poa_horaria))
""")

md(r"""
## 4. Modelos

| Modelo | Entradas |
|---|---|
| Persistencia | La curva de ayer |
| Climatología | Cuantiles de *k* por hora y mes en entrenamiento |
| XGBoost de cuantiles | Mismas variables que la red con clima |
| LSTM historia + física | 48 h de historia de la planta y física en la estructura |
| + clima | Pronóstico de la víspera (7 variables) y variables del sitio |
| + satélite | Fracción nublada a 5, 15 y 40 km en la historia |
| + red de grafos | Atención sobre las 8 plantas vecinas a menos de 150 km |
| **Modelo final** | Todo lo anterior + ECMWF y GFS por separado, su desacuerdo y el contexto espacial del pronóstico (60 km) |

Arquitectura del modelo final:
1. **Codificador:** una LSTM recorre las 48 horas de historia de la planta (generación, *k*, techo y satélite).
2. **Red de grafos:** cada planta vecina se codifica con una LSTM compartida sobre sus últimas 12 horas. Una capa de atención, que usa la distancia y el rumbo de la arista y el estado de la planta objetivo, pondera a las vecinas.
3. **Decodificador:** una LSTM recorre las 24 horas futuras con la física, el clima y el contexto de las vecinas.
4. **Salida:** los cuantiles $k_{10} \le k_{50} \le k_{90}$, garantizados por construcción y multiplicados por el techo.

La pérdida es pinball (cuantiles).
""")

py(r"""
import modelos_gnn as MG
print(inspect.getsource(MG.construir_red))
""")

py(r"""
import os
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
import keras
ruta = RES / "modelos" / "xm_sin_sole_gnn_nwp_estructura_e80_s0.keras"
try:
    red = keras.saving.load_model(ruta, compile=False, safe_mode=False)
    print("Modelo final entrenado (semilla 0), cargado de", ruta.name)
except Exception as e:
    print("No se pudo cargar el modelo guardado:", type(e).__name__, "· se reconstruye la arquitectura")
    red = MG.construir_red("gnn_nwp_estructura", unidades=64, fh=10, ff=28)
print("Entradas:", [tuple(i.shape) for i in red.inputs])
red.summary()
""")

md(r"""
## 5. Protocolo de evaluación

- **Partición temporal:** entrenamiento hasta el 30 de junio de 2026, validación en julio y agosto, prueba del 1 de septiembre al 8 de noviembre de 2026.
- **Plantas nunca vistas:** las 32 minigranjas de Solé quedan **fuera del entrenamiento** y su techo sale solo del diseño. Las demás plantas se evalúan en prueba temporal.
- **Tareas:**
  - día siguiente: emisión a las 00:00 para las 24 horas siguientes;
  - dentro del día: emisiones de 06:00 a 15:00 para las 1 a 6 horas siguientes.
- **Métricas:** error absoluto medio en % de la potencia AC, en horas de sol y días sin fallas. También la mejora sobre la persistencia, la pérdida pinball, la cobertura del rango P10–P90 y el error de la energía del día.
- **Calibración:** recalibración conforme adaptativa, con ventana de los 30 días previos.
- **Hiperparámetros, elegidos con validación:** hasta 80 épocas con parada temprana (paciencia 8). La red de 128 unidades no mejoró a la de 64.
- **Semillas:** 2–3 por modelo, promediadas.
""")

py(r"""
import re
log = (RES / "log_xm.txt").read_text(encoding="utf-8").splitlines()
filas = [re.search(r"(xm_\w+) (\S+) s(\d): (\d+) épocas, val=([\d.]+)", l) for l in log]
val = pd.DataFrame([m.groups() for m in filas if m], columns=["experimento", "modelo", "semilla", "epocas", "val_pinball"])
val["val_pinball"] = val.val_pinball.astype(float)
display(val[val.experimento == "xm_sin_sole"].groupby("modelo").val_pinball.agg(["mean", "min", "count"]).sort_values("mean").round(5))
""")

md(r"""
## 6. Resultados

### 6.1 El modelo de referencia (entrenado con las 29 minigranjas, sin clima)

El modelo de referencia se entrena con la historia de las 29 minigranjas de Solé, sin clima. Con él se comprobó que:
- la física en la estructura de la red mejoró la generalización a plantas nuevas;
- la física fue decisiva con pocos datos;
- el rango P10–P90 se quedó corto en la temporada de lluvias.

Error en % de la potencia **DC**.
""")

py(r"""
r0 = pd.read_csv(RAIZ / "resultados" / "metricas_resumen.csv")
t0 = r0[(r0.tarea == "dia_siguiente") & (r0.calibracion == "original")].pivot_table(index="modelo", columns="tipo", values="MAE_pct_kwp_mean")
display(t0.round(2))
fig(RAIZ / "figuras" / "08_pocos_datos.png", 700)
""")

md(r"""
### 6.2 Cuánto aporta cada pieza (29 minigranjas que el modelo nunca vio)

Se compara en las **mismas horas** con las predicciones del modelo de referencia. Por eso esta tabla usa 29 plantas, que son las que tiene el modelo de referencia. Sus predicciones se pasaron de kWp a kWac con el diseño de cada planta. En la tabla, `principal_temporal` es el modelo de referencia y `principal_planta_nueva` es ese mismo modelo probado en plantas que no vio. Error en % de la potencia **AC**.
""")

py(r"""
s = pd.read_csv(RES / "metricas_sole.csv")
s["clave"] = s.tarea + "|" + s.experimento + "|" + s.modelo
ens = set(s[s.semilla == "ensamble"].clave)
k = s[((s.semilla == "ensamble") | (~s.clave.isin(ens) & (s.semilla == "s0"))) & (s.calibracion == "original")]
tabla = k.pivot_table(index=["experimento", "modelo"], columns="tarea", values="MAE_pct_kwp").sort_values("dia_siguiente")
display(tabla.round(2))
fig(FIG / "x01_escalera_mejoras.png")
""")

md(r"""
Lo que muestra la tabla:
- **El modelo final**, que nunca vio las minigranjas, baja el error del día siguiente de 15,7 % a 13,8 % frente al modelo de referencia, que sí las conocía.
- **Entrenar también con las minigranjas** de Solé (`xm_con_sole`) no mejora: también da 13,8 %.
- **Con las mismas variables, la LSTM le gana a XGBoost:** 14,5 % frente a 15,0 %.
- **Sin física el error sube** aun con clima: de 14,5 % a 14,8 %.
""")

md(r"""
### 6.3 El error depende de la escala

Dos convenciones de medida:
- **Solo horas de sol:** la más exigente; es la que usamos.
- **24 horas:** incluye las horas de noche, donde el error es cero. La usan muchos artículos.

El portafolio suma todas las minigranjas. Las nubes no tapan todas las plantas a la vez, así que los errores se compensan.
""")

py(r"""
e = pd.read_csv(RES / "metricas_escalas.csv")
display(e.set_index(["experimento", "modelo"]).sort_values("planta_hora_sol").round(2).head(8))
fig(FIG / "x02_escalas.png", 900)
""")

md("### 6.4 Pronóstico dentro del día: error por horizonte")
py('fig(FIG / "x03_horizonte.png", 800)')

md(r"""
### 6.5 Por planta y por región

Todas las plantas de GAIA con datos suficientes: 32 minigranjas de Solé nunca vistas más 13 plantas de GAIA que estuvieron en el entrenamiento.
""")

py(r"""
pp = pd.read_csv(RES / "metricas_por_planta_final.csv", index_col=0)
g = pp[pp.gaia | pp["solé"]]
print(f"Plantas de GAIA: {len(g)} · bajo 10 % por hora (24 h): {(g.hora_24h < 10).sum()} · energía de la semana bajo 10 %: {(g.semana < 10).sum()} · bajo 10 % por hora de sol: {(g.hora_sol < 10).sum()}")
display(g.groupby("depto")[["hora_sol", "hora_24h", "dia", "semana"]].median().round(1).assign(plantas=g.groupby("depto").size()).sort_values("hora_sol"))
fig(FIG / "x04_regiones.png", 750)
""")

md(r"""
### 6.6 Mapas: dónde se pronostica mejor y cómo se ve un pronóstico

Coordenadas públicas de XM (PARATEC). Las minigranjas de Solé están marcadas con un círculo negro.
- **El Caribe es la región más difícil:** nubes convectivas y la temporada de lluvias.
- **La región Andina y el Valle se pronostican mejor**, tanto día a día como mes a mes.
""")

py(r"""
fig(FIG / "x06_mapa_calidad.png", 1100)
mp = pd.read_csv(RES / "mapa_por_planta.csv", index_col=0)
display(mp.groupby("region")[["error_dia", "ancho_rango", "cobertura", "error_mes"]].median().round(2))
""")

md(r"""
Pronóstico real del 26 de septiembre de 2026, emitido la víspera para 235 plantas. Es el día de prueba con más contraste entre regiones:
- la costa de Córdoba, Sucre y Bolívar amaneció más nublada de lo pronosticado;
- ahí cayeron casi todas las plantas que quedaron fuera del rango P10–P90.
""")
py('fig(FIG / "x07_mapa_pronostico.png", 1100)')

md("### 6.7 Calibración del rango P10–P90")
py(r"""
c = s[(s.experimento == "xm_sin_sole") & s.semilla.isin(["ensamble", "s0"])].pivot_table(index=["modelo", "tarea"], columns="calibracion", values="cobertura_80")
display(c.loc[[i for i in c.index if i[0] in ("gnn_nwp_estructura_e80", "clima_estructura_e80", "fisica_estructura_e80", "sin_fisica", "climatologia")]].round(3))
""")

md(r"""
### 6.8 ¿El diseño basta? Techo por diseño frente a techo calibrado con datos

Mismo modelo, tres formas de calcular el techo de las minigranjas:
1. **Solo con el diseño PVsyst**, que es lo que tendría una planta nueva.
2. **Con datos hasta junio de 2026.**
3. **Con toda la historia**, como hacía el trabajo con XM. Esto incluye la prueba, así que es una fuga de información.
""")
py('display(pd.read_csv(RES / "fuga_techo.csv")[["tarea", "modelo", "techo", "n_horas", "MAE_pct_kwp", "cobertura_80"]].round(2))')
md(r"""
Cómo leer la tabla:
- **El diseño casi alcanza a los datos.** El techo por diseño (`y_cs`) queda a 0,2 puntos del techo calculado con toda la historia de la planta (`y_cs_cal_todo`). Una planta nueva se puede pronosticar con su PVsyst.
- **La cobertura de 59 % de `y_cs_cal_train` no es real.** Seis minigranjas empezaron después de junio de 2026 y no tienen datos de entrenamiento para calibrar su techo, así que esa versión queda incompleta para ellas. El diseño sí cubre a todas.
""")

md(r"""
### 6.9 Ejemplo: una semana de pronóstico para una minigranja nunca vista
""")
py('fig(FIG / "x05_abanico.png", 1000)')

md(r"""
### 6.10 Pronóstico mensual

Modelo complementario que pronostica la **energía de cada mes** de cada planta, con P10, P50 y P90.

- **Modelo:** XGBoost de cuantiles, porque con unos 5.400 meses-planta no hay datos suficientes para una red.
- **Qué pronostica:** *k* del mes, que se multiplica por la energía de cielo despejado del mes (física).
- **Variables:**
  - la historia mensual de la planta;
  - la climatología y la anomalía de su región;
  - el diseño PVsyst;
  - el índice de El Niño (ONI): el último publicado al emitir el pronóstico.
- **Validación:** con origen móvil, de julio de 2025 a noviembre de 2026.
- **Qué energía se mide:** la de los días válidos, sin fallas.
""")
py(r"""
mm = pd.read_csv(RES / "mensual" / "metricas_mensuales.csv")
display(mm[mm.grupo == "sole"][["lead", "escenario", "meses_planta", "modelo_mediana", "cobertura_80", "portafolio_mediana",
                                 "ref_diseno_mediana", "ref_clim_region_mediana", "ref_mismo_mes_anio_ant_mediana"]].round(2))
fig(FIG / "x08_mensual.png", 1000)
""")
md(r"""
El gráfico muestra la energía **promedio por minigranja**. La suma del portafolio sube con el tiempo porque van entrando plantas nuevas, no por el clima.
""")

md(r"""
## 7. Conclusiones

1. **Un solo modelo sirve para todas las plantas, incluso las que nunca vio.** Entrenado con plantas de otros dueños y regiones, pronostica las minigranjas de Solé mejor que un modelo de referencia entrenado con ellas: 13,8 % frente a 15,7 %. Agregar los datos de Solé no lo mejora.
2. **Una planta que todavía no existe se puede pronosticar con su diseño.** El techo calculado con PVsyst da casi lo mismo que calcularlo con su propia generación.
3. **Cada pieza aporta donde la literatura predice.**
   - El clima y los modelos meteorológicos pesan más en el día siguiente.
   - El satélite y las vecinas pesan más dentro del día.
   - Todo junto es lo mejor.
4. **La física y el deep learning son necesarios.** Sin física el error sube aun con clima, y con las mismas variables la LSTM gana a XGBoost.
5. **El rango P10–P90 se calibra al 79 %** con recalibración adaptativa; la meta es 80 %.
6. **El error depende de la escala y de la región.**
   - Por planta y hora: 13,8 % con solo horas de sol y 6,9 % en 24 horas.
   - Portafolio: 3,5 % por hora en 24 horas.
   - Energía del mes: 5,6 % por planta y 2,3 % el portafolio.
   - El Caribe es lo más difícil; la región Andina y el Valle se pronostican mejor.

**Limitaciones**
- Una sola temporada de prueba (~70 días, lluvias y El Niño fuerte).
- El pronóstico de la víspera llega en celdas de ~28 km.
- Las vecinas suponen telemetría en tiempo real: Solé la tiene vía GAIA; para el resto del país es un supuesto.
- Las fallas no se pronostican.
- El satélite entra como fracciones nubladas y no como imagen completa.

**Trabajo futuro**
- Imágenes satelitales completas en una red convolucional.
- Telemetría en tiempo real de GAIA.
- Usar el P50 como energía esperada para detectar fallas.
- Pronóstico estacional de ECMWF para el pronóstico mensual.
""")

md(r"""
## 8. Cómo reproducir

Todo está en la carpeta `xm/` del repositorio; el modelo de referencia, en `src/`. Los datos públicos ya descargados (XM, clima y satélite) vienen incluidos, así que las descargas se pueden saltar. Los pasos marcados con \* necesitan datos privados de Solé que no se publican (diseño PVsyst y GAIA); sin ellos lo demás corre igual y las minigranjas usan un techo calibrado con datos. Orden de ejecución, con el tiempo aproximado en CPU:

| Paso | Script | Tiempo |
|---|---|---|
| Generación de XM | `descargar_xm.py` | ~30 min |
| Diseño PVsyst \* | `diseno_pvsyst.py` | 1 min |
| Cruce GAIA ↔ XM \* | `gaia_mapear.py` | 10 min |
| Conjunto con techo físico | `preparar_xm.py` y `ajustar_techo_diseno.py` \* | 15 min |
| Clima de la víspera | `descargar_clima.py` y `descargar_clima_modelos.py` | ~2 h y ~1 día (límite de Open-Meteo) |
| Satélite GOES | `descargar_satelite.py` y luego `--reparar` | ~1,5 h |
| Entrenamientos | `experimentos_xm.py --exp A --modelos gnn_nwp_estructura --epocas 80 --paciencia 8 --tag _e80` | ~1,5–2 h por modelo |
| Evaluación, figuras y mapas | `evaluar_xm.py`, `figuras_xm.py` y `mapa_xm.py` | 15 min |
| Pronóstico mensual \* | `mensual.py` | 5 min |
| Este notebook | `crear_notebook_final.py` | 2 min |
""")

nb = nbf.v4.new_notebook()
nb.cells = celdas
nb.metadata["kernelspec"] = {"name": KERNEL, "display_name": KERNEL, "language": "python"}
NB.parent.mkdir(exist_ok=True)
NotebookClient(nb, timeout=900, kernel_name=KERNEL, resources={"metadata": {"path": str(NB.parent)}}).execute()
nbf.write(nb, NB)
errores = [c for c in nb.cells if c.cell_type == "code" and any(o.get("output_type") == "error" for o in c.get("outputs", []))]
print(f"{NB.name}: {len(nb.cells)} celdas, {len(errores)} con error")
