#!/usr/bin/env python3
"""Crea una copia firmada de la base de datos y las imágenes."""
import sys
import argparse
from pathlib import Path

raiz = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(raiz / "backend" if (raiz / "backend" / "app").is_dir() else raiz))

from app.backups import create_backup_archive


def main() -> int:
    """Ejecuta la creación y comunica el nombre de la copia generada."""
    opciones = argparse.ArgumentParser(description="Crea una copia de seguridad.")
    opciones.add_argument("--sin-firma", action="store_true", help="Crear una copia sin autenticar.")
    argumentos = opciones.parse_args()
    if argumentos.sin_firma:
        print("Advertencia: la copia se creará sin firma y no estará autenticada.", file=sys.stderr)
    try:
        nombre = create_backup_archive(sin_firma=argumentos.sin_firma)
    except Exception:
        print("No se pudo crear la copia. Comprueba la configuración y la clave de firma.", file=sys.stderr)
        return 1
    print(nombre)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
