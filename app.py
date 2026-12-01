"""CTS App · Cuidar tu Salud · Captura de brigadas.

Ejecutar desde la carpeta del proyecto:
    streamlit run app.py
"""
import html
import os
from pathlib import Path

import joblib
import streamlit as st

import almacen
import cts_sistema as cts
import dashboard
import ficha_visual
import usuarios

RUTA_PAQUETE = Path(__file__).parent / "sistema_cts_CTS-SIS-3.1.0-PROTOTIPO_SINTETICO.joblib"

# En Streamlit Community Cloud, la base y la sal se configuran en "Secrets" (no en el código).
for _clave in ("CTS_DATABASE_URL", "CTS_SAL"):
    try:
        if _clave in st.secrets and not os.environ.get(_clave):
            os.environ[_clave] = str(st.secrets[_clave])
    except Exception:
        pass

NARANJA = "#FF8A2B"
NARANJA_OSCURO = "#E8731A"
FONDO = "#F3F4F6"
TEXTO = "#1F2937"
GRIS_TEXTO = "#6B7280"

ESTILOS = f"""
<style>
/* Colores fijos: la página se ve igual sin importar el modo oscuro del sistema o del navegador */
#MainMenu, footer, [data-testid="stMainMenu"], [data-testid="stAppDeployButton"], [data-testid="stDecoration"], [data-testid="stStatusWidget"],
[data-testid="stAppViewerBadge"], div[class*="viewerBadge"], div[class*="profileContainer"] {{
    display: none !important;
}}
.stApp {{ background-color: {FONDO} !important; color: {TEXTO} !important; }}
.block-container {{ max-width: 860px; padding-top: 0 !important; }}
h1, h2, h3, h4, h5, p, label, li {{ color: {TEXTO} !important; }}

.encabezado {{
    background: {NARANJA}; color: #FFFFFF; padding: 26px 30px; margin: 0 -1rem 1.6rem -1rem;
    border-radius: 0 0 16px 16px; box-shadow: 0 2px 6px rgba(0,0,0,.12);
}}
.encabezado h1 {{ color: #FFFFFF !important; margin: 0; font-size: 2.1rem; }}
.encabezado p {{ color: #FFFFFF !important; margin: 6px 0 0 0; font-size: 1.05rem; }}

/* Barra lateral (usuario, cerrar sesión, crear usuario): fondo claro */
/* Botón para abrir y cerrar el menú lateral: siempre visible */
[data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"],
[data-testid="stSidebarCollapseButton"] {{ display: flex !important; visibility: visible !important; opacity: 1 !important; }}

/* Menú lateral: fondo oscuro, letras claras y naranja de la marca para la opción activa */
section[data-testid="stSidebar"] {{ background-color: #1F2937 !important; }}
section[data-testid="stSidebar"] * {{ color: #E5E7EB; -webkit-text-fill-color: #E5E7EB; }}
section[data-testid="stSidebar"] .marca {{ text-align: center; padding: 18px 8px 14px; border-bottom: 1px solid #374151; margin-bottom: 12px; }}
section[data-testid="stSidebar"] .marca span {{ color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF; font-size: 1.3rem; font-weight: 700; }}
section[data-testid="stSidebar"] .marca b {{ color: {NARANJA} !important; -webkit-text-fill-color: {NARANJA}; font-size: 1.3rem; }}
section[data-testid="stSidebar"] .marca p {{ color: #9CA3AF !important; -webkit-text-fill-color: #9CA3AF; font-size: .66rem; letter-spacing: .12em; margin: 6px 0 0; }}
section[data-testid="stSidebar"] [data-testid="stRadio"] label {{ padding: 10px 14px; border-radius: 10px; margin: 2px 0; width: 100%; }}
section[data-testid="stSidebar"] [data-testid="stRadio"] label > div:first-child {{ display: none !important; }}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {{ background: rgba(255,138,43,.16); box-shadow: inset 3px 0 0 {NARANJA}; }}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p {{ color: {NARANJA} !important; -webkit-text-fill-color: {NARANJA}; font-weight: 700; }}
section[data-testid="stSidebar"] .perfil {{ display: flex; align-items: center; gap: 10px; margin-top: 18px; padding-top: 14px; padding-bottom: 30px; border-top: 1px solid #374151; }}
section[data-testid="stSidebar"] .avatar {{ width: 36px; height: 36px; border-radius: 50%; background: {NARANJA}; color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF; display: flex; align-items: center; justify-content: center; font-weight: 700; }}
section[data-testid="stSidebar"] .rol {{ display: inline-block; background: #374151; color: #FDBA74 !important; -webkit-text-fill-color: #FDBA74; font-size: .7rem; padding: 2px 8px; border-radius: 999px; margin-left: 6px; }}
section[data-testid="stSidebar"] button {{ background: transparent !important; border: 1px solid #4B5563 !important; }}
section[data-testid="stSidebar"] button:hover {{ border-color: {NARANJA} !important; }}
/* Campos de texto, contraseña (ojo) y menús: todo el contenido en blanco, con iconos y texto oscuros.
   Se aplica a cada elemento interno, porque el fondo oscuro viene de contenedores anidados del tema. */
div[data-baseweb="input"], div[data-baseweb="input"] *,
div[data-baseweb="base-input"], div[data-baseweb="base-input"] *,
div[data-baseweb="select"], div[data-baseweb="select"] * {{
    background-color: #FFFFFF !important;
}}
div[data-baseweb="input"] svg, div[data-baseweb="base-input"] svg, div[data-baseweb="select"] svg {{
    fill: {TEXTO} !important; color: {TEXTO} !important;
}}
div[data-baseweb="select"] span, div[data-baseweb="select"] div, div[data-baseweb="select"] input {{
    color: {TEXTO} !important; -webkit-text-fill-color: {TEXTO} !important;
}}

/* Encabezados de los menús desplegables (Cambiar mi contraseña, Crear usuario, etc.) */
[data-testid="stExpander"] summary {{ background-color: #F9FAFB !important; border-radius: 10px; }}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary * {{
    color: {TEXTO} !important; -webkit-text-fill-color: {TEXTO} !important;
}}
[data-testid="stExpander"] summary svg {{ fill: {TEXTO} !important; }}
/* Menús de selección y campos dentro de la barra lateral: fondo blanco, texto oscuro */
section[data-testid="stSidebar"] div[data-baseweb="select"] > div,
section[data-testid="stSidebar"] div[data-baseweb="input"],
section[data-testid="stSidebar"] div[data-baseweb="base-input"] {{
    background-color: #FFFFFF !important; border: 1px solid #D1D5DB !important;
}}
section[data-testid="stSidebar"] div[data-baseweb="select"] span,
section[data-testid="stSidebar"] div[data-baseweb="select"] div,
section[data-testid="stSidebar"] input {{
    color: {TEXTO} !important; -webkit-text-fill-color: {TEXTO} !important;
}}

/* Avisos (azul de info, verde de éxito, rojo de error): fondo claro y texto oscuro */
[data-testid*="lert"], [data-testid*="otification"], div[role="alert"] {{
    background-color: #E0F2FE !important; color: {TEXTO} !important; border-radius: 10px !important;
}}
[data-testid*="lert"] *, [data-testid*="otification"] *, div[role="alert"] * {{
    color: {TEXTO} !important; -webkit-text-fill-color: {TEXTO} !important;
}}

/* Botones: naranja con texto blanco, en cualquier modo */
div[data-testid="stFormSubmitButton"] button, div[data-testid="stButton"] button {{
    background-color: {NARANJA} !important; border: none !important; color: #FFFFFF !important;
}}
div[data-testid="stFormSubmitButton"] button p, div[data-testid="stButton"] button p {{
    color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important;
}}
div[data-testid="stFormSubmitButton"] button:hover, div[data-testid="stButton"] button:hover {{
    background-color: {NARANJA_OSCURO} !important;
}}

/* Tarjeta del formulario */
div[data-testid="stForm"] {{
    background: #FFFFFF; border: none !important; border-radius: 14px;
    padding: 22px 24px; box-shadow: 0 1px 4px rgba(0,0,0,.08);
}}

/* Campos de texto: fondo blanco, texto oscuro y ejemplo legible */
div[data-testid="stForm"] div[data-baseweb="input"],
div[data-testid="stForm"] div[data-baseweb="base-input"] {{
    background-color: #FFFFFF !important; border: 1px solid #D1D5DB !important;
}}
div[data-testid="stForm"] input {{
    background-color: #FFFFFF !important; color: {TEXTO} !important; -webkit-text-fill-color: {TEXTO} !important;
}}
div[data-testid="stForm"] input::placeholder {{
    color: {GRIS_TEXTO} !important; -webkit-text-fill-color: {GRIS_TEXTO} !important; opacity: 1 !important;
}}

/* Menús desplegables: fondo blanco en todo el campo, flecha oscura */
div[data-testid="stForm"] div[data-baseweb="select"] > div {{
    background-color: #FFFFFF !important; border: 1px solid #D1D5DB !important; color: {TEXTO} !important;
}}
div[data-testid="stForm"] div[data-baseweb="select"] div {{
    background-color: transparent !important;
}}
div[data-testid="stForm"] div[data-baseweb="select"] svg {{
    fill: {TEXTO} !important; color: {TEXTO} !important;
}}

/* Tarjetas de aviso: fondo claro y texto oscuro, siempre legible */
div[data-testid="stAlert"] {{
    background-color: #FFFFFF !important; border: 1px solid #D1D5DB !important; border-radius: 12px;
}}
div[data-testid="stAlert"] * {{ color: {TEXTO} !important; }}

/* Ficha individual: bloque claro con letra oscura */
.ficha {{
    background: #FFFFFF; color: {TEXTO}; border: 1px solid #D1D5DB; border-radius: 12px;
    padding: 16px 18px; white-space: pre-wrap; word-wrap: break-word;
    font-family: ui-monospace, Menlo, monospace; font-size: 0.88rem; line-height: 1.5;
    box-shadow: 0 1px 3px rgba(0,0,0,.06);
}}

/* Avisos propios: colores fijos y legibles */
.aviso {{
    border-radius: 12px; padding: 12px 16px; margin: 0.6rem 0; font-size: 0.98rem; line-height: 1.45;
    border: 1px solid; box-shadow: 0 1px 3px rgba(0,0,0,.06);
}}
.aviso-ok {{ background: #E7F6EC; border-color: #9BD3AE; color: #14532D; }}
.aviso-alerta {{ background: #FFF4E5; border-color: #FFB366; color: #7A3E00; }}
.aviso-error {{ background: #FDECEC; border-color: #F5A3A3; color: #7F1D1D; }}
.aviso-info {{ background: #E0F2FE; border-color: #7DD3FC; color: #0C4A6E; }}

/* Pestañas del tablero: una sola línea con flechas de desplazamiento.
   La línea gris va en la lista completa de pestañas, así cubre también la 07 y la 08. */
div[data-baseweb="tab-list"] {{ border-bottom: 2px solid #D1D5DB; }}
div[data-baseweb="tab-border"] {{ display: none !important; }}
div[data-testid="stTabs"] button[role="tab"] {{ white-space: nowrap; }}

/* Tarjetas del tablero: cifras de tamaño moderado, para que no se corten ni dominen la página */
div[data-testid="stMetricValue"] {{ font-size: 1.25rem !important; line-height: 1.25 !important; }}
div[data-testid="stMetricLabel"] p {{ font-size: 0.85rem !important; }}

/* Botón de descarga: claro, con texto oscuro */
div[data-testid="stDownloadButton"] button {{
    background-color: #FFFFFF !important; border: 1px solid #D1D5DB !important; color: {TEXTO} !important;
}}
div[data-testid="stDownloadButton"] button p,
div[data-testid="stDownloadButton"] button span {{ color: {TEXTO} !important; }}
div[data-testid="stDownloadButton"] button:hover {{ border-color: {NARANJA} !important; }}
div[data-testid="stDownloadButton"] button:hover p {{ color: {NARANJA_OSCURO} !important; }}

/* Botón principal */
button[kind="primaryFormSubmit"], button[kind="primary"] {{
    background-color: {NARANJA} !important; border-color: {NARANJA} !important; color: #FFFFFF !important;
    font-weight: 600 !important;
}}
button[kind="primaryFormSubmit"]:hover, button[kind="primary"]:hover {{
    background-color: {NARANJA_OSCURO} !important; border-color: {NARANJA_OSCURO} !important;
}}

hr {{ border-color: #D1D5DB !important; }}
</style>
"""


