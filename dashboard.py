"""Dashboard 'Cuidar tu Salud' dentro de la app.

Replica las páginas del tablero de referencia con las mismas definiciones de los indicadores.
Lee la población de referencia (base sintética) cargada con cargar_poblacion.py.
"""
import altair as alt
import pandas as pd
import streamlit as st

import almacen
from dashboard_datos import SIN_CLASIF, kpis_priorizacion, kpis_resumen, kpis_vulnerabilidad

alt.themes.register("cts_claro", lambda: {"config": {
    "background": "#FFFFFF",
    "view": {"fill": "#FFFFFF", "stroke": None},
    "axis": {"labelColor": "#1F2937", "titleColor": "#1F2937", "gridColor": "#E5E7EB", "domainColor": "#9CA3AF"},
    "legend": {"labelColor": "#1F2937", "titleColor": "#1F2937"},
    "title": {"color": "#1F2937"},
}})
alt.themes.enable("cts_claro")

AZUL = "#1A9AD6"
NARANJA = "#FF8A2B"
TEXTO = "#1F2937"
GRIS_TEXTO = "#6B7280"

ORDEN_GRUPO_EDAD = ["20-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+"]
ROJO = "#D62828"
ORDEN_PRIORIDAD = ["Baja", "Media", "Alta", "Inmediata (valoración clínica)",
                   "Por completar (no descartar)", "Por completar (información insuficiente)",
                   "No aplica (<20 años)"]
ORDEN_NIVEL = ["No aplica (obesidad confirmada)", "No aplica (<20 años)", "Baja", "Moderada", "Alta", "Muy alta",
               "Indeterminado (Baja–Moderada)", "Indeterminado (Baja–Alta)", "Indeterminado (Moderada–Alta)",
               "Indeterminado (Baja–Muy alta)", "Indeterminado (Moderada–Muy alta)", "Indeterminado (Alta–Muy alta)"]


@st.cache_data(show_spinner="Cargando población de referencia...")
def poblacion() -> pd.DataFrame:
    return almacen.leer_poblacion()


def _espacio(px: int = 36) -> None:
    """Espacio vertical entre bloques de una misma página."""
    st.markdown(f'<div style="height:{px}px"></div>', unsafe_allow_html=True)


def _tarjetas(elementos: list) -> None:
    """Tarjetas de cifras: lista de (etiqueta, valor, es_porcentaje)."""
    columnas = st.columns(len(elementos), gap="large")
    for columna, (etiqueta, valor, es_pct) in zip(columnas, elementos):
        if es_pct:
            texto = f"{valor:,.2f}%"
        elif isinstance(valor, int) and valor >= 1000:
            texto = _mil(valor)
        else:
            texto = f"{valor:,}"
        columna.metric(etiqueta, texto)


