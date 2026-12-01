"""Crea el primer administrador desde la Terminal.

Ejecutar en la carpeta del proyecto, antes de abrir la app:
    .venv/bin/python crear_admin.py

La contraseña no se muestra al escribirla. Si ya existe un administrador activo, el script no crea otro:
los demás usuarios los da de alta el administrador desde la app.
"""
import getpass
import sys

import usuarios


def main() -> int:
    if usuarios.hay_administrador():
        print("Ya existe un administrador activo. Los demás usuarios se crean desde la app.")
        return 1

    nombre = input("Nombre del administrador: ").strip()
    clave = getpass.getpass("Contraseña (mínimo 8 caracteres): ")
    confirmacion = getpass.getpass("Repite la contraseña: ")
    if clave != confirmacion:
        print("Las contraseñas no coinciden. No se creó el administrador.")
        return 1

    try:
        usuarios.crear_usuario(nombre, clave, "administrador")
    except ValueError as error:
        print(f"No se creó el administrador: {error}")
        return 1

    print(f"Administrador '{nombre}' creado. Ya puedes abrir la app.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