@st.cache_resource
def cargar_paquete():
    return joblib.load(RUTA_PAQUETE)


def construir_datos(valores: dict) -> dict:
    """Quita los campos vacíos para que el motor los trate como no capturados (sin inventar valores)."""
    return {k: v for k, v in valores.items() if v is not None and v != ""}


def elegir(etiqueta: str, opciones: list, columna=None):
    """Menú desplegable que muestra 'Selecciona una opción' mientras no hay respuesta."""
    contenedor = columna if columna is not None else st
    return contenedor.selectbox(
        etiqueta,
        [None] + opciones,
        format_func=lambda x: "Selecciona una opción" if x is None else x,
    )


errores = []


def aviso(texto: str, tipo: str = "alerta"):
    """Aviso con colores fijos (no depende del tema de Streamlit)."""
    clases = {"ok": "aviso-ok", "error": "aviso-error", "info": "aviso-info"}
    clase = clases.get(tipo, "aviso-alerta")
    st.markdown(f'<div class="aviso {clase}">{html.escape(texto)}</div>', unsafe_allow_html=True)


def leer_numero(etiqueta: str, ejemplo: str, columna, tipo, minimo, maximo):
    """Campo de texto para números: sin botones +/−. Valida el valor y acumula los errores."""
    texto = columna.text_input(etiqueta, placeholder=ejemplo)
    if not texto.strip():
        return None
    try:
        valor = tipo(texto.strip().replace(",", "."))
    except ValueError:
        errores.append(f"{etiqueta}: escribe solo números, por ejemplo {ejemplo}.")
        return None
    if not (minimo <= valor <= maximo):
        errores.append(f"{etiqueta}: el valor debe estar entre {minimo} y {maximo}.")
        return None
    return valor


