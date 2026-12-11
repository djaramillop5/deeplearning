# Un pronóstico para todas las plantas

Proyecto final de **Deep Learning · Universidad Nacional de Colombia · 2026-2 · Grupo 14**.

**Integrantes:** Maria del Pilar Mira · Brahian Serna · Daniel Jaramillo · Mariana Osorio Mejía · Cristian Josue Espinal Maya

**Página del proyecto:** https://deeplearningproject-vert.vercel.app

Un solo modelo de deep learning, entrenado con 239 plantas solares de Colombia (datos públicos de XM),
pronostica hora a hora la energía de 32 minigranjas de Solé que **nunca vio**, usando solo su diseño
(PVsyst) y su ubicación. Error del día siguiente: **13,8 %** de la potencia AC por hora de sol, frente a
15,7 % de un modelo de referencia entrenado con la historia de cada planta (comparado en las mismas horas de las
29 minigranjas que ese modelo también pronosticó). Para el portafolio, 3,5 % por hora (convención de 24 h).
Un segundo modelo pronostica la energía del mes con 5,6 % de error por planta.

## Contenido

| Carpeta | Qué hay |
|---|---|
| [`notebook/`](notebook/) | El notebook final ejecutado (`.ipynb`) y su versión en HTML para leerlo sin Jupyter |
| [`presentacion/`](presentacion/) | Presentación para el curso, guía detallada del proyecto y documento de entrega, en PDF |
| [`xm/`](xm/) | Código del modelo final: descargas, preparación, modelos, entrenamiento, evaluación, figuras y pronóstico mensual |
| [`xm/datos/`](xm/datos/) | Datos públicos ya descargados: generación de XM, clima de la víspera (Open-Meteo, ECMWF y GFS) y nubosidad del satélite GOES |
| [`xm/resultados/`](xm/resultados/) | Métricas, registros de cada entrenamiento, curvas de pérdida y los modelos entrenados (`.keras`) |
| [`xm/figuras/`](xm/figuras/) | Figuras de resultados del modelo final |
| [`src/`](src/) | Código compartido (protocolo de evaluación, física, LSTM) y el modelo de referencia |
| [`resultados/`](resultados/), [`figuras/`](figuras/) | Métricas, registros y figuras del modelo de referencia |
| [`landing/`](landing/) | Página web del proyecto (Vite + React), desplegada en Vercel |

## El modelo, en una línea

LSTM codificador–decodificador que predice la fracción `k` del techo físico de cielo despejado
(energía = techo × k), con cuantiles P10/P50/P90 que no se cruzan, clima ECMWF y GFS de la víspera,
fracción nublada del satélite GOES y una red de grafos con las 8 plantas vecinas. El rango se recalibra
con conformal adaptativo (cobertura 79 %).

## Cómo reproducirlo

Probado con Python 3.12.

```bash
python -m venv .venv
.venv/Scripts/activate          # Windows; en Linux o macOS: source .venv/bin/activate
pip install -r requirements.txt
```

### 1. Revisar los resultados sin entrenar (minutos)

El notebook lee las métricas, figuras y modelos guardados en el repositorio, y carga el modelo final entrenado:

```bash
jupyter nbconvert --to notebook --execute notebook/Proyecto_Final_Completo.ipynb --output revisado.ipynb
```

También se pueden revisar directamente:

- `xm/resultados/log_xm.txt`: cada entrenamiento, con plantas, pares de entrenamiento, épocas y pérdida de validación;
- `xm/resultados/out_*.txt` y `xm/resultados/historias/`: la salida completa y la curva de pérdida de cada modelo;
- `xm/resultados/metricas_*.csv` y `eval_final.txt`: las cifras que aparecen en el notebook, la página y las presentaciones.

### 2. Volver a entrenar (horas)

Los datos públicos ya vienen descargados, así que se puede empezar en el paso de preparación. Los comandos se
ejecutan desde la raíz del repositorio.

| Paso | Comando | Tiempo en CPU |
|---|---|---|
| (opcional) Descargar de nuevo XM, clima y satélite | `python xm/descargar_xm.py`, `xm/descargar_clima.py`, `xm/descargar_clima_modelos.py`, `xm/descargar_satelite.py` | ~30 min, ~2 h, ~1 día, ~1,5 h |
| Conjunto con techo físico | `python xm/preparar_xm.py` | ~15 min |
| Referencias (persistencia y climatología) y red base | `python xm/experimentos_xm.py --exp A --modelos fisica_estructura --referencias` | ~1 h |
| Cada pieza del modelo | `python xm/experimentos_xm.py --exp A --modelos <variante> --semillas 0 --epocas 80 --paciencia 8 --tag _e80` con `fisica_estructura`, `clima_estructura`, `sat_estructura`, `gnn_estructura` | ~1,5 h por modelo |
| Modelo final | `python xm/experimentos_xm.py --exp A --modelos gnn_nwp_estructura --semillas 0 1 --epocas 80 --paciencia 8 --tag _e80` | ~2 h por semilla |
| Evaluación y figuras | `python xm/evaluar_xm.py`, `python xm/figuras_xm.py`, `python xm/mapa_xm.py` | ~15 min |

`--exp A` entrena con las plantas de XM que no son de Solé y prueba en las minigranjas, que nunca se usan para
aprender. `--exp B` incluye las minigranjas en el entrenamiento, para comparar. `xm/lanzar_noche.sh` tiene los
comandos exactos con que se entrenaron las últimas piezas. La división en el tiempo es la misma para todos:
entrenamiento hasta junio de 2026, validación en julio y agosto, prueba del 1 de septiembre al 8 de noviembre de 2026.

Las redes se entrenan con semillas fijas, pero TensorFlow en CPU no es del todo determinista. Las cifras
pueden variar en el segundo decimal.

### Qué no se publica

Algunos datos son de Solé y no están en el repositorio:

- **El diseño PVsyst de cada minigranja**: potencia DC y AC, seguidor o estructura fija y energía esperada.
- **La medición de GAIA**: el sistema de medición de Solé, y las credenciales para consultarlo.
- **Las coordenadas exactas de las minigranjas**: en el repositorio van las públicas de PARATEC, o redondeadas a 0,1°.

Sin esos datos el código corre igual y avisa lo que falta. Las minigranjas usan entonces un techo calibrado con
su historia, como el resto de plantas, en lugar del techo de diseño. Por eso las cifras en las minigranjas no
salen idénticas. El modelo final se entrena con las mismas 239 plantas; solo cambian un poco las entradas de
las plantas que tienen una minigranja como vecina, porque el techo y la ubicación de esa minigranja son otros.

`xm/diseno_pvsyst.py`, `xm/gaia_mapear.py`, `xm/ajustar_techo_diseno.py`, `xm/mensual.py` y el entrenamiento del
modelo de referencia (`src/experimentos.py`) necesitan esos datos. Están incluidos para que se vea exactamente cómo
se calculó cada cosa, y leen la carpeta privada desde la variable de entorno `DATOS_SOLE`. La verificación de que
la generación que publica XM coincide hora a hora con la medición de Solé en las 29 minigranjas está en
`xm/datos/verificacion_xm_vs_sole.csv`.

## Despliegue de la página

En Vercel: importar este repositorio y poner **Root Directory = `landing`**. Vercel detecta Vite
(`npm run build`, salida `dist`). Más detalles en [`landing/README.md`](landing/README.md).
