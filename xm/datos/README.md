# Datos

Todo lo que hay aquí es público o se deriva de fuentes públicas. Los scripts de `xm/` lo descargan; viene ya
descargado para no repetir horas de descarga.

| Archivo | Contenido | Fuente y script |
|---|---|---|
| `gene/gene_AAAA_MM.parquet` | Generación horaria por planta, un archivo por mes (enero de 2022 a diciembre de 2026; el último mes, parcial). Columnas: `codigo` (código del recurso en XM), `fecha`, `hora` (la hora h es la energía entre h y h+1) y `kwh`. Las horas en cero no se publican. | API pública de XM, `descargar_xm.py` |
| `listado_recursos.parquet` | Recursos de generación de XM: código, nombre, tipo, fuente, empresa y fecha de entrada en operación. | API pública de XM, `descargar_xm.py` |
| `paratec_mapa.json` | Coordenadas y capacidad de las plantas registradas en PARATEC. | XM, `descargar_xm.py` |
| `plantas_xm.csv` | Una fila por planta: ubicación, región, geometría (seguidor o fija), techo calibrado y motivo de exclusión, si lo hay. | `preparar_xm.py` |
| `celdas_clima.csv` | Celda de 0,25° del pronóstico del clima que le corresponde a cada planta. | `descargar_clima.py` |
| `clima/` | Pronóstico emitido la víspera (Open-Meteo *Previous Runs*): radiación, nubosidad, temperatura, humedad y lluvia, por celda. | `descargar_clima.py` |
| `clima_modelos/` | El mismo pronóstico de la víspera, por separado para ECMWF y GFS, por mes. | `descargar_clima_modelos.py` |
| `satelite/` | Fracción nublada a 5, 15 y 40 km de cada planta, cada hora de luz, de la máscara de nubes de GOES-16/19 (NOAA). | `descargar_satelite.py` |
| `goes_xy.npy` | Malla de coordenadas del recorte de Colombia en la proyección de GOES. | `descargar_satelite.py` |
| `mensual/oni.txt` | Índice de El Niño (ONI) de NOAA CPC, para el pronóstico mensual. | NOAA |
| `mapa/` | Límites de los departamentos de Colombia, para los mapas. | |
| `gaia_xm.csv` | Cruce entre la medición de Solé (GAIA) y los códigos de XM: estado, correlación horaria y relación de energía. | `gaia_mapear.py` |
| `verificacion_xm_vs_sole.csv` | Comparación hora a hora, en las 29 minigranjas, entre la generación que publica XM y la que mide Solé. | |

En las minigranjas de Solé, `plantas_xm.csv` tiene las coordenadas públicas de PARATEC (o redondeadas a 0,1°)
y la capacidad de PARATEC, y no trae las columnas que salen del diseño PVsyst, que es privado (`kwp`, `kwac`, `tilt`,
`s_diseno`, `c_diseno`, `s`, `c`, `geometria`).

No se incluye `dataset_xm.parquet`, el conjunto de entrenamiento con el techo físico (unos 100 MB, más que el
límite de GitHub por archivo). Lo genera `python xm/preparar_xm.py` en unos 15 minutos.
