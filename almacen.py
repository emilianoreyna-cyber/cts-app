"""Almacenamiento de evaluaciones y tabla para Power BI.

- Por defecto guarda en SQLite (data/evaluaciones.db), como en la demo pública.
- Si existe la variable de entorno CTS_DATABASE_URL, guarda en esa base (por ejemplo PostgreSQL), ej.:
      postgresql+psycopg://usuario:contraseña@localhost:5432/cts
- En cada evaluación se actualiza la tabla `Fact_Evaluaciones` dentro de la misma base, que Power BI puede leer en vivo.
- La tabla para Power BI replica el esquema `Fact_Evaluaciones` del notebook: ID seudonimizado, sin texto libre
  y solo adultos de 20 años o más (población para la que fue diseñado el modelo).
"""
import functools
import hashlib
import json
import os
import secrets
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, inspect, text

import cts_sistema as cts

CARPETA_DATOS = Path(__file__).parent / "data"
RUTA_BD = CARPETA_DATOS / "evaluaciones.db"
RUTA_SAL = CARPETA_DATOS / "sal_seudonimo.txt"
TABLA = "evaluaciones"
TABLA_FACT = "Fact_Evaluaciones"


@functools.lru_cache(maxsize=1)
def _motor():
    """Conexión a la base configurada (una sola vez por proceso). Sin CTS_DATABASE_URL usa SQLite local."""
    url = os.environ.get("CTS_DATABASE_URL")
    if not url:
        CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{RUTA_BD}"
    return create_engine(url, pool_pre_ping=True)


def _sal() -> str:
    """Sal secreta para seudonimizar IDs. Si existe CTS_SAL (por ejemplo en Secrets de Streamlit), se usa esa;
    si no, se crea una vez en un archivo local que queda fuera del código y de las exportaciones."""
    if os.environ.get("CTS_SAL"):
        return os.environ["CTS_SAL"].strip()
    CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
    if not RUTA_SAL.exists():
        RUTA_SAL.write_text(secrets.token_hex(32), encoding="utf-8")
    return RUTA_SAL.read_text(encoding="utf-8").strip()


def _seudonimo(ids, sal: str):
    return [hashlib.sha256((sal + str(i)).encode()).hexdigest()[:16] for i in ids]


def _tabla_powerbi(paquete: dict) -> pd.DataFrame:
    """Construye la tabla de hechos a partir de todas las evaluaciones guardadas."""
    motor = _motor()
    if not inspect(motor).has_table(TABLA):
        return pd.DataFrame()
    # Sólo las evaluaciones capturadas en la app tienen datos_json; las importadas desde CSV no, y se omiten aquí.
    filas = pd.read_sql(f"SELECT datos_json FROM {TABLA} WHERE datos_json IS NOT NULL", motor)
    if filas.empty:
        return pd.DataFrame()
    raw = pd.DataFrame([json.loads(x) for x in filas["datos_json"]]).reindex(columns=cts.COLUMNAS_ORIGINALES)
    raw = raw[pd.to_numeric(raw["Edad"], errors="coerce") >= 20].reset_index(drop=True)
    if raw.empty:
        return pd.DataFrame()

    R, D = cts.evaluar_lote(raw, paquete)
    return pd.DataFrame({
        "ID_seudonimo": _seudonimo(R["ID_beneficiario"], _sal()),
        "Sexo": D["Sexo"], "GrupoEdad": D["GrupoEdad"], "Escolaridad": D["Escolaridad"],
        "Ocupación": D["Ocupación"], "Derechohabiencia": D["Derechohabiencia"], "Discapacidad": D["Discapacidad"],
        "Municipio": D["Municipio de residencia"], "CLUES": D["Unidad médica (CLUES)"], "Zona": D["Zona"],
        "Suficiencia": R["Suficiencia"], "Modalidad": R["Modalidad"],
        "Clasificacion_nutricional": R["Clasificacion_nutricional"],
        "Prob_obesidad_sin_IMC": R["Prob_obesidad"].where(R["Modalidad"] != "D").round(4),
        "IVP_integral_min": R["IVP_min"], "IVP_integral_max": R["IVP_max"],
        "Nivel_vulnerabilidad": R["IVP_categoria"], "Nivel_vulnerabilidad_basico": R["IVPb_categoria"],
        "Ventana_prevencion": R["Ventana_prevencion_temprana"], "Riesgo_cardiometabolico": R["Riesgo_cardiometabolico"],
        "Cluster": R["Cluster_estadistico"].where(R["Cluster_id"].notna(), "No asignado"),
        "Perfil_id": R["Perfil_id"], "Alerta_clinica": R["Alerta_clinica"],
        "Prioridad_nutricional": R["Prioridad_nutricional"], "Prioridad_preventiva": R["Prioridad_preventiva"],
        "Valoracion_clinica": R["Valoracion_clinica"], "Prioridad": R["Prioridad"],
        "Puntaje_ordenamiento": R["Puntaje_ordenamiento"],
        "Orientaciones": R["Orientaciones"].map(lambda x: ",".join(x) if isinstance(x, (list, tuple)) else x),
        "Particion_modelo": "no_aplica_app",
    })