def _barras(df: pd.DataFrame, categoria: str, titulo: str, orden: list | None = None, color: str = AZUL):
    """Barras horizontales. Con orden, las barras siguen exactamente esa secuencia (arriba a abajo);
    las categorías que no estén en la lista se agregan al final. df debe traer categoria y 'Total'."""
    if orden:
        posicion = {c: i for i, c in enumerate(orden)}
        df = (df.assign(_pos=df[categoria].map(lambda c: posicion.get(c, len(orden))))
                .sort_values(["_pos", "Total"], ascending=[True, False])
                .drop(columns="_pos")
                .reset_index(drop=True))
        eje = alt.Y(f"{categoria}:N", sort=list(df[categoria]), title=None,
                    axis=alt.Axis(labelLimit=400))
    else:
        eje = alt.Y(f"{categoria}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=400))
    grafica = (
        alt.Chart(df)
        .mark_bar(color=color, cornerRadiusEnd=2, size=18)
        .encode(x=alt.X("Total:Q", title=None), y=eje, tooltip=[categoria, alt.Tooltip("Total:Q", format=",")])
        .properties(title=titulo, height=max(160, 40 * len(df)))
    )
    st.altair_chart(grafica, width="stretch")


COLORES_CLASIFICACION = {
    "Bajo peso": "#0FA3B1",
    "Peso normal": "#2E9E6B",
    "Sobrepeso": "#F28C28",
    "Obesidad I": "#E6007E",
    "Obesidad II": "#B0175A",
    "Obesidad III": "#7A1024",
    SIN_CLASIF: "#9CA3AF",
}


def _restablecer_filtros(prefijo: str) -> None:
    st.session_state[f"{prefijo}_municipio"] = "Todas"
    st.session_state[f"{prefijo}_sexo"] = "Todas"
    st.session_state[f"{prefijo}_grupo"] = "Todas"


def _filtros(prefijo: str, df_base: pd.DataFrame, con_reinicio: bool = False) -> pd.DataFrame:
    """Filtros de cada sección: municipio, sexo y grupo de edad, como en el tablero de referencia."""
    municipios = sorted(df_base["Municipio"].dropna().unique())
    c1, c2, c3 = st.columns([2, 1, 1], gap="large")
    municipio = c1.selectbox("Municipio", ["Todas"] + municipios, key=f"{prefijo}_municipio")
    sexo = c2.selectbox("Sexo", ["Todas", "Femenino", "Masculino"], key=f"{prefijo}_sexo")
    grupo = c3.selectbox("Grupo de edad", ["Todas"] + ORDEN_GRUPO_EDAD, key=f"{prefijo}_grupo")
    if con_reinicio:
        st.button("Restablecer filtros", key=f"{prefijo}_restablecer",
                  on_click=_restablecer_filtros, args=(prefijo,))
    df = df_base
    if municipio != "Todas":
        df = df[df["Municipio"] == municipio]
    if sexo != "Todas":
        df = df[df["Sexo"] == sexo]
    if grupo != "Todas":
        df = df[df["GrupoEdad"] == grupo]
    st.caption(f"Registros con los filtros actuales: {len(df):,} de {len(df_base):,}")
    return df


def _barras_clasificacion(df: pd.DataFrame, titulo: str) -> None:
    """Barras horizontales de clasificación nutricional, cada categoría con su color."""
    datos = df["Clasificacion_nutricional"].value_counts().rename_axis("Clasificacion").reset_index(name="Total")
    dominio = [c for c in COLORES_CLASIFICACION if c in set(datos["Clasificacion"])]
    grafica = (
        alt.Chart(datos)
        .mark_bar(cornerRadiusEnd=3)
        .encode(
            x=alt.X("Total:Q", title=None),
            y=alt.Y("Clasificacion:N", sort="-x", title=None),
            color=alt.Color("Clasificacion:N", legend=None,
                            scale=alt.Scale(domain=dominio, range=[COLORES_CLASIFICACION[c] for c in dominio])),
            tooltip=["Clasificacion", alt.Tooltip("Total:Q", format=",")],
        )
        .properties(title=titulo, height=max(300, 36 * len(datos)))
    )
    st.altair_chart(grafica, width="stretch")


def _columnas(df: pd.DataFrame, categoria: str, titulo: str, orden: list) -> None:
    """Columnas verticales ordenadas (por ejemplo, grupos de edad)."""
    datos = df[categoria].value_counts().rename_axis(categoria).reset_index(name="Total")
    grafica = (
        alt.Chart(datos)
        .mark_bar(color=AZUL, cornerRadiusEnd=3)
        .encode(
            x=alt.X(f"{categoria}:N", sort=orden, title=None),
            y=alt.Y("Total:Q", title=None),
            tooltip=[categoria, alt.Tooltip("Total:Q", format=",")],
        )
        .properties(title=titulo, height=340)
    )
    st.altair_chart(grafica, width="stretch")


def _encabezado_pagina(titulo: str, subtitulo: str | None = None) -> None:
    subtitulo = subtitulo or "POBLACIÓN DE 20 AÑOS O MÁS · DATOS SINTÉTICOS - no representan prevalencias reales de Nuevo León"
    st.markdown(
        f"""<div style="background:{AZUL};color:#fff;padding:14px 18px;border-radius:10px;margin:8px 0 28px 0;">
        <div style="font-size:1.9rem;font-weight:700;">Cuidar tu Salud &nbsp;|&nbsp; {titulo}</div>
        <div style="font-size:0.95rem;font-weight:700;margin-top:4px;">{subtitulo}</div>
        </div>""",
        unsafe_allow_html=True,
    )


def _pagina_resumen(df_base: pd.DataFrame) -> None:
    _encabezado_pagina("Resumen general", "POBLACIÓN DE 20 AÑOS O MÁS")
    df = _filtros("f01", df_base, con_reinicio=True)
    k = kpis_resumen(df)
    _tarjetas([
        ("Total beneficiarios", k["Total Beneficiarios"], False),
        ("Total municipios", k["Total Municipios"], False),
        ("Prevalencia sobrepeso", k["Prevalencia Sobrepeso %"], True),
        ("Prevalencia obesidad", k["Prevalencia Obesidad %"], True),
        ("Sobrepeso y obesidad", k["Prevalencia Sobrepeso y Obesidad %"], True),
    ])
    _espacio(24)
    c1 = c2 = c3 = st.container()
    with c1:
        sexo = df["Sexo"].value_counts().rename_axis("Sexo").reset_index(name="Total")
        _barras(sexo, "Sexo", "Distribución por sexo")
    with c2:
        _columnas(df, "GrupoEdad", "Grupos de edad", ORDEN_GRUPO_EDAD)
    with c3:
        _barras_clasificacion(df, "Clasificación nutricional")
    _espacio(24)
    st.markdown("**Indicadores complementarios**")
    perfil_det = round(100 * (df["Perfil_id"] != "Indeterminado").mean(), 2) if len(df) else 0.0
    prio = kpis_priorizacion(df)["Porcentaje Prioridad Alta e Inmediata %"]
    st.table(pd.DataFrame([{
        "Porcentaje perfil determinado": f"{perfil_det:,.2f}%",
        "Porcentaje prioridad alta e inmediata": f"{prio:,.2f}%",
        "Porcentaje información completa": f"{k['Porcentaje Informacion Completa %']:,.2f}%",
    }]))


def _pagina_vulnerabilidad(df: pd.DataFrame) -> None:
    _encabezado_pagina("Vulnerabilidad")
    df = _filtros("f04", df)
    if df.empty:
        st.info("No hay registros con estos filtros. Prueba con otro municipio, sexo o grupo de edad.")
        return
    v = kpis_vulnerabilidad(df)
    _tarjetas([
        ("Total Vulnerabilidad Determinada", v["Total Vulnerabilidad Determinada"], False),
        ("Total Vulnerabilidad Indeterminada", v["Total Vulnerabilidad Indeterminada"], False),
        ("Total Vulnerabilidad No Aplica", v["Total Vulnerabilidad No Aplica"], False),
        ("Total Vulnerabilidad Alta y Muy Alta", v["Total Vulnerabilidad Alta y Muy Alta"], False),
        ("Porcentaje Vulnerabilidad Alta y Muy Alta", v["Porcentaje Vulnerabilidad Alta y Muy Alta %"], True),
    ])
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Niveles de vulnerabilidad**")
        st.caption("Total Beneficiarios por Nivel_vulnerabilidad")
        niveles = df["Nivel_vulnerabilidad"].value_counts().rename_axis("Nivel").reset_index(name="Total")
        _barras(niveles, "Nivel", "", orden=ORDEN_NIVEL)
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Vulnerabilidad alta y muy alta por municipio**")
        st.caption("Total Vulnerabilidad Alta y Muy Alta por Municipio")
        alta = df[df["Nivel_vulnerabilidad"].isin(["Alta", "Muy alta"])]["Municipio"].value_counts()
        alta = alta.rename_axis("Municipio").reset_index(name="Total")
        with st.container(height=420):
            _barras(alta, "Municipio", "", color=NARANJA)
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Ranking municipal por proporción, incluye volumen**")
        tabla = pd.concat([_ranking_vulnerabilidad(df), _fila_total_vulnerabilidad(df)], ignore_index=True)
        st.dataframe(tabla, hide_index=True, width="stretch", column_config={
            "Porcentaje Vulnerabilidad Alta y Muy Alta": st.column_config.NumberColumn(
                "Porcentaje Vulnerabilidad Alta y Muy Alta", format="%.2f%%")})


def _ranking_vulnerabilidad(df: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for mun, grupo in df.groupby("Municipio"):
        niv = grupo["Nivel_vulnerabilidad"]
        det = int(niv.isin(["Baja", "Moderada", "Alta", "Muy alta"]).sum())
        alta = int(niv.isin(["Alta", "Muy alta"]).sum())
        filas.append({"Municipio": mun, "Total Beneficiarios": len(grupo),
                      "Total Vulnerabilidad Determinada": det,
                      "Total Vulnerabilidad Alta y Muy Alta": alta,
                      "Porcentaje Vulnerabilidad Alta y Muy Alta": _pct(alta, det)})
    return pd.DataFrame(filas).sort_values("Porcentaje Vulnerabilidad Alta y Muy Alta", ascending=False)


def _fila_total_vulnerabilidad(df: pd.DataFrame) -> pd.DataFrame:
    niv = df["Nivel_vulnerabilidad"]
    det = int(niv.isin(["Baja", "Moderada", "Alta", "Muy alta"]).sum())
    alta = int(niv.isin(["Alta", "Muy alta"]).sum())
    return pd.DataFrame([{"Municipio": "Total", "Total Beneficiarios": len(df),
                          "Total Vulnerabilidad Determinada": det,
                          "Total Vulnerabilidad Alta y Muy Alta": alta,
                          "Porcentaje Vulnerabilidad Alta y Muy Alta": _pct(alta, det)}])


def _pagina_priorizacion(df: pd.DataFrame) -> None:
    _encabezado_pagina("Priorización")
    df = _filtros("f05", df)
    if df.empty:
        st.info("No hay registros con estos filtros. Prueba con otro municipio, sexo o grupo de edad.")
        return
    p = kpis_priorizacion(df)
    _tarjetas([
        ("Total Prioridad Determinada", p["Total Prioridad Determinada"], False),
        ("Total Prioridad Alta e Inmediata", p["Total Prioridad Alta e Inmediata"], False),
        ("Total Prioridad Por Completar", p["Total Prioridad Por Completar"], False),
        ("Porcentaje Prioridad Alta e Inmediata", p["Porcentaje Prioridad Alta e Inmediata %"], True),
    ])
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Distribución de prioridad**")
        st.caption("Total Beneficiarios por Prioridad")
        prio = df["Prioridad"].value_counts().rename_axis("Prioridad").reset_index(name="Total")
        _barras(prio, "Prioridad", "", orden=ORDEN_PRIORIDAD)
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Prioridad territorial**")
        st.caption("Total Prioridad Alta e Inmediata por Municipio")
        alta = df[df["Prioridad"].isin(["Alta", "Inmediata (valoración clínica)"])]["Municipio"].value_counts()
        alta = alta.rename_axis("Municipio").reset_index(name="Total")
        with st.container(height=420):
            _barras(alta, "Municipio", "", color=ROJO)
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Ranking municipal por proporción, incluye volumen**")
        tabla = pd.concat([_ranking_prioridad(df), _fila_total_prioridad(df)], ignore_index=True)
        st.dataframe(tabla, hide_index=True, width="stretch", column_config={
            "Porcentaje Prioridad Alta e Inmediata": st.column_config.NumberColumn(
                "Porcentaje Prioridad Alta e Inmediata", format="%.2f%%")})


def _conteos_prioridad(grupo: pd.DataFrame) -> dict:
    pr = grupo["Prioridad"]
    alta = int(pr.isin(["Alta", "Inmediata (valoración clínica)"]).sum())
    det = int(pr.isin(["Alta", "Inmediata (valoración clínica)", "Baja", "Media"]).sum())
    pc = int(pr.str.startswith("Por completar").sum())
    return {"Total Beneficiarios": len(grupo), "Total Prioridad Alta e Inmediata": alta,
            "Total Prioridad Por Completar": pc, "Total Prioridad Determinada": det,
            "Porcentaje Prioridad Alta e Inmediata": _pct(alta, det)}


def _ranking_prioridad(df: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for mun, grupo in df.groupby("Municipio"):
        filas.append({"Municipio": mun, **_conteos_prioridad(grupo)})
    return pd.DataFrame(filas).sort_values("Porcentaje Prioridad Alta e Inmediata", ascending=False)


def _fila_total_prioridad(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame([{"Municipio": "Total", **_conteos_prioridad(df)}])


def _pagina_calidad(df: pd.DataFrame) -> None:
    _encabezado_pagina("Calidad de información")
    df = _filtros("f06", df)
    if df.empty:
        st.info("No hay registros con estos filtros. Prueba con otro municipio, sexo o grupo de edad.")
        return
    k = kpis_resumen(df)
    _tarjetas([
        ("Total Información Completa", int((df["Suficiencia"] == "Completa").sum()), False),
        ("Porcentaje Información Completa", k["Porcentaje Informacion Completa %"], True),
        ("Total Información Limitada e Insuficiente", int(df["Suficiencia"].isin(["Limitada", "Insuficiente"]).sum()), False),
        ("Pct Información Crítica", k["Pct Informacion Critica %"], True),
        ("Total Sin Clasificación Nutricional", k["Total Sin Clasificacion Nutricional"], False),
    ])
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Suficiencia de información**")
        st.caption("Total Beneficiarios por Suficiencia")
        suf = df["Suficiencia"].value_counts().rename_axis("Suficiencia").reset_index(name="Total")
        _barras(suf, "Suficiencia", "", orden=["Completa", "Parcial", "Limitada", "Insuficiente"])
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Sin clasificación por municipio**")
        st.caption("Total Sin Clasificación Nutricional por Municipio")
        sin = df[df["Clasificacion_nutricional"] == SIN_CLASIF]["Municipio"].value_counts()
        sin = sin.rename_axis("Municipio").reset_index(name="Total")
        with st.container(height=420):
            _barras(sin, "Municipio", "", color=AZUL)
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Detalle analítico**")
        suf_tabla = df["Suficiencia"].value_counts().rename_axis("Suficiencia").reset_index(name="Total Beneficiarios")
        total = pd.DataFrame([{"Suficiencia": "Total", "Total Beneficiarios": len(df)}])
        st.dataframe(pd.concat([suf_tabla, total], ignore_index=True), hide_index=True, width="stretch")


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


def _mil(n: int) -> str:
    return f"{n / 1000:,.3f} mil"


def _pagina_territorial(df_base: pd.DataFrame) -> None:
    _encabezado_pagina("Análisis territorial")
    df = _filtros("f02", df_base)
    if df.empty:
        st.info("No hay registros con estos filtros. Prueba con otro municipio, sexo o grupo de edad.")
        return

    con = df[df["Clasificacion_nutricional"] != SIN_CLASIF]
    sob = int((con["Clasificacion_nutricional"] == "Sobrepeso").sum())
    ob = int(con["Clasificacion_nutricional"].str.startswith("Obesidad").sum())
    tarjetas = [
        ("Total Beneficiarios", _mil(len(df))),
        ("Total Municipios", f"{df['Municipio'].nunique():,}"),
        ("Total Sobrepeso", _mil(sob)),
        ("Total Obesidad", _mil(ob)),
        ("Prevalencia Sobrepeso y Obesidad", f"{_pct(sob + ob, len(con)):,.2f}%"),
    ]
    for columna, (etiqueta, valor) in zip(st.columns(5, gap="large"), tarjetas):
        columna.metric(etiqueta, valor)

    _espacio(20)
    c1 = c2 = st.container()
    with c1:
        with st.container(border=True):
            st.markdown("**Beneficiarios por municipio**")
            st.caption("Total Beneficiarios por Municipio (10 con más personas)")
            top = df["Municipio"].value_counts().head(10).rename_axis("Municipio").reset_index(name="Total")
            _barras(top, "Municipio", "")
    with c2:
        with st.container(border=True):
            st.markdown("**Prevalencia por municipio**")
            st.caption("Prevalencia Sobrepeso y Prevalencia Obesidad por Municipio (10 con más personas)")
            filas = []
            for mun in df["Municipio"].value_counts().head(10).index:
                c = con[con["Municipio"] == mun]
                filas.append({"Municipio": mun,
                              "Prevalencia Sobrepeso": round((c["Clasificacion_nutricional"] == "Sobrepeso").mean() * 100, 2),
                              "Prevalencia Obesidad": round(c["Clasificacion_nutricional"].str.startswith("Obesidad").mean() * 100, 2)})
            mezcla = pd.DataFrame(filas).melt(id_vars="Municipio", var_name="Tipo", value_name="Porcentaje")
            grafica = (
                alt.Chart(mezcla)
                .mark_bar(size=18)
                .encode(y=alt.Y("Municipio:N", sort=None, title=None),
                        x=alt.X("Porcentaje:Q", title=None),
                        color=alt.Color("Tipo:N", scale=alt.Scale(range=[AZUL, "#1E3A8A"]), title=None,
                                        legend=alt.Legend(orient="bottom", columns=2, labelLimit=400)),
                        tooltip=["Municipio", "Tipo", "Porcentaje"])
                .properties(height=max(160, 40 * len(filas)))
            )
            st.altair_chart(grafica, width="stretch")

    _espacio(20)
    with st.container(border=True):
        st.markdown("**Ranking municipal por proporción, incluye volumen**")
        ranking = _ranking_territorial(df)
        total = _fila_total_territorial(df)
        columnas_pct = {c: st.column_config.NumberColumn(c, format="%.2f%%") for c in [
        "Prevalencia Sobrepeso", "Prevalencia Obesidad", "Prevalencia Sobrepeso y Obesidad"]}
    st.dataframe(pd.concat([ranking, total], ignore_index=True), hide_index=True, width="stretch",
                 column_config=columnas_pct)

    _espacio(20)
    with st.container(border=True):
        st.markdown("**Mapa de obesidad**")
        st.caption("Total Obesidad, Prevalencia Obesidad y Total Beneficiarios por Municipio")
        st.info("Mapa pendiente: necesita el archivo con los límites municipales de Nuevo León, "
                "que todavía no está en el proyecto.")


def _fila_total_territorial(df: pd.DataFrame) -> pd.DataFrame:
    con = df[df["Clasificacion_nutricional"] != SIN_CLASIF]
    s = int((con["Clasificacion_nutricional"] == "Sobrepeso").sum())
    o = int(con["Clasificacion_nutricional"].str.startswith("Obesidad").sum())
    return pd.DataFrame([{
        "Municipio": "Total",
        "Total Beneficiarios": len(df),
        "Total con Clasificacion Nutricional": len(con),
        "Prevalencia Sobrepeso": _pct(s, len(con)),
        "Prevalencia Obesidad": _pct(o, len(con)),
        "Total Sobrepeso": s,
        "Total Obesidad": o,
        "Prevalencia Sobrepeso y Obesidad": _pct(s + o, len(con)),
    }])


def _ranking_territorial(df: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for mun, grupo in df.groupby("Municipio"):
        c = grupo[grupo["Clasificacion_nutricional"] != SIN_CLASIF]
        s = int((c["Clasificacion_nutricional"] == "Sobrepeso").sum())
        o = int(c["Clasificacion_nutricional"].str.startswith("Obesidad").sum())
        filas.append({"Municipio": mun, "Total Beneficiarios": len(grupo),
                      "Total con Clasificacion Nutricional": len(c),
                      "Prevalencia Sobrepeso": _pct(s, len(c)), "Prevalencia Obesidad": _pct(o, len(c)),
                      "Total Sobrepeso": s, "Total Obesidad": o,
                      "Prevalencia Sobrepeso y Obesidad": _pct(s + o, len(c))})
    return pd.DataFrame(filas).sort_values("Prevalencia Sobrepeso y Obesidad", ascending=False)


def _pagina_orientaciones(df: pd.DataFrame) -> None:
    _encabezado_pagina("Orientaciones")
    df = _filtros("f07", df)
    if df.empty:
        st.info("No hay registros con estos filtros. Prueba con otro municipio, sexo o grupo de edad.")
        return
    texto = df["Orientaciones"].fillna("")
    codigos = texto[texto != ""].str.split(",").explode()
    por_codigo = codigos.value_counts()
    total = int(por_codigo.sum())
    con_ori = int((texto != "").sum())
    _tarjetas([
        ("Total Orientaciones", total, False),
        ("Total Beneficiarios con Orientaciones", con_ori, False),
        ("Promedio Orientaciones por Beneficiario", round(total / con_ori, 2) if con_ori else 0, False),
        ("Porcentaje Beneficiarios con Orientaciones", _pct(con_ori, len(df)), True),
    ])
    tabla = pd.DataFrame({
        "Codigo": por_codigo.index,
        "Orientacion": [ORIENTACIONES.get(c, (c, ""))[0] for c in por_codigo.index],
        "Tipo": [ORIENTACIONES.get(c, (c, ""))[1] for c in por_codigo.index],
        "Total Orientaciones": por_codigo.values,
    })
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Orientaciones asignadas**")
        st.caption("Total Orientaciones por Orientación")
        barras = tabla.rename(columns={"Orientacion": "Nombre", "Total Orientaciones": "Total"})
        _barras(barras, "Nombre", "")
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Tipo de orientación**")
        st.caption("Total Orientaciones por Tipo")
        por_tipo = tabla.groupby("Tipo", as_index=False)["Total Orientaciones"].sum().rename(
            columns={"Total Orientaciones": "Total"})
        _barras(por_tipo, "Tipo", "")
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Detalle analítico**")
        detalle = tabla[["Codigo", "Orientacion", "Total Orientaciones"]]
        fila_total = pd.DataFrame([{"Codigo": "Total", "Orientacion": "", "Total Orientaciones": total}])
        st.dataframe(pd.concat([detalle, fila_total], ignore_index=True), hide_index=True, width="stretch")


def _pct(parte, total) -> float:
    return round(100 * parte / total, 2) if total else 0.0


def _pagina_perfiles(df: pd.DataFrame) -> None:
    _encabezado_pagina("Perfiles poblacionales")
    df = _filtros("f03", df)
    if df.empty:
        st.info("No hay registros con estos filtros. Prueba con otro municipio, sexo o grupo de edad.")
        return
    det = int((df["Perfil_id"] != "Indeterminado").sum())
    indet = len(df) - det
    _tarjetas([
        ("Total con Perfil Determinado", det, False),
        ("Total Perfil Indeterminado", indet, False),
        ("Porcentaje Perfil Determinado", _pct(det, len(df)), True),
        ("Porcentaje Perfil Indeterminado", _pct(indet, len(df)), True),
    ])
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Distribución de perfiles**")
        st.caption("Total Beneficiarios por Perfil_id")
        perfiles = df["Perfil_id"].value_counts().rename_axis("Perfil_id").reset_index(name="Total")
        _barras(perfiles, "Perfil_id", "")
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Nutrición por perfil**")
        st.caption("Prevalencia Sobrepeso y Prevalencia Obesidad por Perfil_id")
        con = df[df["Clasificacion_nutricional"] != SIN_CLASIF]
        filas = []
        for perfil, grupo in con.groupby("Perfil_id"):
            sob = round((grupo["Clasificacion_nutricional"] == "Sobrepeso").mean() * 100, 2)
            ob = round(grupo["Clasificacion_nutricional"].str.startswith("Obesidad").mean() * 100, 2)
            filas.append({"Perfil_id": perfil, "Prevalencia Sobrepeso": sob, "Prevalencia Obesidad": ob})
        tabla_nutricion = pd.DataFrame(filas)
        mezcla = tabla_nutricion.melt(id_vars="Perfil_id", var_name="Tipo", value_name="Porcentaje")
        # Punto medio de cada segmento apilado, para escribir el porcentaje dentro de la barra
        mezcla["Inicio"] = mezcla.groupby("Perfil_id")["Porcentaje"].transform(
            lambda v: v.cumsum() - v)
        mezcla["Centro"] = mezcla["Inicio"] + mezcla["Porcentaje"] / 2
        mezcla["Etiqueta"] = mezcla["Porcentaje"].map(lambda v: f"{v:.1f}%")
        alto = max(180, 56 * len(filas))
        barras = (
            alt.Chart(mezcla)
            .mark_bar(size=26)
            .encode(y=alt.Y("Perfil_id:N", sort="-x", title=None),
                    x=alt.X("Porcentaje:Q", title=None, stack="zero"),
                    color=alt.Color("Tipo:N", scale=alt.Scale(range=[AZUL, "#1E3A8A"]), title=None,
                                    legend=alt.Legend(orient="bottom", columns=2, labelLimit=400)),
                    tooltip=["Perfil_id", "Tipo", alt.Tooltip("Porcentaje:Q", format=".1f")])
            .properties(height=alto)
        )
        st.altair_chart(barras, width="stretch")
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Detalle analítico**")
        st.dataframe(_detalle_perfiles(df), hide_index=True, width="stretch",
                     column_config={"Prevalencia Sobrepeso y Obesidad": st.column_config.NumberColumn(
                         "Prevalencia Sobrepeso y Obesidad", format="%.2f%%")})


def _detalle_perfiles(df: pd.DataFrame) -> pd.DataFrame:
    con = df[df["Clasificacion_nutricional"] != SIN_CLASIF]
    sobob_total = con["Clasificacion_nutricional"].apply(lambda x: x == "Sobrepeso" or x.startswith("Obesidad"))
    filas = []
    for perfil_id, grupo in df.groupby("Perfil_id"):
        c = con[con["Perfil_id"] == perfil_id]
        sobob = c["Clasificacion_nutricional"].apply(lambda x: x == "Sobrepeso" or x.startswith("Obesidad")).mean()
        filas.append({"Perfil_id": perfil_id, "Perfil": grupo["Perfil"].iloc[0],
                      "Total Beneficiarios": len(grupo),
                      "Prevalencia Sobrepeso y Obesidad": round(100 * sobob, 2) if len(c) else 0.0})
    tabla = pd.DataFrame(filas).sort_values("Total Beneficiarios", ascending=False)
    total = pd.DataFrame([{"Perfil_id": "Total", "Perfil": "", "Total Beneficiarios": len(df),
                           "Prevalencia Sobrepeso y Obesidad": _pct(int(sobob_total.sum()), len(con))}])
    return pd.concat([tabla, total], ignore_index=True)


def _pagina_monitoreo(brigadas: pd.DataFrame) -> None:
    _encabezado_pagina("Monitoreo de brigadas",
                       "BRIGADAS · evaluaciones registradas · no extrapolar a la población")
    if brigadas.empty:
        st.info("Todavía no hay evaluaciones de brigada guardadas.")
        return
    with st.container(border=True):
        c1, c2 = st.columns(2, gap="large")
        suf = c1.selectbox("suficiencia", ["Todas"] + sorted(brigadas["suficiencia"].dropna().unique()),
                           key="f08_suficiencia")
        prio = c2.selectbox("prioridad_global", ["Todas"] + sorted(brigadas["prioridad_global"].dropna().unique()),
                            key="f08_prioridad")
    f = brigadas
    if suf != "Todas":
        f = f[f["suficiencia"] == suf]
    if prio != "Todas":
        f = f[f["prioridad_global"] == prio]
    if f.empty:
        st.info("No hay evaluaciones con estos filtros.")
        return
    n = len(f)
    benef = f["id_beneficiario"].nunique()
    _tarjetas([
        ("Total Evaluaciones Brigada", n, False),
        ("Total Beneficiarios Brigada", benef, False),
        ("Promedio Evaluaciones por Beneficiario Brigada", round(n / benef, 2) if benef else 0, False),
        ("Total Prioridad Alta e Inmediata Brigada",
         int(f["prioridad_global"].isin(["Alta", "Inmediata (valoración clínica)"]).sum()), False),
        ("Porcentaje Información Completa Brigada", _pct((f["suficiencia"] == "Completa").sum(), n), True),
    ])
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Prioridad de evaluaciones**")
        st.caption("Total Evaluaciones Brigada por prioridad_global")
        pr = f["prioridad_global"].value_counts().rename_axis("Prioridad").reset_index(name="Total")
        _barras(pr, "Prioridad", "", orden=ORDEN_PRIORIDAD)
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Suficiencia en brigadas**")
        st.caption("Total Evaluaciones Brigada por suficiencia")
        sf = f["suficiencia"].value_counts().rename_axis("Suficiencia").reset_index(name="Total")
        _barras(sf, "Suficiencia", "")
    _espacio(20)
    with st.container(border=True):
        st.markdown("**Evaluaciones por perfil poblacional**")
        tabla = (f.groupby(["perfil_id", "perfil_nombre"]).size()
                 .reset_index(name="Total Evaluaciones Brigada")
                 .sort_values("Total Evaluaciones Brigada", ascending=False))
        fila_total = pd.DataFrame([{"perfil_id": "Total", "perfil_nombre": "", "Total Evaluaciones Brigada": n}])
        st.dataframe(pd.concat([tabla, fila_total], ignore_index=True), hide_index=True, width="stretch")


def mostrar() -> None:
    """Punto de entrada: dibuja el dashboard completo."""
    df_base = poblacion()
    if df_base.empty:
        st.info("Todavía no hay población de referencia cargada. Ejecuta cargar_poblacion.py con la base sintética.")
        return
    df = df_base
    paginas = st.tabs(["01. Resumen general", "02. Análisis territorial", "03. Perfiles poblacionales",
                       "04. Vulnerabilidad", "05. Priorización", "06. Calidad de información",
                       "07. Orientaciones", "08. Monitoreo de brigadas"])
    with paginas[0]:
        _pagina_resumen(df_base)
    with paginas[1]:
        _pagina_territorial(df)
    with paginas[2]:
        _pagina_perfiles(df)
    with paginas[3]:
        _pagina_vulnerabilidad(df)
    with paginas[4]:
        _pagina_priorizacion(df)
    with paginas[5]:
        _pagina_calidad(df)
    with paginas[6]:
        _pagina_orientaciones(df)
    with paginas[7]:
        _pagina_monitoreo(almacen.leer_brigadas())
