"""
cts_sistema.py — Núcleo del Sistema Analítico Integral · Programa Cuidar tu Salud (Nuevo León) · PEF UDEM

Función central:  evaluar_beneficiario(datos_persona, paquete)  →  (resultado_json: dict, tabla: DataFrame)
Versión por lotes: evaluar_lote(df, paquete)

Versión 3.1 (CTS-SIS-3.1.0-PROTOTIPO). Componentes:
  0. Suficiencia de información (completa · parcial · limitada · insuficiente)
  1. Estado nutricional: clasificación DIRECTA por IMC cuando hay peso y talla (D); si no, probabilidad de
     obesidad actual con modelos B/C (cintura) o estimación preliminar A (sólo preguntas)
  2. Índices preventivos: IVP integral, IVP básico (escalas distintas) y riesgo cardiometabólico
  3. Segmentación: perfil operativo por criterios explícitos (P1–P8) con caracterización, orientación diferenciada
     propuesta y aviso de cercanía a límites. El nivel de cluster estadístico existe en el código pero NO está adoptado:
     en SINT-2.0.0 no hay estructura de grupos (reevaluación v3.1); sólo se activaría si datos reales cumplen la regla.
  4. Explicabilidad individual (contribuciones del modelo sobre variables OBSERVADAS)
  5. Priorización (nutricional · preventiva · valoración clínica) y orientaciones de intervención
  6. Ficha individual en lenguaje sencillo: ficha_beneficiario(resultado)

Este módulo NO depende del generador sintético. Todos los umbrales, pesos y reglas clínicas son
PROVISIONALES hasta su validación por la Secretaría de Salud. El sistema no sustituye el juicio profesional
ni genera tratamientos ni recomendaciones farmacológicas.
"""
from __future__ import annotations
import json
import unicodedata
import uuid
from datetime import datetime

import numpy as np
import pandas as pd


# 1. ESQUEMA

COLUMNAS_ORIGINALES = [
    "ID", "Edad", "Sexo", "Municipio de residencia", "Código postal", "Escolaridad",
    "Peso", "Talla", "IMC", "Circunferencia de cintura", "Presión arterial sistólica",
    "Presión arterial diastólica", "Frecuencia cardíaca (FCardiaca)",
    "Frecuencia respiratoria (FRespiratoria)", "Glucosa", "Saturación de oxígeno",
    "Temperatura corporal", "Diagnóstico previo de diabetes", "Diagnóstico previo de hipertensión",
    "Antecedentes familiares de diabetes", "Actividad física", "Condición de discapacidad",
    "Ocupación", "Derechohabiencia", "Unidad médica (CLUES)"]
NUMERICAS = ["Edad", "Peso", "Talla", "IMC", "Circunferencia de cintura", "Presión arterial sistólica",
             "Presión arterial diastólica", "Frecuencia cardíaca (FCardiaca)",
             "Frecuencia respiratoria (FRespiratoria)", "Glucosa", "Saturación de oxígeno", "Temperatura corporal"]
MEDICIONES = NUMERICAS[1:]
RANGOS = {"Edad": (0, 120), "Peso": (2, 350), "Talla": (0.45, 2.30), "IMC": (10, 90),
          "Circunferencia de cintura": (40, 250), "Presión arterial sistólica": (60, 260),
          "Presión arterial diastólica": (30, 160), "Frecuencia cardíaca (FCardiaca)": (30, 220),
          "Frecuencia respiratoria (FRespiratoria)": (6, 60), "Glucosa": (20, 900),
          "Saturación de oxígeno": (50, 100), "Temperatura corporal": (33, 43)}
ORDEN_ESC = ["Sin escolaridad", "Primaria", "Secundaria", "Preparatoria / Bachillerato", "Licenciatura", "Posgrado"]
ORDEN_AF = ["Inactiva", "Insuficiente (<150 min/semana)", "Suficiente (≥150 min/semana)"]
CATEGORIAS = {
    "Sexo": ["Femenino", "Masculino"],
    "Escolaridad": ORDEN_ESC,
    "Actividad física": ORDEN_AF,
    "Diagnóstico previo de diabetes": ["No", "Sí"],
    "Diagnóstico previo de hipertensión": ["No", "Sí"],
    "Antecedentes familiares de diabetes": ["No", "Sí"],
    "Condición de discapacidad": ["Ninguna", "Motriz", "Visual", "Auditiva", "Mental o intelectual", "Otra"],
    "Ocupación": ["Empleado(a)", "Labores del hogar", "Obrero(a)", "Trabajador(a) por cuenta propia",
                  "Profesionista", "Jubilado(a) / Pensionado(a)", "Comerciante", "Estudiante", "Desempleado(a)"],
    "Derechohabiencia": ["Ninguna", "IMSS-Bienestar", "Seguro privado", "IMSS", "ISSSTE",
                         "Pemex / Sedena / Semar", "Otra"],
    "Municipio de residencia": [
        "Abasolo", "Agualeguas", "Allende", "Anáhuac", "Apodaca", "Aramberri", "Bustamante", "Cadereyta Jiménez",
        "Cerralvo", "Ciénega de Flores", "China", "Doctor Arroyo", "Doctor Coss", "Doctor González", "El Carmen",
        "Galeana", "García", "General Bravo", "General Escobedo", "General Terán", "General Treviño",
        "General Zaragoza", "General Zuazua", "Guadalupe", "Hidalgo", "Higueras", "Hualahuises", "Iturbide",
        "Juárez", "Lampazos de Naranjo", "Linares", "Los Aldamas", "Los Herreras", "Los Ramones", "Marín",
        "Melchor Ocampo", "Mier y Noriega", "Mina", "Montemorelos", "Monterrey", "Parás", "Pesquería", "Rayones",
        "Sabinas Hidalgo", "Salinas Victoria", "San Nicolás de los Garza", "San Pedro Garza García",
        "Santa Catarina", "Santiago", "Vallecillo", "Villaldama"],
}
ZMM = {"Abasolo", "Apodaca", "Cadereyta Jiménez", "El Carmen", "Ciénega de Flores", "García",
       "San Pedro Garza García", "General Escobedo", "General Zuazua", "Guadalupe", "Juárez",
       "Monterrey", "Pesquería", "Salinas Victoria", "San Nicolás de los Garza", "Santa Catarina", "Santiago"}
CATEG_IMC = ["Bajo peso", "Peso normal", "Sobrepeso", "Obesidad I", "Obesidad II", "Obesidad III"]
EDAD_MINIMA = 20
PROHIBIDAS = {"ID", "Peso", "Talla", "IMC", "Categoria_IMC", "Obesidad", "Código postal", "Unidad médica (CLUES)"}

# Variables por modalidad (las de C se confirman con la ablación del Notebook 02)
VARS_PREGUNTAS_NUM = ["Edad", "Mujer", "EscolaridadOrd", "AF_ord", "DM_dx", "HTA_dx", "AntFam"]
VARS_PREGUNTAS_CAT = ["Ocupación", "Derechohabiencia", "Discapacidad"]
VARS_C_CANDIDATAS = ["Presión arterial sistólica", "Presión arterial diastólica", "Glucosa",
                     "Frecuencia cardíaca (FCardiaca)", "Frecuencia respiratoria (FRespiratoria)",
                     "Saturación de oxígeno", "Temperatura corporal"]
PREGUNTAS_ESENCIALES = ["Edad", "Sexo"]
PREGUNTAS_RELEVANTES = ["Actividad física", "Diagnóstico previo de diabetes", "Diagnóstico previo de hipertensión",
                        "Antecedentes familiares de diabetes", "Escolaridad", "Ocupación"]

ETIQUETA_VAR = {
    "Edad": "Edad", "Mujer": "Sexo", "EscolaridadOrd": "Escolaridad", "AF_ord": "Actividad física",
    "DM_dx": "Diagnóstico previo de diabetes", "HTA_dx": "Diagnóstico previo de hipertensión",
    "AntFam": "Antecedente familiar de diabetes", "Ocupación": "Ocupación", "Derechohabiencia": "Derechohabiencia",
    "Discapacidad": "Condición de discapacidad", "Circunferencia de cintura": "Circunferencia de cintura",
    "Presión arterial sistólica": "Presión sistólica", "Presión arterial diastólica": "Presión diastólica",
    "Glucosa": "Glucosa casual", "Frecuencia cardíaca (FCardiaca)": "Frecuencia cardíaca",
    "Frecuencia respiratoria (FRespiratoria)": "Frecuencia respiratoria", "Saturación de oxígeno": "Saturación de oxígeno",
    "Temperatura corporal": "Temperatura"}
TIPO_VAR = {
    "Edad": "No modificable", "Mujer": "No modificable", "AntFam": "No modificable (antecedente)",
    "AF_ord": "Modificable (conductual)", "Circunferencia de cintura": "Indicador antropométrico (modificable a mediano plazo)",
    "EscolaridadOrd": "Contexto socioeconómico", "Ocupación": "Contexto socioeconómico", "Derechohabiencia": "Contexto socioeconómico",
    "Discapacidad": "Condición (requiere apoyo/adaptación)", "DM_dx": "Antecedente clínico", "HTA_dx": "Antecedente clínico",
    "Presión arterial sistólica": "Indicador clínico (requiere valoración si alterado)",
    "Presión arterial diastólica": "Indicador clínico (requiere valoración si alterado)",
    "Glucosa": "Indicador clínico (requiere valoración si alterado)",
    "Frecuencia cardíaca (FCardiaca)": "Indicador clínico", "Frecuencia respiratoria (FRespiratoria)": "Indicador clínico",
    "Saturación de oxígeno": "Indicador clínico", "Temperatura corporal": "Indicador clínico"}



# 2. CONFIGURACIÓN PROVISIONAL (editable por la Secretaría; se guarda dentro del paquete)

