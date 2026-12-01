"""Vista visual de la ficha individual (la misma información que ficha_beneficiario, en tarjetas)."""
import html

CSS = """
<style>
.fv {font-family: -apple-system, 'Helvetica Neue', Arial, sans-serif; color:#1F2937; background:#FFFFFF;
     border:1px solid #E5E7EB; border-radius:16px; padding:22px 24px; box-shadow:0 1px 3px rgba(0,0,0,.05);}
.fv-cab {display:flex; align-items:center; justify-content:space-between; gap:12px; padding-bottom:14px;
         border-bottom:1px solid #E5E7EB;}
.fv-marca {display:flex; align-items:center; gap:12px;}
.fv-logo {width:44px; height:44px; border-radius:10px; background:#0F766E; color:#FFFFFF; display:flex;
          align-items:center; justify-content:center; font-weight:700; font-size:1.1rem;}
.fv-titulo {font-size:1.15rem; font-weight:700; margin:0;}
.fv-sub {color:#6B7280; font-size:0.9rem; margin:0;}
.fv-estado {background:#DCFCE7; color:#15803D; padding:4px 12px; border-radius:999px; font-size:0.85rem; font-weight:600;}
.fv-estado.alerta {background:#FEF3C7; color:#B45309;}
.fv-datos {display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin:16px 0;}
.fv-dato small {color:#6B7280; font-size:0.85rem;}
.fv-dato div {font-size:1.05rem; font-weight:600;}
.fv-banner {background:#FEE2E2; color:#B91C1C; border-radius:12px; padding:12px 16px; margin:4px 0 16px;}
.fv-banner b {display:block; font-size:1rem; margin-bottom:2px;}
.fv-banner span {color:#1F2937; font-size:0.92rem;}
.fv-grid {display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:16px;}
.fv-card {border:1px solid #E5E7EB; border-radius:12px; padding:14px 16px;}
.fv-card small {color:#6B7280; font-size:0.88rem;}
.fv-card .grande {font-size:1.6rem; font-weight:700; margin-top:4px;}
.fv-card .nota {color:#6B7280; font-size:0.88rem; margin-top:4px;}
.fv-barra {height:6px; background:#F3F4F6; border-radius:4px; margin-top:10px; overflow:hidden;}
.fv-barra div {height:100%; background:#0F766E; border-radius:4px;}
.fv-seccion {border-top:1px solid #E5E7EB; padding-top:14px; margin-top:14px;}
.fv-seccion h4 {font-size:1rem; font-weight:700; margin:0 0 10px;}
.fv-perfil {display:flex; align-items:center; gap:12px;}
.fv-codigo {background:#F3F4F6; border-radius:8px; padding:8px 12px; font-weight:700;}
.fv-fila {display:flex; justify-content:space-between; padding:6px 0; border-bottom:1px dashed #F3F4F6;}
.fv-fila:last-child {border-bottom:none;}
.fv-lista {margin:0; padding:0; list-style:none;}
.fv-lista li {padding:6px 0; display:flex; gap:8px;}
.fv-pie {color:#6B7280; font-size:0.82rem; margin-top:14px; border-top:1px solid #E5E7EB; padding-top:10px;}
.rojo {color:#DC2626;} .naranja {color:#B45309;} .verde {color:#15803D;} .gris {color:#6B7280;}
</style>
"""

COLOR_PRIORIDAD = {
    "Inmediata": "rojo", "Alta": "rojo", "Media": "naranja", "Baja": "verde",
}


def _color(texto: str) -> str:
    for clave, clase in COLOR_PRIORIDAD.items():
        if str(texto).startswith(clave):
            return clase
    return "gris"


def _e(x) -> str:
    return html.escape("" if x is None else str(x))