st.set_page_config(page_title="Cuidar tu Salud", page_icon="💚", layout="centered")
st.markdown(ESTILOS, unsafe_allow_html=True)

st.markdown(
    """
    <div class="encabezado">
        <h1>Cuidar tu Salud</h1>
        <p>Captura y evaluación en brigada</p>
    </div>
    """,
    unsafe_allow_html=True,
)

ADMIN_PAGINAS = ["Usuarios", "Bitácora"]


def _titulo(texto: str) -> None:
    st.markdown(f"#### {html.escape(texto)}")


def _iniciales(nombre: str) -> str:
    partes = [p for p in nombre.replace(".", " ").replace("_", " ").split() if p]
    return ("".join(p[0] for p in partes[:2]) or "?").upper()


def pantalla_acceso() -> None:
    """Inicio de sesión. Sin administrador, la app pide crearlo desde la Terminal (crear_admin.py)."""
    if not usuarios.hay_administrador():
        aviso("Todavía no hay administrador. Ciérrala, corre en la Terminal: .venv/bin/python crear_admin.py", "info")
        st.stop()

    if "usuario" not in st.session_state:
        with st.form("ingreso"):
            nombre = st.text_input("Usuario")
            clave = st.text_input("Contraseña", type="password")
            if st.form_submit_button("Entrar"):
                rol, mensaje = usuarios.verificar(nombre, clave)
                if rol:
                    st.session_state["usuario"] = nombre.strip()
                    st.session_state["rol"] = rol
                    st.rerun()
                aviso(mensaje, "error")
        st.stop()