# Tres constructos DISTINTOS (v3):
#   (a) IVP: vulnerabilidad al EXCESO DE PESO (personas sin obesidad confirmada) — escala preventiva.
#       IVP integral (con mediciones antropométricas) e IVP básico (sólo preguntas) son ESCALAS DIFERENTES.
#   (b) Riesgo cardiometabólico: indicadores de diabetes/hipertensión (diagnóstico previo o medición).
#   (c) Valoración clínica: alertas por valores que requieren atención (independientes de (a) y (b)).
CONFIG_IVP = {
    "descripcion": "IVP integral: vulnerabilidad al exceso de peso con mediciones. Pesos y cortes PROVISIONALES. "
                   "No es una probabilidad de desarrollar obesidad.",
    "dominios": {
        "antropometria": {"peso": 0.54, "etiqueta": "Condición antropométrica preobesidad (IMC 23–29.9 o cintura de riesgo; el mayor, sin sumar)"},
        "actividad": {"peso": 0.30, "etiqueta": "Actividad física (factor modificable)"},
        "antecedente": {"peso": 0.16, "etiqueta": "Antecedente familiar de diabetes (predisposición metabólica familiar)"},
    },
    "puntos_imc": [(0, 23.0, 0.0), (23.0, 25.0, 0.4), (25.0, 27.5, 0.7), (27.5, 200, 1.0)],
    "puntos_actividad": {0: 1.0, 1: 0.6, 2: 0.0},
    "cortes": [(0, 25, "Baja"), (25, 50, "Moderada"), (50, 75, "Alta"), (75, 101, "Muy alta")],
}
CONFIG_IVP_BASICO = {
    "descripcion": "IVP básico: SÓLO preguntas (actividad física y antecedente familiar). Escala distinta del IVP "
                   "integral: no incluye la condición antropométrica, que es el dominio principal. Uso preliminar.",
    "dominios": {"actividad": {"peso": 0.65}, "antecedente": {"peso": 0.35}},
    "cortes": [(0, 30, "Baja"), (30, 65, "Moderada"), (65, 101, "Alta")],
}
CONFIG_CLINICA = {
    "descripcion": "Alertas para valoración clínica. Umbrales PROVISIONALES; deben ajustarse a los protocolos "
                   "aprobados por la Secretaría. Son independientes de la probabilidad de obesidad.",
    "reglas": [
        ("PA_URGENCIA", "Urgente", "PAS ≥ 180 o PAD ≥ 110 mmHg", "NOM-030-SSA2-2009 (urgencia hipertensiva); confirmar con protocolo local"),
        ("PA_ETAPA2", "Prioritaria", "PAS 160–179 o PAD 100–109 mmHg", "NOM-030-SSA2-2009 (clasificación por etapas; confirmar)"),
        ("PA_ETAPA1", "Seguimiento", "PAS 140–159 o PAD 90–99 mmHg", "NOM-030-SSA2-2009 (hipertensión etapa 1; confirmar en otra medición)"),
        ("GLU_200", "Prioritaria", "Glucosa casual ≥ 200 mg/dL", "NOM-015-SSA2-2010 (criterio diagnóstico con confirmación)"),
        ("GLU_140", "Seguimiento", "Glucosa casual 140–199 mg/dL sin diagnóstico previo", "NOM-015-SSA2-2010 (confirmación con glucosa en ayuno)"),
        ("GLU_DM_DESCONTROL", "Prioritaria", "Diabetes diagnosticada con glucosa casual ≥ 200 mg/dL", "Umbral provisional"),
        ("SPO2_BAJA", "Urgente", "SpO₂ < 90 %", "Umbral provisional (no normativo)"),
        ("FIEBRE", "Prioritaria", "Temperatura ≥ 38.0 °C", "Umbral provisional"),
        ("FC_ALTERADA", "Prioritaria", "FC en reposo > 120 o < 45 lpm", "Umbral provisional"),
        ("FR_ALTERADA", "Prioritaria", "FR > 24 rpm", "Umbral provisional"),
    ],
}
# Error de medición supuesto para advertir cuando el IMC está cerca de un punto de corte (supuesto, validar)
MARGEN_IMC_CORTE = 0.6
ORIENTACIONES = {
    "O1": ("Promoción de hábitos saludables", "Preventiva"),
    "O2": ("Orientación nutricional (consejería individual o grupal)", "Preventiva"),
    "O3": ("Promoción de actividad física adaptada a edad y condición", "Preventiva"),
    "O4": ("Prevención focalizada: vigilancia periódica de peso y cintura", "Preventiva"),
    "O5": ("Completar evaluación: medir peso, talla y cintura", "Tamizaje"),
    "O6": ("Seguimiento nutricional con personal de nutrición", "Requiere valoración profesional"),
    "O7": ("Valoración clínica en unidad médica", "Requiere valoración profesional"),
    "O8": ("Seguimiento de condiciones cardiometabólicas según protocolo", "Requiere valoración profesional"),
    "O9": ("Canalización inmediata conforme a protocolos institucionales", "Requiere valoración profesional"),
    "O10": ("Completar valoración clínica básica: medir presión arterial (y glucosa capilar si corresponde)", "Tamizaje"),
    "AD": ("Adaptar actividades a la movilidad limitada", "Necesidad de apoyo"),
}
AVISO_USO = ("PROTOTIPO DEMOSTRATIVO entrenado con datos sintéticos. No es una herramienta clínica de decisión "
             "y no sustituye el juicio del profesional de salud.")


# 3. LIMPIEZA Y VARIABLES DERIVADAS

def _sin_acentos(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s)) if unicodedata.category(c) != "Mn").lower().strip()


def normalizar_categorias(df):
    df = df.copy()
    for col, validas in CATEGORIAS.items():
        if col not in df:
            continue
        mapa = {_sin_acentos(v): v for v in validas}
        if validas == ["No", "Sí"]:
            mapa.update({"si": "Sí", "s": "Sí", "1": "Sí", "true": "Sí", "no": "No", "n": "No", "0": "No", "false": "No"})
        if col == "Sexo":
            mapa.update({"mujer": "Femenino", "f": "Femenino", "hombre": "Masculino", "m": "Masculino", "h": "Masculino"})
        def conv(v):
            if v is None or (isinstance(v, float) and np.isnan(v)) or (isinstance(v, str) and not v.strip()):
                return np.nan
            return mapa.get(_sin_acentos(v), v)
        df[col] = df[col].map(conv)
    return df


def validar_esquema(df):
    rep = {"columnas_faltantes": [c for c in COLUMNAS_ORIGINALES if c not in df.columns],
           "columnas_extra": [c for c in df.columns if c not in COLUMNAS_ORIGINALES],
           "registros": int(len(df)), "ids_duplicados": int(df["ID"].duplicated().sum()) if "ID" in df else None,
           "nulos": {c: int(df[c].isna().sum()) for c in df.columns if df[c].isna().any()},
           "fuera_de_rango": {}, "categorias_no_reconocidas": {}}
    for c in NUMERICAS:
        if c in df:
            v = pd.to_numeric(df[c], errors="coerce"); lo, hi = RANGOS[c]
            rep["fuera_de_rango"][c] = int(((v < lo) | (v > hi)).sum())
    dn = normalizar_categorias(df[[c for c in CATEGORIAS if c in df]])
    for c, validas in CATEGORIAS.items():
        if c in dn:
            x = dn[c].dropna()
            desc = x[~x.isin(validas)].value_counts()
            if len(desc):
                rep["categorias_no_reconocidas"][c] = {str(k): int(v) for k, v in desc.head(20).items()}
    rep["valido"] = (not rep["columnas_faltantes"]) and (rep["ids_duplicados"] in (0, None))
    return rep


