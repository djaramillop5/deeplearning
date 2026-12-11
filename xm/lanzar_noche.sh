#!/bin/bash
# Arranca los modelos espacio-temporales cuando terminen las descargas (satélite y GFS), de a tres.
cd "$(dirname "$0")/.."
PY=.venv/Scripts/python
until grep -q "^listo" xm/datos/log_satelite.txt; do sleep 120; done
echo "$(date +%H:%M) satélite descargado; reparo huecos" >> xm/resultados/log_lanzador.txt
PYTHONIOENCODING=utf-8 $PY xm/descargar_satelite.py --reparar > xm/datos/log_satelite_reparacion.txt 2>&1
echo "$(date +%H:%M) satélite reparado" >> xm/resultados/log_lanzador.txt
HILOS=4 PYTHONIOENCODING=utf-8 $PY xm/experimentos_xm.py --exp A --modelos gnn_estructura --semillas 0 --epocas 80 --paciencia 8 --tag _e80 > xm/resultados/out_A_gnn_e80.txt 2>&1 &
HILOS=3 PYTHONIOENCODING=utf-8 $PY xm/experimentos_xm.py --exp A --modelos sat_estructura --semillas 0 --epocas 80 --paciencia 8 --tag _e80 > xm/resultados/out_A_sat_e80.txt 2>&1 &
until grep -q "^listo" xm/datos/log_clima_modelos.txt; do sleep 120; done
echo "$(date +%H:%M) GFS listo; lanzo el modelo final" >> xm/resultados/log_lanzador.txt
HILOS=4 PYTHONIOENCODING=utf-8 $PY xm/experimentos_xm.py --exp A --modelos gnn_nwp_estructura --semillas 0 --epocas 80 --paciencia 8 --tag _e80 > xm/resultados/out_A_final_e80_s0.txt 2>&1
echo "$(date +%H:%M) modelo final s0 listo; lanzo s1 y la versión con Solé" >> xm/resultados/log_lanzador.txt
HILOS=4 PYTHONIOENCODING=utf-8 $PY xm/experimentos_xm.py --exp A --modelos gnn_nwp_estructura --semillas 1 --epocas 80 --paciencia 8 --tag _e80 > xm/resultados/out_A_final_e80_s1.txt 2>&1 &
HILOS=4 PYTHONIOENCODING=utf-8 $PY xm/experimentos_xm.py --exp B --modelos gnn_nwp_estructura --semillas 0 --epocas 80 --paciencia 8 --tag _e80 > xm/resultados/out_B_final_e80.txt 2>&1 &
wait
echo "$(date +%H:%M) todo listo" >> xm/resultados/log_lanzador.txt
