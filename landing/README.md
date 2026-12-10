# Un pronóstico para todas las plantas

Página del proyecto final de **Deep Learning · Universidad Nacional de Colombia · 2026-2 · Grupo 14**.

Un solo modelo de deep learning (LSTM codificador–decodificador con física en la estructura, clima de la
víspera, satélite GOES y una red de grafos con las plantas vecinas), entrenado con 239 plantas solares de
Colombia, pronostica hora a hora la energía de minigranjas que nunca vio: **13,8 %** de error frente a
**15,7 %** de un modelo que ya conocía cada planta.

La página es estática: todas las cifras están en `src/data/generado.json` y no hay backend.

## Correr en local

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

`src/data/generado.json` y las imágenes de `public/img/` salen de los resultados del proyecto con:

```bash
python -X utf8 scripts/exportar_datos.py        # lee ../../Proyecto_Final/xm (o la ruta en PROYECTO_XM)
python -X utf8 -m pytest scripts/test_exportar.py
```

Los resultados crudos no están en este repositorio; solo los agregados que usa la página.

## Anonimato

Las minigranjas de Solé aparecen siempre como «minigranja Solé», sin nombre, código ni coordenada exacta
(los mapas las redondean a 0,1°). `npm run check` revisa todo el repositorio y el build contra una lista
local de nombres y códigos reales que vive **fuera** del repositorio (`../../anonimato/terminos_prohibidos.txt`)
y falla si encuentra alguno.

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