def preparar_base(df):
    """Limpieza conservadora: corrige unidades evidentes (talla en cm), convierte valores imposibles e
    incoherentes en faltantes con bandera (nunca inventa valores) y deriva variables."""
    d = df.copy()
    for c in COLUMNAS_ORIGINALES:
        if c not in d:
            d[c] = np.nan
    d = normalizar_categorias(d)
    banderas = pd.DataFrame(index=d.index)
    for c in NUMERICAS:
        d[c] = pd.to_numeric(d[c], errors="coerce").astype(float)
    talla_cm = d["Talla"].between(100, 230)
    d.loc[talla_cm, "Talla"] = d.loc[talla_cm, "Talla"] / 100
    banderas["talla_convertida_de_cm"] = talla_cm
    for c in NUMERICAS:
        lo, hi = RANGOS[c]
        fuera = d[c].notna() & ~d[c].between(lo, hi)
        banderas[f"fuera_rango_{c}"] = fuera
        d.loc[fuera, c] = np.nan
    inv = d["Presión arterial sistólica"].notna() & d["Presión arterial diastólica"].notna() & \
        (d["Presión arterial sistólica"] <= d["Presión arterial diastólica"])
    banderas["presion_incoherente"] = inv
    d.loc[inv, ["Presión arterial sistólica", "Presión arterial diastólica"]] = np.nan
    # IMC: se recalcula a partir de peso y talla observados; el IMC capturado sólo se usa si no hay peso/talla
    imc_calc = (d["Peso"] / d["Talla"] ** 2).round(1)
    imc_calc = imc_calc.where(imc_calc.between(12, 80))
    banderas["imc_capturado_discrepante"] = d["IMC"].notna() & imc_calc.notna() & ((d["IMC"] - imc_calc).abs() > 0.5)
    banderas["imc_implausible_por_peso_talla"] = d["Peso"].notna() & d["Talla"].notna() & imc_calc.isna()
    d["IMC"] = imc_calc.where(imc_calc.notna(), d["IMC"].where(d["Peso"].isna() | d["Talla"].isna()))
    d["IMC_observado"] = d["IMC"].notna()
    d["Categoria_IMC"] = pd.cut(d["IMC"], [0, 18.5, 25, 30, 35, 40, 200], right=False, labels=CATEG_IMC).astype(object)
    d.loc[(d["Edad"] < EDAD_MINIMA) & d["IMC"].notna(), "Categoria_IMC"] = "Requiere IMC para la edad (OMS 2007)"
    d["Obesidad"] = np.where(d["IMC"].isna(), np.nan, (d["IMC"] >= 30).astype(float))
    d["Poblacion_modelo"] = (d["Edad"] >= EDAD_MINIMA).astype(int)
    d["GrupoEdad"] = pd.cut(d["Edad"], [17, 19, 29, 39, 49, 59, 69, 79, 130],
                            labels=["18-19", "20-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+"]).astype(object)
    d["BandaEdad"] = pd.cut(d["Edad"], [0, 39, 59, 130], labels=["20-39", "40-59", "60+"]).astype(object)
    d["Mujer"] = (d["Sexo"] == "Femenino").astype(float).where(d["Sexo"].isin(["Femenino", "Masculino"]))
    d["EscolaridadOrd"] = d["Escolaridad"].map({e: i for i, e in enumerate(ORDEN_ESC)})
    d["AF_ord"] = d["Actividad física"].map({e: i for i, e in enumerate(ORDEN_AF)})
    for nuevo, col in [("DM_dx", "Diagnóstico previo de diabetes"), ("HTA_dx", "Diagnóstico previo de hipertensión"),
                       ("AntFam", "Antecedentes familiares de diabetes")]:
        d[nuevo] = d[col].map({"Sí": 1.0, "No": 0.0})
    d["Discapacidad"] = d["Condición de discapacidad"]
    d["Con_discapacidad"] = (d["Discapacidad"] != "Ninguna").astype(float).where(d["Discapacidad"].notna())
    d["Movilidad_limitada"] = (d["Discapacidad"] == "Motriz").astype(float).where(d["Discapacidad"].notna())
    d["Zona"] = np.where(d["Municipio de residencia"].isin(ZMM), "ZMM",
                         np.where(d["Municipio de residencia"].isna(), "Sin dato", "Resto del estado"))
    cint = d["Circunferencia de cintura"]
    d["Cintura_riesgo"] = np.where(d["Mujer"] == 1, cint >= 80, cint >= 90).astype(float)
    d.loc[cint.isna() | d["Mujer"].isna(), "Cintura_riesgo"] = np.nan
    d["Cintura_riesgo_alto"] = np.where(d["Mujer"] == 1, cint >= 88, cint >= 102).astype(float)
    d.loc[cint.isna() | d["Mujer"].isna(), "Cintura_riesgo_alto"] = np.nan
    pas, pad = d["Presión arterial sistólica"], d["Presión arterial diastólica"]
    d["PA_elevada_140_90"] = ((pas >= 140) | (pad >= 90)).astype(float).where(pas.notna())
    d["Derechohabiencia_contributiva"] = d["Derechohabiencia"].isin(["IMSS", "ISSSTE", "Pemex / Sedena / Semar"]).astype(int)
    for c, validas in CATEGORIAS.items():
        banderas[f"categoria_desconocida_{c}"] = d[c].notna() & ~d[c].isin(validas)
    d["n_banderas_calidad"] = banderas.sum(axis=1)
    return d, banderas


def clasificar_imc(peso, talla, edad=None):
    p = pd.to_numeric(pd.Series(np.atleast_1d(peso)), errors="coerce")
    t = pd.to_numeric(pd.Series(np.atleast_1d(talla)), errors="coerce")
    t = t.where(t < 3, t / 100)
    imc = (p / t ** 2).round(1)
    cat = pd.cut(imc, [0, 18.5, 25, 30, 35, 40, 200], right=False, labels=CATEG_IMC).astype(object)
    if edad is not None:
        e = pd.to_numeric(pd.Series(np.atleast_1d(edad)), errors="coerce")
        cat[e < EDAD_MINIMA] = "Requiere IMC para la edad (OMS 2007)"
    return imc.to_numpy(), cat.to_numpy()




# 4. SUFICIENCIA DE INFORMACIÓN Y MODALIDAD ADAPTATIVA

def suficiencia_informacion(d):
    """Nivel de suficiencia de la evaluación individual (sólo cuenta datos OBSERVADOS y válidos).
    Completa: peso+talla, cintura, presión arterial y ≥ 5 de 6 preguntas relevantes.
    Parcial: (peso+talla o cintura) y ≥ 4 preguntas relevantes.
    Limitada: sin antropometría, pero edad, sexo y ≥ 4 preguntas relevantes (o antropometría con < 4 preguntas).
    Insuficiente: falta edad o sexo, o hay < 4 preguntas relevantes y ninguna medición antropométrica."""
    preg = d[["AF_ord", "DM_dx", "HTA_dx", "AntFam", "EscolaridadOrd", "Ocupación"]].notna().sum(axis=1)
    pt = d["IMC_observado"]
    cin = d["Circunferencia de cintura"].notna()
    pa = d["Presión arterial sistólica"].notna() & d["Presión arterial diastólica"].notna()
    esencial = d["Edad"].notna() & d["Mujer"].notna()
    nivel = np.select(
        [~esencial, pt & cin & pa & (preg >= 5), (pt | cin) & (preg >= 4), (preg >= 4) | pt | cin],
        ["Insuficiente", "Completa", "Parcial", "Limitada"], "Insuficiente")
    puntaje = (40 * pt + 15 * cin + 15 * pa + 5 * d["Glucosa"].notna() + 25 * preg / 6) * esencial
    return pd.Series(nivel, index=d.index), pd.Series(np.round(puntaje, 0), index=d.index), preg


def modalidad_disponible(d, vars_C, n_preguntas):
    """D si hay peso y talla válidos (clasificación directa, NO predictiva). Para el modelo de referencia:
    C si hay cintura y presión; B si hay cintura; A si hay edad, sexo y ≥ 4 preguntas relevantes;
    'Insuficiente' en otro caso (no se estima probabilidad con sólo edad y sexo)."""
    tiene_cint = d["Circunferencia de cintura"].notna()
    tiene_pa = d["Presión arterial sistólica"].notna() & d["Presión arterial diastólica"].notna()
    esencial = d["Edad"].notna() & d["Mujer"].notna()
    modelo = np.where(~esencial, "Insuficiente",
                      np.where(tiene_cint & tiene_pa, "C",
                               np.where(tiene_cint, "B", np.where(n_preguntas >= 4, "A", "Insuficiente"))))
    directa = d["IMC_observado"] & (d["Edad"] >= EDAD_MINIMA)
    principal = np.where(d["Edad"] < EDAD_MINIMA, "No aplica (<20 años)", np.where(directa, "D", modelo))
    return pd.Series(principal, index=d.index), pd.Series(modelo, index=d.index)



# 5. ÍNDICES PREVENTIVOS: IVP integral, IVP básico y riesgo cardiometabólico

def _por_tramos(x, tramos):
    out = pd.Series(np.nan, index=x.index)
    for lo, hi, v in tramos:
        out[(x >= lo) & (x < hi)] = v
    return out


def _categoria(v, cortes):
    for lo, hi, nombre in cortes:
        if lo <= v < hi:
            return nombre
    return np.nan


def _indice(s, pesos, cortes, prefijo):
    W = pd.Series(pesos)
    s = s[W.index]
    base = (s.fillna(0) * W).sum(axis=1)
    falt = (s.isna() * W).sum(axis=1)
    out = pd.DataFrame(index=s.index)
    out[f"{prefijo}_min"] = (100 * base).round(1)
    out[f"{prefijo}_max"] = (100 * (base + falt)).round(1)
    out[f"{prefijo}_completitud"] = (1 - falt).round(3)
    out[prefijo] = out[f"{prefijo}_min"].where(falt == 0)
    cmin = out[f"{prefijo}_min"].map(lambda v: _categoria(v, cortes))
    cmax = out[f"{prefijo}_max"].map(lambda v: _categoria(v, cortes))
    out[f"{prefijo}_categoria"] = np.where(cmin == cmax, cmin, "Indeterminado (" + cmin.astype(str) + "–" + cmax.astype(str) + ")")
    for c in s:
        out[f"{prefijo}_dom_{c}"] = s[c]
    return out


def dominios_ivp(d, cfg=CONFIG_IVP):
    s = pd.DataFrame(index=d.index)
    imc_pre = d["IMC"].where(d["IMC"] < 30)                      # sólo aplica sin obesidad
    s_imc = _por_tramos(imc_pre, cfg["puntos_imc"])
    s_cin = pd.Series(np.where(d["Cintura_riesgo_alto"] == 1, 1.0, np.where(d["Cintura_riesgo"] == 1, 0.8, 0.0)),
                      index=d.index).where(d["Cintura_riesgo"].notna())
    s["antropometria"] = pd.concat([s_imc, s_cin], axis=1).max(axis=1, skipna=True)
    s["actividad"] = d["AF_ord"].map({int(k): v for k, v in cfg["puntos_actividad"].items()})
    s["antecedente"] = d["AntFam"]
    return s


def calcular_ivp(d, cfg=CONFIG_IVP, cfg_b=CONFIG_IVP_BASICO):
    s = dominios_ivp(d, cfg)
    integ = _indice(s, {k: v["peso"] for k, v in cfg["dominios"].items()}, cfg["cortes"], "IVP")
    basico = _indice(s[["actividad", "antecedente"]], {k: v["peso"] for k, v in cfg_b["dominios"].items()}, cfg_b["cortes"], "IVPb")
    out = integ.join(basico.drop(columns=[c for c in basico if "_dom_" in c]))
    obes = d["Obesidad"] == 1
    menor = d["Edad"] < EDAD_MINIMA
    for col in ["IVP_categoria", "IVPb_categoria"]:
        out.loc[obes, col] = "No aplica (obesidad confirmada)"
        out.loc[menor, col] = "No aplica (<20 años)"
    # Ventana de prevención temprana (contexto, NO suma puntos): adultos de 20–44 años con factores presentes
    out["Ventana_prevencion_temprana"] = (d["Edad"].between(20, 44) & ~obes &
                                          ((s["antropometria"] >= 0.7) | (s["actividad"] >= 0.6))).fillna(False)
    return out