def barra_lateral() -> str:
    """Menú de navegación a la izquierda. Devuelve la página elegida."""
    usuario = st.session_state["usuario"]
    rol = st.session_state["rol"]
    paginas = ["Captura", "Dashboard", "Mi cuenta"] + (ADMIN_PAGINAS if rol == "administrador" else [])
    with st.sidebar:
        st.markdown(
            '<div class="marca"><span>Cuidar tu</span> <b>Salud</b>'
            '<p>CAPTURA · EVALUACIÓN · TABLERO</p></div>',
            unsafe_allow_html=True,
        )
        pagina = st.radio("Menú", paginas, label_visibility="collapsed", key="pagina")
        st.markdown(
            f'<div class="perfil"><div class="avatar">{html.escape(_iniciales(usuario))}</div>'
            f'<div><b>{html.escape(usuario)}</b><span class="rol">{html.escape(rol)}</span></div></div>',
            unsafe_allow_html=True,
        )
        if st.button("Cerrar sesión", key="salir", width="stretch"):
            usuarios.registrar(usuario, "salida")
            st.session_state.clear()
            st.rerun()
    return pagina


def _pagina_mi_cuenta() -> None:
    _titulo("Mi cuenta")
    with st.form("cambiar_clave"):
        actual = st.text_input("Contraseña actual", type="password")
        nueva = st.text_input("Contraseña nueva (mínimo 8 caracteres)", type="password")
        if st.form_submit_button("Cambiar contraseña"):
            try:
                usuarios.cambiar_clave(st.session_state["usuario"], actual, nueva)
                aviso("Contraseña cambiada.", "ok")
            except ValueError as error:
                aviso(str(error), "error")


