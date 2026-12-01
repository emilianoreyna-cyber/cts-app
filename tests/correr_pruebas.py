"""Corre los casos de prueba del notebook contra el motor y el paquete de modelos de CTS_App.

Ejecutar desde ~/CTS_App:
    python tests/correr_pruebas.py
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

import joblib  # noqa: E402
import cts_sistema as cts  # noqa: E402
import casos as c  # noqa: E402

paq = joblib.load(RAIZ / "sistema_cts_CTS-SIS-3.1.0-PROTOTIPO_SINTETICO.joblib")
total, ok, fallos = 0, 0, []

for cid, desc, datos, criterios in c.CASOS:
    res, _ = cts.evaluar_beneficiario({"ID": cid, **datos}, paq)
    for crit in criterios:
        total += 1
        try:
            paso = bool(c.verificar(res, crit))
        except Exception as e:
            paso, crit = False, (crit, f"error: {type(e).__name__}: {e}")
        if paso:
            ok += 1
        else:
            fallos.append((cid, crit))

# C31: misma persona, cambio de modalidad A -> B -> C -> D
base_p = {"ID": "C31", **c.PREG, "Edad": 44, "Sexo": "Femenino", "Actividad física": c.AFI}
pasos = [("A", {}), ("B", {"Circunferencia de cintura": 97}),
         ("C", {"Circunferencia de cintura": 97, **c.PA_N}),
         ("D", {"Circunferencia de cintura": 97, **c.PA_N, "Peso": 79, "Talla": 1.60})]
perfiles31 = []
for esperado, extra in pasos:
    r, _ = cts.evaluar_beneficiario({**base_p, **extra}, paq)
    perfiles31.append(r["perfil_operativo"]["id"])
    total += 1
    pob = r["probabilidad_obesidad_actual"]
    if (r["modalidad"]["utilizada"] == esperado and ((pob is None) == (esperado == "D"))
            and ((r["estado_nutricional"]["IMC"] is not None) == (esperado == "D"))):
        ok += 1
    else:
        fallos.append(("C31", esperado))
total += 1
if len(set(perfiles31)) == 1:
    ok += 1
else:
    fallos.append(("C31", f"perfil cambia entre pasos: {perfiles31}"))

# C39: pequeñas variaciones de medición; el perfil no debe cambiar
base39 = {"ID": "C39", **c.PREG, "Edad": 50, "Sexo": "Masculino", "Actividad física": c.AFI, "Peso": 84,
          "Talla": 1.72, "Circunferencia de cintura": 100, "Presión arterial sistólica": 128,
          "Presión arterial diastólica": 80}
variantes = [{}, {"Circunferencia de cintura": 102}, {"Circunferencia de cintura": 98},
             {"Presión arterial sistólica": 133, "Presión arterial diastólica": 85}, {"Peso": 85}]
perfiles39 = []
for v in variantes:
    r, _ = cts.evaluar_beneficiario({**base39, **v}, paq)
    perfiles39.append(r["perfil_operativo"]["id"])
total += 1
if len(set(perfiles39)) == 1 and perfiles39[0] == "P4":
    ok += 1
else:
    fallos.append(("C39", f"perfil cambia: {perfiles39}"))

print(f"Criterios: {total} · PASAN: {ok} · FALLAN: {total - ok}")
for f in fallos:
    print("  FALLA:", f)