def riesgo_cardiometabolico(d):
    """Indicadores cardiometabólicos (no es diagnóstico). Alto: diabetes o HTA diagnosticadas, PA ≥ 140/90 o
    glucosa casual ≥ 200. Moderado: PA 130–139/85–89 o glucosa 140–199. 'Sin indicadores' sólo si se midieron
    presión y se conocen los diagnósticos; si no se midió nada, 'No evaluado'."""
    pas, pad, glu = d["Presión arterial sistólica"], d["Presión arterial diastólica"], d["Glucosa"]
    pa_obs = pas.notna() & pad.notna()
    dx = (d["DM_dx"] == 1) | (d["HTA_dx"] == 1)
    alto = dx | (pa_obs & ((pas >= 140) | (pad >= 90))) | (glu >= 200)
    mod = (pa_obs & ((pas >= 130) | (pad >= 85))) | glu.between(140, 199.999)
    dx_conocido = d["DM_dx"].notna() & d["HTA_dx"].notna()
    nivel = np.select([alto, mod, pa_obs & dx_conocido, dx_conocido],
                      ["Alto", "Moderado", "Sin indicadores", "No evaluado (sin presión arterial)"], "No evaluado")
    return pd.Series(nivel, index=d.index)


# 6. ALERTAS CLÍNICAS (independientes de la obesidad)

def alertas_clinicas(d):
    pas, pad, glu = d["Presión arterial sistólica"], d["Presión arterial diastólica"], d["Glucosa"]
    spo2, temp, fc, fr = d["Saturación de oxígeno"], d["Temperatura corporal"], d["Frecuencia cardíaca (FCardiaca)"], d["Frecuencia respiratoria (FRespiratoria)"]
    cond = {
        "PA_URGENCIA": (pas >= 180) | (pad >= 110),
        "PA_ETAPA2": ((pas >= 160) | (pad >= 100)) & ~((pas >= 180) | (pad >= 110)),
        "PA_ETAPA1": ((pas >= 140) | (pad >= 90)) & ~((pas >= 160) | (pad >= 100)),
        "GLU_200": (glu >= 200) & (d["DM_dx"] != 1),
        "GLU_140": glu.between(140, 199.999) & (d["DM_dx"] != 1),
        "GLU_DM_DESCONTROL": (glu >= 200) & (d["DM_dx"] == 1),
        "SPO2_BAJA": spo2 < 90, "FIEBRE": temp >= 38.0,
        "FC_ALTERADA": (fc > 120) | (fc < 45), "FR_ALTERADA": fr > 24,
    }
    nivel_regla = {r[0]: r[1] for r in CONFIG_CLINICA["reglas"]}
    texto = {r[0]: r[2] for r in CONFIG_CLINICA["reglas"]}
    rango = {"Urgente": 3, "Prioritaria": 2, "Seguimiento": 1}
    niveles = pd.Series(0, index=d.index)
    motivos = pd.Series([[] for _ in range(len(d))], index=d.index)
    for k, m in cond.items():
        m = m.fillna(False)
        niveles = np.maximum(niveles, m * rango[nivel_regla[k]])
        for i in d.index[m]:
            motivos[i] = motivos[i] + [f"{texto[k]} [{nivel_regla[k]}]"]
    # v3: la presión arterial es la medición clínica básica; sin ella NO se declara "Sin alertas" (no se asume normal)
    pa_medida = d["Presión arterial sistólica"].notna() & d["Presión arterial diastólica"].notna()
    inv = {3: "Urgente", 2: "Prioritaria", 1: "Seguimiento", 0: "Sin alertas"}
    nivel = pd.Series(niveles, index=d.index).map(inv)
    nivel = nivel.where(pa_medida | (niveles > 0), "No evaluada (sin presión arterial)")
    return nivel, motivos



# 7. PERFIL OPERATIVO (criterios, idéntico en todas las modalidades)

PERFILES = {
    "P1": ("Adulto joven activo", "20–39 años, actividad física suficiente, sin diabetes ni hipertensión diagnosticadas."),
    "P2": ("Adulto joven con actividad insuficiente", "20–39 años, actividad insuficiente o inactiva, sin diagnósticos cardiometabólicos."),
    "P3": ("Adulto de mediana edad activo", "40–59 años, actividad suficiente, sin diagnósticos cardiometabólicos."),
    "P4": ("Adulto de mediana edad con actividad insuficiente", "40–59 años, actividad insuficiente o inactiva, sin diagnósticos cardiometabólicos."),
    "P5": ("Adulto mayor sin condición cardiometabólica diagnosticada", "60 años o más, sin diabetes ni hipertensión diagnosticadas."),
    "P6": ("Adulto con condición cardiometabólica diagnosticada", "20–59 años con diabetes y/o hipertensión diagnosticadas."),
    "P7": ("Adulto mayor con condición cardiometabólica", "60 años o más con diabetes y/o hipertensión diagnosticadas."),
    "P8": ("Persona con movilidad limitada", "Discapacidad motriz (cualquier edad adulta); requiere intervenciones adaptadas."),
}


def asignar_perfil(d):
    e, af, dx, mov = d["Edad"], d["AF_ord"], (d["DM_dx"] == 1) | (d["HTA_dx"] == 1), d["Movilidad_limitada"] == 1
    dx_conocido = d["DM_dx"].notna() & d["HTA_dx"].notna()
    activo = af == 2
    p = pd.Series("Indeterminado", index=d.index, dtype=object)
    p[(e >= 60) & ~dx & dx_conocido] = "P5"
    p[(e >= 60) & dx] = "P7"
    p[(e >= 20) & (e < 60) & dx] = "P6"
    m = (e >= 20) & (e < 60) & ~dx & dx_conocido & af.notna()
    p[m & (e < 40) & activo] = "P1"; p[m & (e < 40) & ~activo] = "P2"
    p[m & (e >= 40) & activo] = "P3"; p[m & (e >= 40) & ~activo] = "P4"
    p[mov & (e >= 20)] = "P8"
    p[e < EDAD_MINIMA] = "No aplica (<20 años)"
    motivo = pd.Series("", index=d.index)
    motivo[(p == "Indeterminado") & ~dx_conocido] = "Falta diagnóstico previo de diabetes o hipertensión"
    motivo[(p == "Indeterminado") & dx_conocido & af.isna()] = "Falta actividad física"
    return p, motivo



# Orientación DIFERENCIADA propuesta por perfil (v3.1).
ORIENTACION_PERFIL = {
    "P1": "Mantener la actividad física y reforzar alimentación saludable con estrategias grupales de bajo costo (escuela, trabajo, medios digitales); "
          "vigilar peso y cintura si hay sobrepeso.",
    "P2": "Activación física prioritaria y consejería nutricional; aprovechar la ventana de prevención temprana; considerar barreras de tiempo "
          "(perfil con mayor proporción de mujeres jóvenes).",
    "P3": "Vigilancia periódica de peso, cintura y presión arterial: la actividad suficiente no excluye exceso de peso ni presión elevada.",
    "P4": "Programa estructurado de actividad física y nutrición (mayor vulnerabilidad preventiva); tamizaje de presión arterial y glucosa.",
    "P5": "Tamizaje de hipertensión y diabetes no diagnosticadas; actividad física adaptada a la edad; materiales de lectura sencilla.",
    "P6": "Seguimiento del control cardiometabólico y nutricional en unidad médica; revisar adherencia; involucrar a la familia "
          "(antecedente familiar frecuente).",
    "P7": "Prioridad clínica: control de presión arterial y glucosa; actividad física segura; apoyo de cuidadores.",
    "P8": "Intervenciones adaptadas a la movilidad (actividad física adaptada, accesibilidad o visita domiciliaria); seguimiento nutricional "
          "y cardiometabólico.",
}
CORTES_EDAD_PERFIL = (40, 60)          # límites entre bandas de edad de los perfiles
MARGEN_EDAD_PERFIL = 2                 # ± años para advertir cercanía a un límite


def criterios_perfil(d):
    """Texto con los criterios EXPLÍCITOS que determinaron el perfil (transparencia de la regla)."""
    out = []
    for i in d.index:
        e, af, dm, hta, mov = d.at[i, "Edad"], d.at[i, "AF_ord"], d.at[i, "DM_dx"], d.at[i, "HTA_dx"], d.at[i, "Movilidad_limitada"]
        c = [f"edad {e:.0f}" if pd.notna(e) else "edad no capturada"]
        c.append("actividad física " + (ORDEN_AF[int(af)].lower() if pd.notna(af) else "no capturada"))
        c.append("diabetes dx: " + ({1: "sí", 0: "no"}.get(dm, "no capturado")) + " · hipertensión dx: " + ({1: "sí", 0: "no"}.get(hta, "no capturado")))
        if mov == 1: c.append("movilidad limitada")
        out.append(", ".join(c))
    return pd.Series(out, index=d.index)


def cercania_limite_perfil(d, perfil):
    """Advierte si la persona está cerca de un límite entre perfiles (la asignación por reglas es determinista; esto sustituye
    al 'grado de pertenencia', que sólo tiene sentido en métodos probabilísticos)."""
    msg = pd.Series(None, index=d.index, dtype=object)
    e = d["Edad"]
    for corte in CORTES_EDAD_PERFIL:
        cerca = (e - corte).abs() <= MARGEN_EDAD_PERFIL
        cerca &= perfil.isin(["P1", "P2", "P3", "P4", "P5"]) if corte == 40 else perfil.isin(["P3", "P4", "P5", "P6", "P7"])
        msg[cerca & msg.isna()] = f"Edad a ±{MARGEN_EDAD_PERFIL} años del límite de {corte}: el perfil cambiará con la edad; considerar también las orientaciones del perfil vecino"
    return msg



# 7-bis. CLUSTER ESTADÍSTICO (nivel 1, opcional) — sólo con variables OBSERVADAS

