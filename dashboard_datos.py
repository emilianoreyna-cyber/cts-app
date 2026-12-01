"""Capa de datos del dashboard: tabla de hechos y KPIs con las mismas definiciones del tablero de referencia."""
import pandas as pd

SIN_CLASIF = "No disponible (sin peso y talla)"


def tabla_hechos(R: pd.DataFrame, D: pd.DataFrame) -> pd.DataFrame:
    """Una fila por beneficiario con las columnas que usa el dashboard."""
    return pd.DataFrame({
        "Municipio": D["Municipio de residencia"].values,
        "Zona": D["Zona"].values,
        "Sexo": D["Sexo"].values,
        "GrupoEdad": D["GrupoEdad"].values,
        "Suficiencia": R["Suficiencia"].values,
        "Clasificacion_nutricional": R["Clasificacion_nutricional"].values,
        "Nivel_vulnerabilidad": R["IVP_categoria"].values,
        "Prioridad": R["Prioridad"].values,
        "Perfil": R["Perfil"].values,
        "Perfil_id": R["Perfil_id"].values,
        "Orientaciones": R["Orientaciones"].map(
            lambda x: ",".join(x) if isinstance(x, (list, tuple)) else (x or "")).values,
    })


def _pct(parte, total):
    return round(100 * parte / total, 2) if total else 0.0


def kpis_resumen(df: pd.DataFrame) -> dict:
    n = len(df)
    con_clasif = df[df["Clasificacion_nutricional"] != SIN_CLASIF]
    m = len(con_clasif)
    sobrep = (con_clasif["Clasificacion_nutricional"] == "Sobrepeso").sum()
    obes = con_clasif["Clasificacion_nutricional"].str.startswith("Obesidad").sum()
    critica = df["Suficiencia"].isin(["Limitada", "Insuficiente"]).sum()
    return {
        "Total Beneficiarios": n,
        "Total Municipios": df["Municipio"].nunique(),
        "Prevalencia Sobrepeso %": _pct(sobrep, m),
        "Prevalencia Obesidad %": _pct(obes, m),
        "Prevalencia Sobrepeso y Obesidad %": _pct(sobrep + obes, m),
        "Porcentaje Informacion Completa %": _pct((df["Suficiencia"] == "Completa").sum(), n),
        "Pct Informacion Critica %": _pct(critica, n),
        "Total Sin Clasificacion Nutricional": n - m,
    }


def kpis_vulnerabilidad(df: pd.DataFrame) -> dict:
    v = df["Nivel_vulnerabilidad"]
    det = v.isin(["Baja", "Moderada", "Alta", "Muy alta"])
    indet = v.str.startswith("Indeterminado")
    alta = v.isin(["Alta", "Muy alta"])
    return {
        "Total Vulnerabilidad Determinada": int(det.sum()),
        "Total Vulnerabilidad Indeterminada": int(indet.sum()),
        "Total Vulnerabilidad No Aplica": int(v.str.startswith("No aplica").sum()),
        "Total Vulnerabilidad Alta y Muy Alta": int(alta.sum()),
        "Porcentaje Vulnerabilidad Alta y Muy Alta %": _pct(alta.sum(), det.sum()),
    }


def kpis_priorizacion(df: pd.DataFrame) -> dict:
    p = df["Prioridad"]
    alta_inm = p.isin(["Alta", "Inmediata (valoración clínica)"])
    por_compl = p.str.startswith("Por completar")
    determinada = p.isin(["Alta", "Inmediata (valoración clínica)", "Baja", "Media"])
    return {
        "Total Prioridad Alta e Inmediata": int(alta_inm.sum()),
        "Total Prioridad Por Completar": int(por_compl.sum()),
        "Total Prioridad Determinada": int(determinada.sum()),
        "Porcentaje Prioridad Alta e Inmediata %": _pct(alta_inm.sum(), determinada.sum()),
    }