def ficha_html(res: dict) -> str:
    """Devuelve la ficha como HTML con tarjetas y secciones (sin datos fuera de res)."""
    edad = res.get("datos_validos_capturados", {}).get("Edad")
    edad_txt = f"{int(edad)} años" if edad is not None else "—"
    n = res["estado_nutricional"]
    v = res["vulnerabilidad_preventiva"]
    po = res["perfil_operativo"]
    pr = res["prioridad"]
    c = res["valoracion_clinica"]
    suf = res["suficiencia"]
    modalidad = res["modalidad"]["utilizada"]

    if n["IMC"] is not None:
        imc_txt = f"{n['IMC']:.1f}"
        imc_nota = n["clasificacion"]
    else:
        imc_txt = "Sin medir"
        imc_nota = n.get("clasificacion", "")

    riesgo = res["riesgo_cardiometabolico"]
    riesgo_clase = "rojo" if riesgo == "Alto" else "naranja" if riesgo == "Moderado" else "gris"

    if str(v["nivel_integral"]).startswith("No aplica"):
        vuln_txt = v["nivel_integral"]
        vuln_nota = "Obesidad confirmada por IMC" if "obesidad" in v["nivel_integral"] else ""
    else:
        vuln_txt = v["nivel_integral"]
        vuln_nota = f"IVP {v['IVP_integral']:.0f}" if v["IVP_integral"] is not None else "IVP parcial"

    estado_clase = "" if res["estado"] == "EVALUADO" else "alerta"
    estado_txt = "Guardada" if res["estado"] == "EVALUADO" else res["estado"].split(":")[0].capitalize()

    partes = [CSS, '<div class="fv">']
    partes.append(
        f'<div class="fv-cab"><div class="fv-marca"><div class="fv-logo">CTS</div>'
        f'<div><p class="fv-titulo">Cuidar tu Salud</p><p class="fv-sub">Ficha individual de evaluación</p></div></div>'
        f'<span class="fv-estado {estado_clase}">{_e(estado_txt)}</span></div>'
    )
    partes.append(
        f'<div class="fv-datos">'
        f'<div class="fv-dato"><small>Beneficiario</small><div>{_e(res["id_beneficiario"] or "sin ID")}</div></div>'
        f'<div class="fv-dato"><small>Edad</small><div>{_e(edad_txt)}</div></div>'
        f'<div class="fv-dato"><small>Modalidad</small><div>{_e(modalidad)}</div></div>'
        f'</div>'
    )
    if c["nivel"] == "Inmediata":
        motivos = " ".join(c["indicadores"]) if c["indicadores"] else "Requiere valoración profesional."
        partes.append(
            f'<div class="fv-banner"><b>Prioridad clínica inmediata</b>'
            f'<span>{_e(motivos)} Requiere valoración profesional conforme al protocolo institucional.</span></div>'
        )
    partes.append(
        '<div class="fv-grid">'
        f'<div class="fv-card"><small>IMC</small><div class="grande">{_e(imc_txt)}</div>'
        f'<div class="nota">{_e(imc_nota)}</div></div>'
        f'<div class="fv-card"><small>Riesgo cardiometabólico</small>'
        f'<div class="grande {riesgo_clase}">{_e(riesgo)}</div>'
        f'<div class="nota">Según criterios del prototipo</div></div>'
        f'<div class="fv-card"><small>Información disponible</small>'
        f'<div class="grande">{suf["puntaje_0_100"]:.0f}/100</div>'
        f'<div class="fv-barra"><div style="width:{suf["puntaje_0_100"]:.0f}%"></div></div></div>'
        f'<div class="fv-card"><small>Vulnerabilidad preventiva</small>'
        f'<div class="grande">{_e(vuln_txt)}</div><div class="nota">{_e(vuln_nota)}</div></div>'
        '</div>'
    )
    if po.get("descripcion") is not None and po.get("id"):
        partes.append(
            f'<div class="fv-seccion"><small class="gris">Perfil poblacional asignado</small>'
            f'<div class="fv-perfil" style="margin-top:8px"><span class="fv-codigo">{_e(po["id"])}</span>'
            f'<b>{_e(po["nombre"])}</b></div></div>'
        )
    partes.append(
        '<div class="fv-seccion"><h4>Prioridades de atención</h4>'
        f'<div class="fv-fila"><span>Nutricional</span><span class="{_color(pr["nutricional"])}">{_e(pr["nutricional"])}</span></div>'
        f'<div class="fv-fila"><span>Preventiva</span><span class="{_color(pr["preventiva"])}">{_e(pr["preventiva"])}</span></div>'
        f'<div class="fv-fila"><span>Clínica</span><span class="{_color(pr["clinica"])}">{_e(pr["clinica"])}</span></div>'
        '</div>'
    )
    factores = res["factores_relevantes"]["aumentan"]
    if factores:
        items = "".join(
            f'<li>↗ {_e(x.get("variable", x.get("factor")))}</li>' for x in factores
        )
        partes.append(f'<div class="fv-seccion"><h4>Factores identificados</h4><ul class="fv-lista">{items}</ul></div>')
    orient = res["orientaciones_intervencion"]
    if orient:
        items = "".join(f'<li>☑ {_e(o["orientacion"])}</li>' for o in orient)
        partes.append(f'<div class="fv-seccion"><h4>Orientaciones de atención</h4><ul class="fv-lista">{items}</ul></div>')
    if res["mediciones_complementarias"]:
        partes.append(
            '<div class="fv-seccion"><h4>Información complementaria</h4>'
            + "".join(f"<div>{_e(m)}</div>" for m in res["mediciones_complementarias"]) + "</div>"
        )
    origen = "Datos sintéticos" if res["origen_datos_entrenamiento"] == "SINTETICO" else res["origen_datos_entrenamiento"]
    partes.append(
        f'<div class="fv-pie">Prototipo {_e(res["version_modelo"])} · {_e(origen)} · '
        f'No sustituye el juicio profesional.</div></div>'
    )
    return "".join(partes)