def asignar_cluster(d, cfg_cluster):
    if not cfg_cluster or not cfg_cluster.get("adoptado"):
        txt = (cfg_cluster or {}).get("motivo_corto", "No disponible (no se adoptó cluster estadístico)")
        return pd.Series(txt, index=d.index), pd.Series(np.nan, index=d.index)
    vs = cfg_cluster["variables"]
    ok = d[vs].notna().all(axis=1)
    etiqueta = pd.Series("", index=d.index, dtype=object)
    na = d.loc[~ok, vs].isna()
    if len(na):
        etiqueta[~ok] = ["No asignable (faltan: " + ", ".join(ETIQUETA_VAR.get(v, v) for v in vs if f[v]) + ")" for _, f in na.iterrows()]
    cid = pd.Series(np.nan, index=d.index)
    if ok.any():
        Z = cfg_cluster["escalador"].transform(d.loc[ok, vs].astype(float).to_numpy())
        k = cfg_cluster["modelo"].predict(Z)
        cid[ok] = k
        etiqueta[ok] = [cfg_cluster["nombres"].get(int(x), f"C{int(x) + 1}") for x in k]
    return etiqueta, cid



# 8. PRIORIZACIÓN E INTERVENCIONES (reglas PROVISIONALES para revisión por especialistas)

NIV = {"Baja": 1, "Media": 2, "Alta": 3}
OBES = ("Obesidad I", "Obesidad II", "Obesidad III")


def priorizar(d, r):
    cat = r["Clasificacion_nutricional"].fillna("")
    p, mod = r["Prob_obesidad"], r["Modalidad_modelo"]
    directa = r["Modalidad"] == "D"
    # --- Vía nutricional ---
    pn = pd.Series("Pendiente (información insuficiente)", index=d.index, dtype=object)
    pn[directa & cat.isin(["Obesidad II", "Obesidad III"])] = "Alta"
    pn[directa & (cat == "Obesidad I")] = "Media"
    pn[directa & (cat == "Bajo peso")] = "Media"                 # v3: el bajo peso NO es prioridad baja
    pn[directa & cat.isin(["Sobrepeso", "Peso normal"])] = "Baja"
    bc = ~directa & mod.isin(["B", "C"]) & p.notna()
    pn[bc & (p >= r["Umbral_alta"])] = "Alta"
    pn[bc & (p < r["Umbral_alta"]) & (p >= r["Umbral_operativo"])] = "Media"
    pn[bc & (p < r["Umbral_operativo"])] = "Baja (sin confirmar)"
    a = ~directa & (mod == "A") & p.notna()
    pn[a & (p >= r["Umbral_operativo"])] = "Media (preliminar: confirmar)"
    pn[a & (p < r["Umbral_operativo"])] = "Por confirmar (no descarta obesidad)"
    pn[r["Modalidad"].str.startswith("No aplica")] = "No aplica (<20 años)"
    # --- Vía preventiva (personas sin obesidad confirmada) ---
    ivc, ivb = r["IVP_categoria"].astype(str), r["IVPb_categoria"].astype(str)
    pp = pd.Series("Baja", index=d.index, dtype=object)
    pp[ivc.str.startswith("Alta")] = "Media"
    pp[ivc.str.startswith("Muy alta")] = "Alta"
    # Índice indeterminado: sólo el LÍMITE INFERIOR puede elevar la prioridad (no se asume lo peor ni lo mejor)
    ind = ivc.str.startswith("Indeterminado")
    pp[ind & (r["IVP_min"] >= 75)] = "Alta"
    pp[ind & (r["IVP_min"] >= 50) & (r["IVP_min"] < 75)] = "Media"
    resto = ind & (r["IVP_min"] < 50)
    pp[resto & (ivb == "Alta")] = "Media (preliminar, sólo preguntas)"
    pp[resto & ivb.isin(["Baja", "Moderada"])] = "Baja (preliminar, sólo preguntas)"
    pp[resto & ~ivb.isin(["Alta", "Baja", "Moderada"])] = "Por determinar (faltan datos)"
    pp[ivc.str.startswith("No aplica (obesidad")] = "No aplica (obesidad confirmada)"
    pp[ivc.str.startswith("No aplica (<20")] = "No aplica (<20 años)"
    # --- Vía clínica (independiente del modelo) ---
    al = r["Alerta_clinica"]
    pc = al.map({"Urgente": "Inmediata", "Prioritaria": "Alta", "Seguimiento": "Media", "Sin alertas": "Baja"}).fillna("No evaluada")
    # --- Prioridad global ---
    num = lambda s: s.str.extract(r"^(Alta|Media|Baja)")[0].map(NIV)
    n = pd.concat([num(pn), num(pp), pc.map({"Alta": 3, "Media": 2, "Baja": 1})], axis=1).max(axis=1)
    glob = n.map({3: "Alta", 2: "Media", 1: "Baja"}).fillna("Por completar (no descartar)")
    incompleta = r["Suficiencia"].isin(["Limitada", "Insuficiente"]) | (pc == "No evaluada") | \
        pn.str.startswith(("Por confirmar", "Pendiente", "Baja (sin"))
    glob[(glob == "Baja") & incompleta] = "Por completar (no descartar)"
    glob[r["Suficiencia"] == "Insuficiente"] = np.where(n[r["Suficiencia"] == "Insuficiente"] >= 3, "Alta", "Por completar (información insuficiente)")
    glob[pc == "Inmediata"] = "Inmediata (valoración clínica)"
    glob[r["Modalidad"].str.startswith("No aplica")] = "No aplica (<20 años)"
    motivos = []
    for i in d.index:
        m = []
        if pc[i] == "Inmediata": m.append("Alerta clínica urgente: " + "; ".join(r["Motivos_alerta"][i]))
        if str(pn[i]).startswith(("Alta", "Media")):
            m.append(f"Nutricional {pn[i].lower()}: " + (f"{cat[i]} por IMC medido" if directa[i] else f"probabilidad estimada {p[i]:.0%} (modalidad {mod[i]})"))
        if str(pp[i]).startswith(("Alta", "Media")): m.append(f"Preventiva {pp[i].lower()}: vulnerabilidad {ivc[i]}" + (f" (básica: {ivb[i]})" if ivc[i].startswith("Indeterminado") else ""))
        if pc[i] in ("Alta", "Media"): m.append(f"Valoración clínica {pc[i].lower()}: {'; '.join(r['Motivos_alerta'][i])}")
        if str(glob[i]).startswith("Por completar"):
            falt = []
            if not directa[i]: falt.append("peso y talla")
            if pc[i] == "No evaluada": falt.append("presión arterial")
            if r["Suficiencia"][i] in ("Limitada", "Insuficiente"): falt.append("preguntas o mediciones clave")
            m.append("Evaluación incompleta: faltan " + ", ".join(falt) + ". No debe interpretarse como riesgo bajo.")
        motivos.append(m or ["Sin factores que eleven la prioridad con la información completa disponible"])
    ivp_mid = ((r["IVP_min"] + r["IVP_max"]) / 2 / 100).where(~ivc.str.startswith("No aplica"), 0)
    nutr = np.where(cat.isin(["Obesidad II", "Obesidad III"]) & directa, 1.0, np.where((cat == "Obesidad I") & directa, 0.75,
                    np.where((cat == "Bajo peso") & directa, 0.6, np.where(directa, 0.0, p.fillna(0.5)))))
    clin = pc.map({"Inmediata": 1.0, "Alta": 0.75, "Media": 0.4, "Baja": 0.0, "No evaluada": 0.3}).fillna(0.3)
    score = 100 * (0.45 * clin + 0.35 * nutr + 0.20 * ivp_mid.fillna(0.5))
    return pn, pp, pc, glob, pd.Series(motivos, index=d.index), pd.Series(np.round(score, 1), index=d.index)


def orientar(d, r):
    res = []
    for i in d.index:
        if str(r["Modalidad"][i]).startswith("No aplica"):
            res.append([]); continue
        o = ["O1"]
        cat, p, directa = r["Clasificacion_nutricional"][i], r["Prob_obesidad"][i], r["Modalidad"][i] == "D"
        obes = directa and cat in OBES
        bajo = directa and cat == "Bajo peso"
        if obes or bajo or (directa and cat == "Sobrepeso") or (not directa and pd.notna(p) and p >= r["Umbral_operativo"][i]):
            o.append("O2")
        if d["AF_ord"][i] in (0, 1) or obes:
            o.append("O3")
        ivmin = r["IVP_min"][i] if "IVP_min" in r else 0
        if not obes and (str(r["IVP_categoria"][i]).startswith(("Alta", "Muy alta"))
                         or (str(r["IVP_categoria"][i]).startswith("Indeterminado") and (ivmin >= 50 or str(r["IVPb_categoria"][i]) == "Alta"))):
            o.append("O4")
        if not directa:
            o.append("O5")
        if obes or bajo:
            o.append("O6")
        al = r["Alerta_clinica"][i]
        if al in ("Prioritaria", "Seguimiento") or bajo:
            o.append("O7")
        if d["DM_dx"][i] == 1 or d["HTA_dx"][i] == 1 or r["Riesgo_cardiometabolico"][i] == "Alto":
            o.append("O8")
        if al == "Urgente":
            o.append("O9")
        if str(al).startswith("No evaluada") or pd.isna(d["Presión arterial sistólica"][i]):
            o.append("O10")
        if d["Movilidad_limitada"][i] == 1:
            o.append("AD")
        res.append(sorted(set(o), key=lambda x: (x == "AD", int(x[1:]) if x != "AD" else 99)))
    return pd.Series(res, index=d.index)


# 9. MODELOS: predicción, incertidumbre y umbrales

def _clave_grupo(sexo, banda):
    return f"{sexo}|{banda}"


def umbrales_por_persona(d, cfg_mod):
    u = cfg_mod["umbrales"]
    op = pd.Series(u["global"]["operativo"], index=d.index, dtype=float)
    al = pd.Series(u["global"]["alta"], index=d.index, dtype=float)
    if u.get("usar_por_grupo"):
        claves = [_clave_grupo(s, b) for s, b in zip(d["Sexo"], d["BandaEdad"])]
        op = pd.Series([u["grupo"].get(k, u["global"])["operativo"] for k in claves], index=d.index)
        al = pd.Series([max(u["grupo"].get(k, u["global"])["alta"], o) for k, o in zip(claves, op)], index=d.index)
    return op, al


