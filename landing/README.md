# Un pronóstico para todas las plantas

Página del proyecto final de **Deep Learning · Universidad Nacional de Colombia · 2026-2 · Grupo 14**.

Un solo modelo de deep learning (LSTM codificador–decodificador con física en la estructura, clima de la
víspera, satélite GOES y una red de grafos con las plantas vecinas), entrenado con 239 plantas solares de
Colombia, pronostica hora a hora la energía de minigranjas que nunca vio: **13,8 %** de error frente a
**15,7 %** de un modelo que ya conocía cada planta.

La página es estática: todas las cifras están en `src/data/generado.json` y no hay backend.

## Correr en local

Requiere Node 22.18 o más reciente (la revisión de anonimato importa un archivo `.ts` directamente).

```bash
npm install
npm run dev        # servidor de desarrollo
npm test           # pruebas (Vitest)
npm run build      # genera dist/
npm run check      # build + revisión de anonimato
```

## Desplegar en Vercel

Importar el repositorio en Vercel. Detecta Vite solo: comando `npm run build`, carpeta de salida `dist`.
Si la página vive en una subcarpeta del repositorio, poner esa carpeta como **Root Directory**.

## Datos

`src/data/generado.json` y las imágenes de `public/img/` salen de los resultados del proyecto (no incluidos
aquí). Hace falta Python con `pandas`, `numpy`, `pyarrow`, `matplotlib` y `pytest`.

```bash
# 1. Mapas en versión pública (minigranjas de Solé redondeadas a 0,1°), desde Proyecto_Final/xm:
MAPA_ANONIMO=1 MAPA_SALIDA=figuras_publicas python -X utf8 mapa_xm.py
# 2. Cifras e imágenes de la página, desde esta carpeta:
python -X utf8 scripts/exportar_datos.py        # lee ../../Proyecto_Final/xm (o la ruta en PROYECTO_XM)
python -X utf8 -m pytest scripts/test_exportar.py
# 3. Visualizaciones de los pasos 3, 4, 6, 7 y 8 (informe PVsyst, techo, clima, satélite y grafo):
python -X utf8 scripts/exportar_visuales.py     # además necesita h5py, requests y pypdfium2
```

`exportar_visuales.py` usa una sola minigranja de ejemplo, la que indica `../../anonimato/planta_ejemplo.txt`
(fuera del repositorio). Los informes PVsyst se leen de la ruta en `SIMULACIONES_PVSYST` y se recortan sin
encabezado ni pie, que es donde aparecen el nombre del proyecto y la empresa; la página de sombras no se usa
porque trae la foto aérea del terreno. Las imágenes del satélite se leen por partes del bucket público de NOAA
(GOES-19) y se centran en la ubicación redondeada a 0,1°. Con `SIN_SATELITE=1` se reutilizan las ya descargadas.

Los resultados crudos no están en este repositorio; solo los agregados que usa la página.

## Anonimato

Las minigranjas de Solé aparecen siempre como «minigranja Solé», sin nombre, código ni coordenada exacta
(los mapas las redondean a 0,1°). `npm run check` revisa todo el repositorio y el build contra una lista
local de nombres y códigos reales que vive **fuera** del repositorio (`../../anonimato/terminos_prohibidos.txt`)
y falla si encuentra alguno. Si esa lista no existe (por ejemplo, en un clon nuevo), la revisión lo avisa y
tanto ella como la prueba de la página solo verifican los términos fijos.

## Estructura

```
src/
  secciones/   bloques de la página (portada, pasos, modelo, resultados, mapas…)
  graficos/    gráficos interactivos (Recharts)
  data/        textos (proyecto.ts, pasos.ts) y cifras exportadas (generado.json)
  lib/         formato de números en español
scripts/       exportación de datos y revisión de anonimato
docs/          diseño y plan de la página
```
