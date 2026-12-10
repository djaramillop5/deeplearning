# Datos de XM

Datos públicos del operador del mercado eléctrico colombiano, descargados de su API (SIMEM / XM) para
entrenar el modelo.

| Archivo | Contenido |
|---|---|
| `gene/gene_AAAA_MM.parquet` | Generación horaria por planta, un archivo por mes (enero de 2022 a diciembre de 2026; el último mes, parcial). Columnas: `codigo` (código del recurso en XM), `fecha`, `hora` (la hora h es la energía entre h y h+1) y `kwh`. Las horas en cero no se publican. |
| `listado_recursos.parquet` | Listado de recursos de generación de XM: código, nombre, tipo, fuente, empresa y fecha de entrada en operación. |
| `paratec_mapa.json` | Coordenadas de las plantas registradas en PARATEC. |

No se incluyen los datos derivados (el conjunto de entrenamiento con el techo físico, de unos 100 MB),
ni el clima o el satélite: se regeneran con los scripts del proyecto.