class CalibradorPlatt:
    """Calibración logística (Platt) sobre el logit de la probabilidad del modelo base: monótona y suave,
    por lo que conserva diferencias individuales (la isotónica produce escalones)."""
    def fit(self, p, y):
        from sklearn.linear_model import LogisticRegression
        self.lr = LogisticRegression(C=1e6, max_iter=1000).fit(self._z(p), np.asarray(y))
        return self

    @staticmethod
    def _z(p):
        p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
        return np.log(p / (1 - p)).reshape(-1, 1)

    def predict(self, p):
        return self.lr.predict_proba(self._z(p))[:, 1]


class ModeloCalibrado:
    """Modelo base + calibración (Platt) ajustada en validación-1."""
    def __init__(self, base, calibrador):
        self.base, self.calibrador = base, calibrador

    def predict_proba(self, X):
        p = np.clip(self.calibrador.predict(self.base.predict_proba(X)[:, 1]), 1e-4, 1 - 1e-4)
        return np.column_stack([1 - p, p])


def predecir_modalidad(d, cfg_mod):
    X = d[cfg_mod["num"] + cfg_mod["cat"]]
    p = cfg_mod["modelo"].predict_proba(X)[:, 1]
    boot = np.column_stack([cfg_mod["calibrador"].predict(b.predict_proba(X)[:, 1]) for b in cfg_mod["bootstrap"]]) \
        if cfg_mod.get("bootstrap") else np.column_stack([p, p])
    return p, np.percentile(boot, 5, axis=1), np.percentile(boot, 95, axis=1)



# 10. EXPLICABILIDAD INDIVIDUAL

def _var_original(nombre_t, originales):
    n = nombre_t.split("__", 1)[-1].replace("missingindicator_", "")
    cands = [o for o in originales if n == o or n.startswith(o + "_") or n.startswith(o + " ")]
    return max(cands, key=len) if cands else n


def contribuciones(fila_d, cfg_mod):
    """Contribución de cada variable (escala log-odds) del modelo de la modalidad.
    Lineal → SHAP lineal exacto: coef·(x − media de entrenamiento). Árboles → TreeSHAP."""
    modelo = cfg_mod["modelo_sin_calibrar"]
    pre, est = modelo[:-1], modelo[-1]
    cols = cfg_mod["num"] + cfg_mod["cat"]
    Xt = np.asarray(pre.transform(fila_d[cols]), dtype=float)
    nombres = list(pre.get_feature_names_out())
    if hasattr(est, "coef_"):
        phi = est.coef_[0] * (Xt[0] - np.asarray(cfg_mod["media_transformada"]))
    else:
        import shap
        sv = shap.TreeExplainer(est).shap_values(Xt)
        phi = np.asarray(sv[1] if isinstance(sv, list) else sv)[0]
    orig = [_var_original(n, cols) for n in nombres]
    return pd.Series(phi, index=orig).groupby(level=0).sum()


def explicar(fila_d, fila_raw, cfg_mod, observadas, top=6):
    contrib = contribuciones(fila_d, cfg_mod)
    p_base = float(cfg_mod["modelo"].predict_proba(fila_d[cfg_mod["num"] + cfg_mod["cat"]])[:, 1][0])
    filas = []
    for var, c in contrib.reindex(contrib.abs().sort_values(ascending=False).index).items():
        obs = var in observadas
        ref = cfg_mod["referencia"].get(var)
        alt = fila_d.copy()
        alt[var] = ref
        p_alt = float(cfg_mod["modelo"].predict_proba(alt[cfg_mod["num"] + cfg_mod["cat"]])[:, 1][0])
        valor = _valor_legible(var, fila_d[var].iloc[0], fila_raw)
        filas.append({"variable": ETIQUETA_VAR.get(var, var), "valor": valor,
                      "efecto": "aumenta" if c > 0 else "disminuye",
                      "magnitud": "fuerte" if abs(c) >= 0.5 else ("moderada" if abs(c) >= 0.2 else "leve"),
                      "contribucion_logodds": round(float(c), 3),
                      "probabilidad_si_valor_de_referencia": round(p_alt, 3),
                      "cambio_vs_referencia_pp": round(100 * (p_base - p_alt), 1),
                      "tipo": TIPO_VAR.get(var, ""), "observada": bool(obs)})
    tabla = pd.DataFrame(filas)
    tabla_obs = tabla[tabla.observada]
    return tabla_obs.head(top), tabla[~tabla.observada]


def _valor_legible(var, v, fila_raw):
    if pd.isna(v):
        return "no capturado"
    if var == "Mujer":
        return "Mujer" if v == 1 else "Hombre"
    if var == "AF_ord":
        return ORDEN_AF[int(v)]
    if var == "EscolaridadOrd":
        return ORDEN_ESC[int(v)]
    if var in ("DM_dx", "HTA_dx", "AntFam"):
        return "Sí" if v == 1 else "No"
    if isinstance(v, (float, np.floating)):
        return f"{v:g}"
    return str(v)




# 11. EVALUACIÓN POR LOTES, FUNCIÓN CENTRAL Y FICHA

def evaluar_lote(df_raw, paquete):
    d, banderas = preparar_base(df_raw)
    mods = paquete["modalidades"]
    r = pd.DataFrame(index=d.index)
    r["ID_beneficiario"] = d["ID"]
    r["Suficiencia"], r["Suficiencia_puntaje"], npreg = suficiencia_informacion(d)
    r["Modalidad"], r["Modalidad_modelo"] = modalidad_disponible(d, mods["C"]["num_mediciones"], npreg)
    for k in ["Prob_obesidad", "Prob_IC90_inf", "Prob_IC90_sup", "Umbral_operativo", "Umbral_alta"]:
        r[k] = np.nan
    for m in ["A", "B", "C"]:
        idx = d.index[(r["Modalidad_modelo"] == m) & (d["Edad"] >= EDAD_MINIMA)]
        if len(idx):
            p, lo, hi = predecir_modalidad(d.loc[idx], mods[m])
            op, al = umbrales_por_persona(d.loc[idx], mods[m])
            r.loc[idx, "Prob_obesidad"], r.loc[idx, "Prob_IC90_inf"], r.loc[idx, "Prob_IC90_sup"] = p, lo, hi
            r.loc[idx, "Umbral_operativo"], r.loc[idx, "Umbral_alta"] = op.values, al.values
    r["Clasificacion_nutricional"] = d["Categoria_IMC"].where(d["IMC_observado"], "No disponible (sin peso y talla)")
    r["IMC"] = d["IMC"]
    imc = d["IMC"]
    r["IMC_cerca_de_corte"] = (imc.notna() & pd.concat([(imc - c).abs() < MARGEN_IMC_CORTE for c in (18.5, 25, 30, 35, 40)], axis=1).any(axis=1))
    zona_gris = (r["Prob_IC90_inf"] < r["Umbral_operativo"]) & (r["Prob_IC90_sup"] >= r["Umbral_operativo"])
    r["Estimacion_incierta"] = (zona_gris | (r["Modalidad_modelo"] == "A")) & (r["Modalidad"] != "D")
    r = r.join(calcular_ivp(d, paquete["config_ivp"], paquete["config_ivp_basico"]))
    r["Riesgo_cardiometabolico"] = riesgo_cardiometabolico(d)
    r["Alerta_clinica"], r["Motivos_alerta"] = alertas_clinicas(d)
    r["Cluster_estadistico"], r["Cluster_id"] = asignar_cluster(d, paquete.get("cluster"))
    r["Perfil_id"], r["Perfil_motivo_indeterminado"] = asignar_perfil(d)
    r["Perfil"] = r["Perfil_id"].map(lambda k: PERFILES[k][0] if k in PERFILES else k)
    r["Perfil_cercania_limite"] = cercania_limite_perfil(d, r["Perfil_id"])
    pn, pp, pc, glob, motivos, score = priorizar(d, r)
    r["Prioridad_nutricional"], r["Prioridad_preventiva"], r["Valoracion_clinica"] = pn, pp, pc
    r["Prioridad"], r["Motivos_prioridad"], r["Puntaje_ordenamiento"] = glob, motivos, score
    r["Orientaciones"] = orientar(d, r)
    r["Banderas_calidad"] = pd.Series([[] for _ in range(len(d))], index=d.index, dtype=object)
    con = banderas.index[banderas.any(axis=1)]
    if len(con):
        r.loc[con, "Banderas_calidad"] = pd.Series([list(banderas.columns[banderas.loc[i].to_numpy()]) for i in con], index=con)
    return r, d


def _factores_observados(d1, r1):
    """Factores relevantes OBSERVADOS en lenguaje sencillo (para modalidad D o como complemento)."""
    f = []
    af = d1["AF_ord"].iloc[0]
    if af in (0, 1): f.append({"factor": "Actividad física " + ORDEN_AF[int(af)].lower(), "tipo": "Modificable", "efecto": "aumenta vulnerabilidad"})
    if af == 2: f.append({"factor": "Actividad física suficiente", "tipo": "Modificable", "efecto": "protector"})
    if d1["Cintura_riesgo"].iloc[0] == 1:
        f.append({"factor": f"Cintura de {d1['Circunferencia de cintura'].iloc[0]:g} cm (riesgo)", "tipo": "Indicador antropométrico", "efecto": "aumenta vulnerabilidad"})
    if d1["AntFam"].iloc[0] == 1: f.append({"factor": "Antecedente familiar de diabetes", "tipo": "No modificable", "efecto": "aumenta riesgo"})
    if d1["DM_dx"].iloc[0] == 1: f.append({"factor": "Diabetes diagnosticada", "tipo": "Antecedente clínico", "efecto": "requiere seguimiento"})
    if d1["HTA_dx"].iloc[0] == 1: f.append({"factor": "Hipertensión diagnosticada", "tipo": "Antecedente clínico", "efecto": "requiere seguimiento"})
    if d1["Movilidad_limitada"].iloc[0] == 1: f.append({"factor": "Movilidad limitada", "tipo": "Necesidad de apoyo", "efecto": "adaptar intervenciones"})
    return f


