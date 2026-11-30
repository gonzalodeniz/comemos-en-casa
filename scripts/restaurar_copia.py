#!/usr/bin/env python3
"""Restaura una copia autenticada de la base de datos y las imágenes."""
import argparse
import shutil
import sys
import tempfile
from pathlib import Path

raiz = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(raiz / "backend" if (raiz / "backend" / "app").is_dir() else raiz))

from app.backups import BACKUP_ROOT, _MARCA_FIRMA, restore_backup_contents, verificar_firma_copia


def main() -> int:
    """Verifica una copia privada antes de invocar la restauración."""
    opciones = argparse.ArgumentParser(description="Restaura una copia de seguridad.")
    opciones.add_argument("copia", type=Path, help="Ruta de la copia que se restaurará.")
    opciones.add_argument("--sin-firma", action="store_true", help="Restaurar una copia sin autenticar.")
    argumentos = opciones.parse_args()
    BACKUP_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BACKUP_ROOT) as temporal:
        copia = Path(temporal) / "copia.zip"
        try:
            shutil.copyfile(argumentos.copia, copia)
        except OSError:
            print("No se pudo leer la copia; no se ha iniciado la restauración.", file=sys.stderr)
            return 1
        if argumentos.sin_firma:
            with copia.open("rb") as archivo:
                if copia.stat().st_size >= len(_MARCA_FIRMA) + 32:
                    archivo.seek(-(len(_MARCA_FIRMA) + 32), 2)
                    if archivo.read(len(_MARCA_FIRMA)) == _MARCA_FIRMA:
                        print("La copia contiene una firma; no puede restaurarse como copia sin firma.", file=sys.stderr)
                        return 1
            print("Advertencia: se restaurará una copia sin firma y no se puede autenticar su origen.", file=sys.stderr)
        elif not verificar_firma_copia(copia):
            print("La copia no se ha podido autenticar; no se ha restaurado.", file=sys.stderr)
            return 1
        try:
            restore_backup_contents(copia)
        except Exception:
            print("La restauración falló; puede ser necesaria una recuperación manual.", file=sys.stderr)
            return 1
    print("Copia restaurada correctamente.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