def _pagina_usuarios() -> None:
    _titulo("Usuarios")
    with st.form("nuevo_usuario"):
        st.markdown("**Crear usuario**")
        nombre = st.text_input("Nuevo usuario")
        clave = st.text_input("Contraseña (mínimo 8 caracteres)", type="password")
        rol = st.selectbox("Rol", list(usuarios.ROLES))
        if st.form_submit_button("Crear"):
            try:
                usuarios.crear_usuario(nombre, clave, rol)
                aviso(f"Usuario {nombre.strip()} creado.", "ok")
            except ValueError as error:
                aviso(str(error), "error")

    st.markdown("**Usuarios existentes**")
    tabla = usuarios.listar_usuarios()
    st.dataframe(tabla, hide_index=True, width="stretch")
    objetivo = st.selectbox("Usuario", tabla["usuario"].tolist(), key="objetivo")
    activo_actual = tabla.loc[tabla["usuario"] == objetivo, "activo"].iloc[0] == "Sí"
    if st.button("Desactivar" if activo_actual else "Reactivar"):
        if objetivo == st.session_state["usuario"] and activo_actual:
            aviso("No puedes desactivar tu propia cuenta.", "error")
        else:
            try:
                usuarios.cambiar_estado(objetivo, not activo_actual)
                st.rerun()
            except ValueError as error:
                aviso(str(error), "error")
    with st.form("restablecer"):
        nueva = st.text_input("Nueva contraseña para ese usuario", type="password")
        if st.form_submit_button("Restablecer contraseña"):
            try:
                usuarios.restablecer_clave(objetivo, nueva)
                usuarios.registrar(st.session_state["usuario"], f"restablece_clave:{objetivo}")
                aviso(f"Contraseña de {objetivo} restablecida.", "ok")
            except ValueError as error:
                aviso(str(error), "error")


def _pagina_bitacora() -> None:
    _titulo("Bitácora de accesos")
    st.dataframe(usuarios.bitacora(200), hide_index=True, width="stretch")


pantalla_acceso()
pagina = barra_lateral()

if pagina == "Dashboard":
    dashboard.mostrar()
    st.stop()