def _sugerencias(d1, r1):
    sug = []
    if not d1["IMC_observado"].iloc[0]:
        sug.append("Medir peso y talla: permite la clasificación nutricional directa (modalidad D)")
    if pd.isna(d1["Circunferencia de cintura"].iloc[0]):
        sug.append("Medir circunferencia de cintura (cinta métrica): mayor valor predictivo y bajo costo")
    if pd.isna(d1["Presión arterial sistólica"].iloc[0]) or pd.isna(d1["Presión arterial diastólica"].iloc[0]):
        sug.append("Medir presión arterial: sin ella la valoración clínica queda NO evaluada (no se asume normal)")
    if pd.isna(d1["Glucosa"].iloc[0]) and (d1["DM_dx"].iloc[0] == 1 or d1["AntFam"].iloc[0] == 1 or (d1["Edad"].iloc[0] or 0) >= 40):
        sug.append("Glucosa capilar: recomendable por antecedentes o edad (sin ayuno se interpreta como casual)")
    if r1["IMC_cerca_de_corte"]:
        sug.append("Repetir peso y talla: el IMC está cerca de un punto de corte y el error de medición puede cambiar la categoría")
    for v, txt in [("AF_ord", "actividad física"), ("DM_dx", "diagnóstico previo de diabetes"), ("HTA_dx", "diagnóstico previo de hipertensión"),
                   ("AntFam", "antecedente familiar de diabetes")]:
        if pd.isna(d1[v].iloc[0]):
            sug.append(f"Preguntar {txt}")
    return sug


def _bloque_perfil(d1, r1, paquete):
    pid = r1["Perfil_id"]; car = (paquete.get("perfiles_caracterizacion") or {}).get(pid, {})
    asignado = pid in PERFILES
    return {"id": pid, "nombre": r1["Perfil"],
            "tipo": "Perfil operativo por criterios (regla explícita; NO es un cluster descubierto por aprendizaje automático)",
            "descripcion": PERFILES[pid][1] if asignado else None,
            "criterios_aplicados": criterios_perfil(d1).iloc[0],
            "caracteristicas_del_perfil": car.get("rasgos") if asignado else None,
            "necesidades_frecuentes_en_el_perfil": car.get("necesidades") if asignado else None,
            "orientacion_diferenciada_propuesta": ORIENTACION_PERFIL.get(pid) if asignado else None,
            "pertenencia": ("No aplica: asignación determinista por reglas" if asignado else None),
            "cercania_a_limite": None if pd.isna(r1["Perfil_cercania_limite"]) else r1["Perfil_cercania_limite"],
            "motivo_no_asignado": None if asignado else (r1["Perfil_motivo_indeterminado"] or pid),
            "referencia": car.get("fuente")}


def evaluar_beneficiario(datos_persona: dict, paquete: dict, como_json=False):
    """Núcleo de la aplicación de brigadas. Recibe un diccionario con cualquier subconjunto de las 25 columnas
    originales. Devuelve (resultado: dict, tabla: DataFrame de una fila). No inventa valores faltantes: el modelo
    usa imputación estadística interna y se reporta qué variables fueron imputadas."""
    raw = pd.DataFrame([{c: datos_persona.get(c, np.nan) for c in COLUMNAS_ORIGINALES}])
    r, d1 = evaluar_lote(raw, paquete)
    r1 = r.iloc[0]
    meta = paquete["metadatos"]
    descartados, advertencias = [], [AVISO_USO]
    for b in r1["Banderas_calidad"]:
        if b.startswith("fuera_rango_"):
            v = b.replace("fuera_rango_", ""); descartados.append(f"{v} = {datos_persona.get(v)} (fuera de rango plausible; descartado, no imputado)")
        elif b == "presion_incoherente":
            descartados.append("Presión arterial (sistólica ≤ diastólica; ambas descartadas, repetir medición)")
        elif b == "imc_implausible_por_peso_talla":
            descartados.append("IMC calculado implausible: peso o talla con error de captura")
        elif b == "talla_convertida_de_cm":
            advertencias.append("La talla se capturó en centímetros y se convirtió a metros.")
        elif b.startswith("categoria_desconocida_"):
            c = b.replace("categoria_desconocida_", "")
            advertencias.append(f"Categoría no reconocida en «{c}» ('{datos_persona.get(c)}'): se trata como no informada.")
            descartados.append(f"{c} = '{datos_persona.get(c)}' (categoría no reconocida; se trata como no informada)")
        elif b == "imc_capturado_discrepante":
            advertencias.append("El IMC capturado no coincide con peso/talla; se usa el IMC calculado.")
    if d1["Derechohabiencia_contributiva"].iloc[0] == 1:
        advertencias.append("Derechohabiencia contributiva: verificar elegibilidad para Cuidar tu Salud.")
    validos = {}
    for c in COLUMNAS_ORIGINALES:
        v = d1[c].iloc[0]
        if c in ("IMC",) or pd.isna(v) or (c in CATEGORIAS and v not in CATEGORIAS[c]):
            continue
        validos[c] = float(v) if isinstance(v, (int, float, np.floating, np.integer)) else str(v)
    faltantes = [c for c in COLUMNAS_ORIGINALES if c not in ("ID", "IMC", "Código postal", "Unidad médica (CLUES)") and c not in validos]
    modalidad, m_ref = r1["Modalidad"], r1["Modalidad_modelo"]
    directa = modalidad == "D"
    estado = "EVALUADO"
    if modalidad.startswith("No aplica"):
        estado = "NO APLICA: menor de 20 años (usar IMC para la edad, OMS 2007)"
    elif r1["Suficiencia"] == "Insuficiente":
        estado = "EVALUACIÓN INSUFICIENTE: se requieren al menos 4 preguntas clave o una medición antropométrica"
    # Probabilidad: resultado principal SÓLO cuando no hay IMC (modalidades A/B/C)
    prob, prob_ref = None, None
    factores_modelo, imputadas = pd.DataFrame(), []
    if m_ref in ("A", "B", "C") and not modalidad.startswith("No aplica"):
        cfg = paquete["modalidades"][m_ref]
        observadas = [v for v in cfg["num"] + cfg["cat"] if pd.notna(d1[v].iloc[0])]
        imputadas = [ETIQUETA_VAR.get(v, v) for v in cfg["num"] + cfg["cat"] if v not in observadas]
        auc = paquete["modalidades"][m_ref]["metricas_prueba"]["AUC-ROC"]
        bloque = {"valor": round(float(r1["Prob_obesidad"]), 3), "IC90": [round(float(r1["Prob_IC90_inf"]), 3), round(float(r1["Prob_IC90_sup"]), 3)],
                  "nota_IC90": "Incertidumbre de la ESTIMACIÓN del modelo (remuestreo), no certeza sobre la persona: entre personas con este valor, "
                               "aproximadamente esa proporción tiene obesidad.",
                  "modelo": f"Modalidad {m_ref} ({cfg['algoritmo']})", "AUC_prueba_sintetica": round(auc, 3)}
        if directa:
            prob_ref = {**bloque, "nota": "Información analítica secundaria: el IMC medido prevalece. Una discrepancia no cambia la clasificación."}
        else:
            factores_modelo, _ = explicar(d1, datos_persona, cfg, observadas)
            if m_ref == "A":
                bloque["interpretacion"] = ("Estimación PRELIMINAR con capacidad limitada (sólo preguntas). Orienta a quién medir primero; "
                                            "una probabilidad baja NO descarta obesidad.")
            else:
                bloque["interpretacion"] = "Probabilidad de tener obesidad hoy (IMC ≥ 30) sin peso y talla; confirmar con medición."
            if r1["Estimacion_incierta"] and m_ref != "A":
                bloque["interpretacion"] += " El intervalo cruza el umbral operativo: estimación incierta."
            prob = bloque
            if imputadas:
                advertencias.append("Variables no capturadas, imputadas estadísticamente SÓLO dentro del modelo: " + ", ".join(imputadas)
                                    + ". No se registran como datos de la persona.")
    if estado.startswith("EVALUACIÓN INSUFICIENTE"):
        prob = {"valor": None, "interpretacion": "No estimable: información insuficiente (no se generan estimaciones con sólo edad y sexo)."}
    nutr = {"IMC": None if pd.isna(r1["IMC"]) else float(r1["IMC"]),
            "clasificacion": r1["Clasificacion_nutricional"] if not modalidad.startswith("No aplica") else "Requiere IMC para la edad (OMS 2007)",
            "fuente": "Medición directa (peso y talla)" if directa else "No disponible"}
    if r1["IMC_cerca_de_corte"]:
        nutr["advertencia_medicion"] = (f"IMC a menos de {MARGEN_IMC_CORTE} kg/m² de un punto de corte: un error típico de medición "
                                        "(≈0.5 kg o ≈1 cm) puede cambiar la categoría. Repetir la medición.")
    ivp = {"constructo": "Vulnerabilidad al exceso de peso (NO es probabilidad de desarrollar obesidad)",
           "IVP_integral": None if pd.isna(r1["IVP"]) else float(r1["IVP"]),
           "IVP_integral_intervalo": [float(r1["IVP_min"]), float(r1["IVP_max"])],
           "nivel_integral": r1["IVP_categoria"],
           "IVP_basico_preguntas": None if pd.isna(r1["IVPb"]) else float(r1["IVPb"]), "nivel_basico": r1["IVPb_categoria"],
           "dominios": {k.replace("IVP_dom_", ""): (None if pd.isna(r1[k]) else round(float(r1[k]), 2)) for k in r.columns if k.startswith("IVP_dom_")},
           "ventana_prevencion_temprana": bool(r1["Ventana_prevencion_temprana"])}
    al_nivel = r1["Alerta_clinica"]
    no_eval = [n for n, c in [("presión arterial", "Presión arterial sistólica"), ("glucosa", "Glucosa"),
                               ("saturación de oxígeno", "Saturación de oxígeno"), ("temperatura", "Temperatura corporal")] if pd.isna(d1[c].iloc[0])]
    if directa or m_ref in ("A", "B", "C"):
        factores = {"fuente": "modelo de referencia (contribuciones de variables observadas)" if (not directa and len(factores_modelo)) else
                    "factores observados (con IMC medido, la clasificación no depende del modelo)",
                    "aumentan": factores_modelo[factores_modelo.efecto == "aumenta"].to_dict("records") if len(factores_modelo) else
                    [f for f in _factores_observados(d1, r1) if f["efecto"] in ("aumenta vulnerabilidad", "aumenta riesgo", "requiere seguimiento")],
                    "disminuyen": factores_modelo[factores_modelo.efecto == "disminuye"].to_dict("records") if len(factores_modelo) else
                    [f for f in _factores_observados(d1, r1) if f["efecto"] == "protector"],
                    "otros": [f for f in _factores_observados(d1, r1) if f["efecto"] == "adaptar intervenciones"]}
    else:
        factores = {"fuente": "no disponible", "aumentan": [], "disminuyen": [], "otros": []}
    orient = [{"codigo": c, "orientacion": ORIENTACIONES[c][0], "tipo": ORIENTACIONES[c][1]} for c in r1["Orientaciones"]]
    res = {
        "id_evaluacion": str(uuid.uuid4()),
        "id_beneficiario": None if pd.isna(r1["ID_beneficiario"]) else str(r1["ID_beneficiario"]),
        "estado": estado,
        "datos_validos_capturados": validos,
        "datos_descartados": descartados,
        "informacion_faltante": faltantes,
        "suficiencia": {"nivel": r1["Suficiencia"], "puntaje_0_100": float(r1["Suficiencia_puntaje"])},
        "modalidad": {"utilizada": modalidad, "modelo_de_referencia": m_ref if m_ref != "Insuficiente" else None},
        "estado_nutricional": nutr,
        "probabilidad_obesidad_actual": prob,
        "referencia_analitica_secundaria": prob_ref,
        "vulnerabilidad_preventiva": ivp,
        "riesgo_cardiometabolico": r1["Riesgo_cardiometabolico"],
        "cluster_estadistico": r1["Cluster_estadistico"],
        "perfil_operativo": _bloque_perfil(d1, r1, paquete),
        "segmentacion": {k: v for k, v in (paquete.get("segmentacion") or {}).items() if k in ("arquitectura", "decision", "evidencia_resumida", "version")},
        "factores_relevantes": factores,
        "valoracion_clinica": {"nivel": r1["Valoracion_clinica"], "indicadores": r1["Motivos_alerta"], "no_evaluados": no_eval},
        "prioridad": {"nutricional": r1["Prioridad_nutricional"], "preventiva": r1["Prioridad_preventiva"],
                      "clinica": r1["Valoracion_clinica"], "global": r1["Prioridad"], "motivos": r1["Motivos_prioridad"],
                      "puntaje_ordenamiento": float(r1["Puntaje_ordenamiento"])},
        "orientaciones_intervencion": orient,
        "mediciones_complementarias": _sugerencias(d1, r1),
        "limitaciones_y_advertencias": advertencias,
        "version_modelo": meta["version_modelo"], "origen_datos_entrenamiento": meta["origen_datos"],
        "fecha_evaluacion": datetime.now().isoformat(timespec="seconds"),
    }
    plano = {"id_evaluacion": res["id_evaluacion"], "id_beneficiario": res["id_beneficiario"], "estado": estado,
             "suficiencia": r1["Suficiencia"], "modalidad": modalidad, "modelo_referencia": m_ref,
             "IMC": nutr["IMC"], "clasificacion_nutricional": nutr["clasificacion"],
             "probabilidad_obesidad": None if not prob else prob.get("valor"),
             "IVP_integral": ivp["IVP_integral"], "nivel_vulnerabilidad": ivp["nivel_integral"], "IVP_basico": ivp["IVP_basico_preguntas"],
             "nivel_vulnerabilidad_basico": ivp["nivel_basico"], "riesgo_cardiometabolico": res["riesgo_cardiometabolico"],
             "cluster_estadistico": res["cluster_estadistico"], "perfil_id": r1["Perfil_id"], "perfil_nombre": r1["Perfil"],
             "perfil_cercania_limite": res["perfil_operativo"]["cercania_a_limite"],
             "prioridad_nutricional": r1["Prioridad_nutricional"], "prioridad_preventiva": r1["Prioridad_preventiva"],
             "valoracion_clinica": r1["Valoracion_clinica"], "prioridad_global": r1["Prioridad"],
             "orientaciones": ",".join(r1["Orientaciones"]), "version_modelo": meta["version_modelo"],
             "origen_datos_entrenamiento": meta["origen_datos"], "fecha_evaluacion": res["fecha_evaluacion"]}
    tabla = pd.DataFrame([plano])
    if como_json:
        return json.dumps(res, ensure_ascii=False, indent=2, default=str), tabla
    return res, tabla


