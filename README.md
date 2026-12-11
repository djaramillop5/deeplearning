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
| [`presentacion/`](presentacion/) | Presentación para el curso y guía detallada del proyecto, en PDF |
| [`landing/`](landing/) | Página web del proyecto (Vite + React), desplegada en Vercel |
| [`datos_xm/`](datos_xm/) | Generación horaria de las plantas solares descargada de XM, con el listado de recursos |

## El modelo, en una línea

LSTM codificador–decodificador que predice la fracción `k` del techo físico de cielo despejado
(energía = techo × k), con cuantiles P10/P50/P90 que no se cruzan, clima ECMWF y GFS de la víspera,
fracción nublada del satélite GOES y una red de grafos con las 8 plantas vecinas. El rango se recalibra
con conformal adaptativo (cobertura 79 %).

## Despliegue de la página

En Vercel: importar este repositorio y poner **Root Directory = `landing`**. Vercel detecta Vite
(`npm run build`, salida `dist`). Más detalles en [`landing/README.md`](landing/README.md).
