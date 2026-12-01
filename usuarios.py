"""Usuarios, roles e inicio de sesión de la app CTS.

- Roles: "administrador" (crea y administra usuarios) y "lector" (captura y tablero).
- Contraseñas: PBKDF2-SHA256 con sal aleatoria; nunca se guardan en texto plano.
- Bloqueo: tras MAX_INTENTOS fallos seguidos, la cuenta se bloquea BLOQUEO_MINUTOS minutos.
- Bitácora: cada entrada, salida, fallo y cambio de contraseña queda en la tabla `accesos`.
- Las tablas viven en la misma base que las evaluaciones (SQLite o PostgreSQL).
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import pandas as pd
from sqlalchemy import inspect, text

import almacen

ROLES = ("lector", "administrador")  # "lector" es el valor por defecto en el formulario
ITERACIONES = 310_000
MIN_CLAVE = 8
MAX_INTENTOS = 5
BLOQUEO_MINUTOS = 15


COLUMNAS_NUEVAS = {
    "intentos": "INTEGER NOT NULL DEFAULT 0",
    "bloqueado_hasta": "TEXT",
}


def _asegurar_tablas() -> None:
    """Crea las tablas si no existen y agrega columnas nuevas a una tabla de una versión anterior."""
    motor = almacen._motor()
    with motor.begin() as conn:
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS usuarios ("
            " usuario VARCHAR(64) PRIMARY KEY,"
            " clave TEXT NOT NULL,"
            " rol VARCHAR(16) NOT NULL,"
            " activo INTEGER NOT NULL DEFAULT 1,"
            " intentos INTEGER NOT NULL DEFAULT 0,"
            " bloqueado_hasta TEXT)"
        ))
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS accesos ("
            " fecha TEXT NOT NULL,"
            " usuario VARCHAR(64) NOT NULL,"
            " evento VARCHAR(32) NOT NULL)"
        ))
    existentes = {c["name"] for c in inspect(motor).get_columns("usuarios")}
    faltantes = [c for c in COLUMNAS_NUEVAS if c not in existentes]
    if faltantes:
        with motor.begin() as conn:
            for columna in faltantes:
                conn.execute(text(f"ALTER TABLE usuarios ADD COLUMN {columna} {COLUMNAS_NUEVAS[columna]}"))


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _cifrar(clave: str) -> str:
    sal = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), ITERACIONES).hex()
    return f"pbkdf2_sha256${ITERACIONES}${sal}${digest}"


def _coincide(clave: str, guardada: str) -> bool:
    _, iteraciones, sal, digest = guardada.split("$")
    calculado = hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), int(iteraciones)).hex()
    return hmac.compare_digest(calculado, digest)


def _validar_clave(clave: str) -> None:
    if len(clave) < MIN_CLAVE:
        raise ValueError(f"La contraseña debe tener al menos {MIN_CLAVE} caracteres.")


def registrar(usuario: str, evento: str) -> None:
    _asegurar_tablas()
    with almacen._motor().begin() as conn:
        conn.execute(
            text("INSERT INTO accesos (fecha, usuario, evento) VALUES (:f, :u, :e)"),
            {"f": _ahora().isoformat(timespec="seconds"), "u": usuario, "e": evento},
        )


def hay_usuarios() -> bool:
    _asegurar_tablas()
    with almacen._motor().connect() as conn:
        return conn.execute(text("SELECT COUNT(*) FROM usuarios")).scalar() > 0


def hay_administrador() -> bool:
    _asegurar_tablas()
    with almacen._motor().connect() as conn:
        n = conn.execute(text(
            "SELECT COUNT(*) FROM usuarios WHERE rol = 'administrador' AND activo = 1")).scalar()
    return n > 0


def crear_usuario(usuario: str, clave: str, rol: str) -> None:
    """Lanza ValueError si los datos no son válidos o el usuario ya existe."""
    usuario = usuario.strip()
    if not usuario:
        raise ValueError("Escribe un nombre de usuario.")
    if rol not in ROLES:
        raise ValueError("Rol no válido.")
    _validar_clave(clave)
    _asegurar_tablas()
    with almacen._motor().begin() as conn:
        existe = conn.execute(text("SELECT 1 FROM usuarios WHERE usuario = :u"), {"u": usuario}).first()
        if existe:
            raise ValueError("Ya existe un usuario con ese nombre.")
        conn.execute(
            text("INSERT INTO usuarios (usuario, clave, rol, activo, intentos) VALUES (:u, :c, :r, 1, 0)"),
            {"u": usuario, "c": _cifrar(clave), "r": rol},
        )


def verificar(usuario: str, clave: str) -> tuple[str | None, str]:
    """Devuelve (rol, mensaje). Si rol es None, el mensaje explica por qué no entró."""
    usuario = usuario.strip()
    _asegurar_tablas()
    with almacen._motor().connect() as conn:
        fila = conn.execute(
            text("SELECT clave, rol, activo, intentos, bloqueado_hasta FROM usuarios WHERE usuario = :u"),
            {"u": usuario},
        ).first()

    if fila is None:
        return None, "Usuario o contraseña incorrectos."
    clave_guardada, rol, activo, intentos, bloqueado_hasta = fila
    if not activo:
        return None, "Esta cuenta está desactivada. Pide a un administrador que la reactive."
    if bloqueado_hasta:
        hasta = datetime.fromisoformat(bloqueado_hasta)
        if hasta > _ahora():
            minutos = max(1, int((hasta - _ahora()).total_seconds() // 60) + 1)
            return None, f"Cuenta bloqueada temporalmente por varios intentos fallidos. Intenta en {minutos} minutos."

    if not _coincide(clave, clave_guardada):
        with almacen._motor().begin() as conn:
            if intentos + 1 >= MAX_INTENTOS:
                bloqueo = (_ahora() + timedelta(minutes=BLOQUEO_MINUTOS)).isoformat()
                conn.execute(text("UPDATE usuarios SET intentos = 0, bloqueado_hasta = :b WHERE usuario = :u"),
                             {"b": bloqueo, "u": usuario})
            else:
                conn.execute(text("UPDATE usuarios SET intentos = :i WHERE usuario = :u"),
                             {"i": intentos + 1, "u": usuario})
        registrar(usuario, "fallo")
        return None, "Usuario o contraseña incorrectos."

    with almacen._motor().begin() as conn:
        conn.execute(text("UPDATE usuarios SET intentos = 0, bloqueado_hasta = NULL WHERE usuario = :u"),
                     {"u": usuario})
    registrar(usuario, "entrada")
    return rol, ""


def cambiar_clave(usuario: str, clave_actual: str, clave_nueva: str) -> None:
    """El propio usuario cambia su contraseña. Lanza ValueError si la actual no coincide."""
    _validar_clave(clave_nueva)
    with almacen._motor().connect() as conn:
        fila = conn.execute(text("SELECT clave FROM usuarios WHERE usuario = :u"), {"u": usuario}).first()
    if fila is None or not _coincide(clave_actual, fila[0]):
        raise ValueError("La contraseña actual no es correcta.")
    _guardar_clave(usuario, clave_nueva)
    registrar(usuario, "cambio_clave")


def restablecer_clave(usuario: str, clave_nueva: str) -> None:
    """Un administrador asigna una contraseña nueva a otro usuario."""
    _validar_clave(clave_nueva)
    _guardar_clave(usuario, clave_nueva)


def _guardar_clave(usuario: str, clave_nueva: str) -> None:
    with almacen._motor().begin() as conn:
        conn.execute(
            text("UPDATE usuarios SET clave = :c, intentos = 0, bloqueado_hasta = NULL WHERE usuario = :u"),
            {"c": _cifrar(clave_nueva), "u": usuario},
        )


def cambiar_estado(usuario: str, activo: bool) -> None:
    """Activa o desactiva una cuenta. No permite dejar el sistema sin administradores activos."""
    with almacen._motor().connect() as conn:
        rol = conn.execute(text("SELECT rol FROM usuarios WHERE usuario = :u"), {"u": usuario}).scalar()
    if rol is None:
        raise ValueError("Usuario no encontrado.")
    if not activo and rol == "administrador":
        with almacen._motor().connect() as conn:
            admins = conn.execute(text(
                "SELECT COUNT(*) FROM usuarios WHERE rol = 'administrador' AND activo = 1")).scalar()
        if admins <= 1:
            raise ValueError("Debe quedar al menos un administrador activo.")
    with almacen._motor().begin() as conn:
        conn.execute(text("UPDATE usuarios SET activo = :a WHERE usuario = :u"),
                     {"a": 1 if activo else 0, "u": usuario})


def listar_usuarios() -> pd.DataFrame:
    _asegurar_tablas()
    with almacen._motor().connect() as conn:
        df = pd.read_sql(text("SELECT usuario, rol, activo FROM usuarios ORDER BY usuario"), conn)
    df["activo"] = df["activo"].map({1: "Sí", 0: "No"}).fillna("No")
    return df


def bitacora(limite: int = 200) -> pd.DataFrame:
    _asegurar_tablas()
    with almacen._motor().connect() as conn:
        return pd.read_sql(
            text("SELECT fecha, usuario, evento FROM accesos ORDER BY fecha DESC LIMIT :n"),
            conn, params={"n": limite},
        )