def ficha_beneficiario(res: dict) -> str:
    """Ficha individual en lenguaje sencillo para el personal de brigada."""
    L = []
    a = L.append
    a(f"FICHA DE EVALUACIÓN · {res['id_beneficiario'] or 'sin ID'} · {res['fecha_evaluacion']}")
    a(f"Estado: {res['estado']} · Información: {res['suficiencia']['nivel']} ({res['suficiencia']['puntaje_0_100']:.0f}/100) · Modalidad: {res['modalidad']['utilizada']}")
    if res["datos_descartados"]:
        a("⚠ Datos descartados: " + " | ".join(res["datos_descartados"]))
    n = res["estado_nutricional"]
    if n["IMC"] is not None:
        a(f"ESTADO NUTRICIONAL: IMC {n['IMC']:.1f} → {n['clasificacion']} (medición directa)")
        if n.get("advertencia_medicion"): a("   ⚠ " + n["advertencia_medicion"])
    else:
        p = res["probabilidad_obesidad_actual"]
        if p and p.get("valor") is not None:
            a(f"ESTADO NUTRICIONAL: sin peso y talla · probabilidad estimada de obesidad hoy {p['valor']:.0%} "
              f"(IC90 del modelo {p['IC90'][0]:.0%}–{p['IC90'][1]:.0%}; de cada 100 personas con este valor, ~{p['valor'] * 100:.0f} tienen obesidad)")
            a("   " + p["interpretacion"])
        else:
            a("ESTADO NUTRICIONAL: no determinado (información insuficiente)")
    v = res["vulnerabilidad_preventiva"]
    if not str(v["nivel_integral"]).startswith("No aplica"):
        txt = f"{v['IVP_integral']:.0f}" if v["IVP_integral"] is not None else f"{v['IVP_integral_intervalo'][0]:.0f}–{v['IVP_integral_intervalo'][1]:.0f} (parcial)"
        a(f"VULNERABILIDAD AL EXCESO DE PESO: {v['nivel_integral']} (IVP {txt}; básico por preguntas: {v['nivel_basico']}). No es una probabilidad futura.")
        if v["ventana_prevencion_temprana"]: a("   Ventana de prevención temprana (20–44 años con factores presentes).")
    else:
        a(f"VULNERABILIDAD PREVENTIVA: {v['nivel_integral']}")
    a(f"RIESGO CARDIOMETABÓLICO: {res['riesgo_cardiometabolico']}")
    po = res["perfil_operativo"]
    if po["descripcion"]:
        a(f"PERFIL OPERATIVO (por criterios): {po['id']} · {po['nombre']} — {po['criterios_aplicados']}")
        if po.get("caracteristicas_del_perfil"): a("   En este perfil predominan: " + po["caracteristicas_del_perfil"])
        if po.get("orientacion_diferenciada_propuesta"): a("   Enfoque sugerido (provisional): " + po["orientacion_diferenciada_propuesta"])
        if po.get("cercania_a_limite"): a("   ⚠ " + po["cercania_a_limite"])
    else:
        a(f"PERFIL OPERATIVO: no asignado — {po['motivo_no_asignado']}")
    a(f"SEGMENTACIÓN ESTADÍSTICA: {res['cluster_estadistico']}")
    f = res["factores_relevantes"]
    if f["aumentan"]:
        a("FACTORES QUE AUMENTAN: " + "; ".join(x.get("variable", x.get("factor")) + (f" ({x['valor']})" if "valor" in x else "") for x in f["aumentan"][:5]))
    if f["disminuyen"]:
        a("FACTORES QUE DISMINUYEN: " + "; ".join(x.get("variable", x.get("factor")) + (f" ({x['valor']})" if "valor" in x else "") for x in f["disminuyen"][:3]))
    c = res["valoracion_clinica"]
    a(f"VALORACIÓN CLÍNICA: {c['nivel']}" + (" · " + "; ".join(c["indicadores"]) if c["indicadores"] else "") +
      (f" · No evaluado: {', '.join(c['no_evaluados'])}" if c["no_evaluados"] else ""))
    pr = res["prioridad"]
    a(f"PRIORIDAD GLOBAL: {pr['global']}  (nutricional: {pr['nutricional']} · preventiva: {pr['preventiva']} · clínica: {pr['clinica']})")
    for m in pr["motivos"]: a("   · " + m)
    a("ORIENTACIONES: " + "; ".join(f"{o['codigo']} {o['orientacion']} [{o['tipo']}]" for o in res["orientaciones_intervencion"]))
    if res["mediciones_complementarias"]:
        a("COMPLETAR: " + "; ".join(res["mediciones_complementarias"]))
    a(f"Modelo {res['version_modelo']} · {res['origen_datos_entrenamiento']} · prototipo: no sustituye el juicio profesional.")
    return "\n".join(L)


def guardar_evaluacion(tabla, ruta_csv):
    import os
    t = tabla.copy()
    t["ORIGEN_REGISTRO"] = "CAPTURA_BRIGADA"
    t.to_csv(ruta_csv, mode="a", index=False, header=not os.path.exists(ruta_csv), encoding="utf-8-sig")
    return t