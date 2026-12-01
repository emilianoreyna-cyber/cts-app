"""Carga la población de referencia (base sintética) en la base de la app, para el dashboard.

Uso, desde la carpeta del proyecto:
    python cargar_poblacion.py ruta/DATOS_CTS_V_DESARROLLO_SINTETICO_v2.csv

Solo se usa con datos sintéticos. Tarda unos minutos porque evalúa cada registro con el motor.
"""
import sys
from pathlib import Path

import joblib
import pandas as pd

import almacen
import cts_sistema as cts
from dashboard_datos import tabla_hechos

RUTA_PAQUETE = Path(__file__).parent / "sistema_cts_CTS-SIS-3.1.0-PROTOTIPO_SINTETICO.joblib"


def main(ruta_csv: str) -> None:
    raw = pd.read_csv(ruta_csv)
    raw = raw[pd.to_numeric(raw["Edad"], errors="coerce") >= 20].reset_index(drop=True)
    print(f"Adultos (20 años o más): {len(raw)}. Evaluando...", flush=True)
    R, D = cts.evaluar_lote(raw, joblib.load(RUTA_PAQUETE))
    n = almacen.guardar_poblacion(tabla_hechos(R, D))
    print(f"Población cargada: {n} registros.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: python cargar_poblacion.py ruta/al_csv_sintetico.csv")
    main(sys.argv[1])