def publicar_powerbi(paquete: dict) -> None:
    """Reemplaza la tabla Fact_Evaluaciones en la base para que Power BI la lea en vivo."""
    tabla = _tabla_powerbi(paquete)
    if not tabla.empty:
        tabla.to_sql(TABLA_FACT, _motor(), if_exists="replace", index=False)


def guardar(tabla: pd.DataFrame, resultado: dict, ficha: str, datos: dict, paquete: dict) -> str:
    """Guarda una evaluación y actualiza la tabla para Power BI. Devuelve el id_evaluacion guardado."""
    fila = tabla.copy()
    fila["ficha"] = ficha
    fila["datos_json"] = json.dumps(datos, ensure_ascii=False, default=str)
    fila["resultado_json"] = json.dumps(resultado, ensure_ascii=False, default=str)
    fila.to_sql(TABLA, _motor(), if_exists="append", index=False)
    publicar_powerbi(paquete)
    return str(fila["id_evaluacion"].iloc[0])


TABLA_POBLACION = "Fact_Poblacion"


def guardar_poblacion(tabla: pd.DataFrame) -> int:
    """Reemplaza la población de referencia que usa el dashboard. Devuelve el número de registros."""
    tabla.to_sql(TABLA_POBLACION, _motor(), if_exists="replace", index=False, chunksize=50_000)
    return len(tabla)


def leer_poblacion() -> pd.DataFrame:
    """Población de referencia para el dashboard. Vacía si todavía no se ha cargado."""
    motor = _motor()
    if not inspect(motor).has_table(TABLA_POBLACION):
        return pd.DataFrame()
    return pd.read_sql(f'SELECT * FROM "{TABLA_POBLACION}"', motor)


def leer_brigadas() -> pd.DataFrame:
    """Todas las evaluaciones guardadas en la app (brigadas), sin los campos de texto y JSON."""
    motor = _motor()
    if not inspect(motor).has_table(TABLA):
        return pd.DataFrame()
    df = pd.read_sql(f"SELECT * FROM {TABLA}", motor)
    return df.drop(columns=["resultado_json", "datos_json", "ficha"], errors="ignore")


def historial(limite: int = 50) -> pd.DataFrame:
    """Evaluaciones más recientes para mostrar en pantalla (uso interno, con ID real)."""
    motor = _motor()
    if not inspect(motor).has_table(TABLA):
        return pd.DataFrame()
    df = pd.read_sql(text(f"SELECT * FROM {TABLA} ORDER BY fecha_evaluacion DESC LIMIT :n"),
                     motor, params={"n": limite})
    return df.drop(columns=["resultado_json", "datos_json", "ficha"], errors="ignore")


def exportar_powerbi(paquete: dict, ruta_csv: Path) -> Path:
    """Genera el CSV de la tabla para Power BI (útil cuando no hay base en vivo)."""
    tabla = _tabla_powerbi(paquete)
    tabla.to_csv(ruta_csv, index=False, encoding="utf-8-sig")
    return ruta_csv