if pagina == "Mi cuenta":
    _pagina_mi_cuenta()
    st.stop()
if pagina == "Usuarios":
    _pagina_usuarios()
    st.stop()
if pagina == "Bitácora":
    _pagina_bitacora()
    st.stop()

with st.form("captura"):
    st.markdown("#### 👤 Datos de la persona")
    id_ben = st.text_input("Clave o ID de la persona", placeholder="Por ejemplo: B-0001")
    col1, col2 = st.columns(2)
    edad = leer_numero("Edad (años)", "44", col1, int, 0, 120)
    sexo = elegir("Sexo", ["Femenino", "Masculino"], col2)
    municipio = elegir("Municipio de residencia", cts.CATEGORIAS["Municipio de residencia"])
    escolaridad = elegir("Escolaridad", cts.CATEGORIAS["Escolaridad"])
    actividad = elegir("Actividad física en la semana", cts.CATEGORIAS["Actividad física"])
    dx_dm = elegir("¿Le han diagnosticado diabetes?", ["No", "Sí"], col1)
    dx_hta = elegir("¿Le han diagnosticado hipertensión?", ["No", "Sí"], col2)
    fam_dm = elegir("¿Hay diabetes en la familia?", ["No", "Sí"])

    st.markdown("#### 📏 Mediciones (opcionales)")
    peso = leer_numero("Peso (kg)", "72.5", col1, float, 2, 350)
    talla = leer_numero("Talla (m o cm)", "1.65", col2, float, 0.45, 250)
    cintura = leer_numero("Cintura (cm)", "88", col1, float, 40, 250)
    pas = leer_numero("Presión sistólica (mmHg)", "120", col2, int, 60, 260)
    pad = leer_numero("Presión diastólica (mmHg)", "80", col1, int, 30, 160)

    enviado = st.form_submit_button("Evaluar", type="primary", use_container_width=True)

if enviado:
    if errores:
        for mensaje in errores:
            aviso(mensaje, "alerta")
    elif not id_ben.strip():
        aviso("Falta la clave o ID de la persona para poder guardar la evaluación.", "alerta")
    else:
        datos = construir_datos({
            "ID": id_ben.strip(),
            "Edad": edad,
            "Sexo": sexo,
            "Municipio de residencia": municipio,
            "Escolaridad": escolaridad,
            "Actividad física": actividad,
            "Diagnóstico previo de diabetes": dx_dm,
            "Diagnóstico previo de hipertensión": dx_hta,
            "Antecedentes familiares de diabetes": fam_dm,
            "Peso": peso,
            "Talla": talla,
            "Circunferencia de cintura": cintura,
            "Presión arterial sistólica": pas,
            "Presión arterial diastólica": pad,
        })
        with st.spinner("Preparando la evaluación..."):
            resultado, tabla = cts.evaluar_beneficiario(datos, cargar_paquete())
        ficha = cts.ficha_beneficiario(resultado)
        id_eval = almacen.guardar(tabla, resultado, ficha, datos, cargar_paquete())
        aviso(f"Evaluación guardada ({id_eval[:8]}). Modalidad utilizada: {resultado['modalidad']['utilizada']}", "ok")
        st.markdown(ficha_visual.ficha_html(resultado), unsafe_allow_html=True)

st.divider()
st.markdown("#### Evaluaciones recientes")
historial = almacen.historial()
if historial.empty:
    aviso("Todavía no hay evaluaciones guardadas.", "info")
else:
    st.dataframe(historial[["fecha_evaluacion", "id_beneficiario", "modalidad", "clasificacion_nutricional",
                            "prioridad_global", "valoracion_clinica"]], hide_index=True)
    ruta_csv = almacen.exportar_powerbi(cargar_paquete(), almacen.CARPETA_DATOS / "Fact_Evaluaciones.csv")
    st.download_button("Descargar para Power BI (CSV)", data=ruta_csv.read_bytes(),
                       file_name="Fact_Evaluaciones.csv", mime="text/csv")
