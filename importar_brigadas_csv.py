"""Importa a la base las evaluaciones de brigadas guardadas en Fact_Evaluaciones_Brigada.csv.

Uso (desde la carpeta de la app, con el entorno activado y CTS_DATABASE_URL si aplica):
    python importar_brigadas_csv.py Fact_Evaluaciones_Brigada.csv

- Quita la columna ORIGEN_REGISTRO (la tabla evaluaciones no la tiene).
- Omite los id_evaluacion que ya existen en la tabla, así que se puede correr varias veces sin duplicar.
- Muestra cuántos registros se importaron y cuántos se omitieron.
"""
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import inspect, text

import almacen


def importar(ruta_csv: Path) -> tuple[int, int]:
    with open(ruta_csv, encoding="utf-8-sig") as f:
        separador = "\t" if "\t" in f.readline() else ","
    df = pd.read_csv(ruta_csv, dtype=str, encoding="utf-8-sig", sep=separador, keep_default_na=False)
    df = df.drop(columns=["ORIGEN_REGISTRO"], errors="ignore")
    df = df.replace("", None)
    for col in df.columns:
        try:
            df[col] = pd.to_numeric(df[col])
        except (ValueError, TypeError):
            pass
    if "id_evaluacion" not in df.columns:
        raise ValueError("El CSV no tiene la columna id_evaluacion.")

    motor = almacen._motor()
    existentes = set()
    if inspect(motor).has_table(almacen.TABLA):
        with motor.connect() as con:
            existentes = {r[0] for r in con.execute(text(f"SELECT id_evaluacion FROM {almacen.TABLA}"))}

    nuevos = df[~df["id_evaluacion"].isin(existentes)]
    nuevos = nuevos.drop_duplicates(subset="id_evaluacion")
    if not nuevos.empty:
        nuevos.to_sql(almacen.TABLA, motor, if_exists="append", index=False)
    return len(nuevos), len(df) - len(nuevos)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: python importar_brigadas_csv.py ARCHIVO.csv")
    importadas, omitidas = importar(Path(sys.argv[1]))
    print(f"Importadas: {importadas} · Omitidas (ya estaban en la base): {omitidas}")
