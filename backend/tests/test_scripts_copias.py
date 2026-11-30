"""Comprueba los scripts de copias mediante su interfaz de línea de comandos."""
import hashlib
import hmac
import os
from pathlib import Path
import subprocess
import sys
import zipfile
import io
import pytest


def test_script_crea_copia_firmada_por_defecto(tmp_path):
    """Crea una copia firmada con datos e imágenes sin usar la aplicación web."""
    raiz = Path(__file__).resolve().parents[2]
    binarios = tmp_path / "bin"
    binarios.mkdir()
    volcado = binarios / "pg_dump"
    volcado.write_text("#!/bin/sh\nprintf 'datos de prueba'\n")
    volcado.chmod(0o755)
    imagen = tmp_path / "datos" / "comidas" / "imagen.webp"
    imagen.parent.mkdir(parents=True)
    imagen.write_bytes(b"imagen de prueba")
    entorno = {**os.environ, "PATH": f"{binarios}:{os.environ['PATH']}",
               "APP_DATA_ROOT": str(tmp_path / "datos"), "APP_BACKUP_ROOT": str(tmp_path / "copias"),
               "BACKUP_SIGNING_KEY": "11" * 32, "DATABASE_URL": "postgresql+psycopg://prueba:prueba@localhost/prueba"}

    resultado = subprocess.run([sys.executable, str(raiz / "scripts" / "crear_copia.py")], cwd=tmp_path, env=entorno, capture_output=True, text=True)

    assert resultado.returncode == 0, resultado.stderr
    copias = list((tmp_path / "copias").glob("comemos-backup-*.zip"))
    assert len(copias) == 1
    datos = copias[0].read_bytes()
    assert datos[-50:-32] == b"COMEMOS-BACKUP-V1:"
    assert hmac.compare_digest(datos[-32:], hmac.digest(bytes.fromhex("11" * 32), datos[:-50], hashlib.sha256))
    with zipfile.ZipFile(copias[0]) as copia:
        assert copia.read("database.sql") == b"datos de prueba"
        assert copia.read("images/comidas/imagen.webp") == b"imagen de prueba"


def test_script_crea_copia_sin_firma_solo_con_opcion(tmp_path):
    """Permite crear explícitamente un respaldo sin clave ni firma."""
    raiz = Path(__file__).resolve().parents[2]
    binarios = tmp_path / "bin"
    binarios.mkdir()
    volcado = binarios / "pg_dump"
    volcado.write_text("#!/bin/sh\nprintf 'datos de prueba'\n")
    volcado.chmod(0o755)
    entorno = {**os.environ, "PATH": f"{binarios}:{os.environ['PATH']}",
               "APP_DATA_ROOT": str(tmp_path / "datos"), "APP_BACKUP_ROOT": str(tmp_path / "copias"),
               "DATABASE_URL": "postgresql+psycopg://prueba:prueba@localhost/prueba"}
    entorno.pop("BACKUP_SIGNING_KEY", None)
    resultado = subprocess.run([sys.executable, str(raiz / "scripts" / "crear_copia.py"), "--sin-firma"], cwd=tmp_path, env=entorno, capture_output=True, text=True)
    assert resultado.returncode == 0, resultado.stderr
    archivo = next((tmp_path / "copias").glob("comemos-backup-*.zip"))
    assert b"COMEMOS-BACKUP-V1:" not in archivo.read_bytes()
    with zipfile.ZipFile(archivo) as copia:
        assert copia.read("database.sql") == b"datos de prueba"
    assert "sin firma" in resultado.stderr.lower()


def test_script_rechaza_copia_firmada_sin_clave(tmp_path):
    """No publica una copia sin firma cuando falta la clave por defecto."""
    raiz = Path(__file__).resolve().parents[2]
    binarios = tmp_path / "bin"
    binarios.mkdir()
    volcado = binarios / "pg_dump"
    volcado.write_text("#!/bin/sh\nprintf 'datos de prueba'\n")
    volcado.chmod(0o755)
    entorno = {**os.environ, "PATH": f"{binarios}:{os.environ['PATH']}",
               "APP_DATA_ROOT": str(tmp_path / "datos"), "APP_BACKUP_ROOT": str(tmp_path / "copias"),
               "DATABASE_URL": "postgresql+psycopg://prueba:prueba@localhost/prueba"}
    entorno.pop("BACKUP_SIGNING_KEY", None)
    resultado = subprocess.run([sys.executable, str(raiz / "scripts" / "crear_copia.py")], cwd=tmp_path, env=entorno, capture_output=True, text=True)
    assert resultado.returncode != 0
    assert not list((tmp_path / "copias").glob("*.zip"))
    assert "no se pudo crear" in resultado.stderr.lower()
    assert "traceback" not in resultado.stderr.lower()


def test_script_rechaza_copias_no_autenticadas_por_defecto(tmp_path):
    """Rechaza copias sin firma, alteradas o ajenas antes de ejecutar psql."""
    raiz = Path(__file__).resolve().parents[2]
    binarios = tmp_path / "bin"
    binarios.mkdir()
    psql = binarios / "psql"
    psql.write_text(f"#!/bin/sh\ntouch '{tmp_path / 'psql-ejecutado'}'\n")
    psql.chmod(0o755)
    archivo_zip = io.BytesIO()
    with zipfile.ZipFile(archivo_zip, "w") as archivo:
        archivo.writestr("database.sql", "SELECT 1;")
    contenido = archivo_zip.getvalue()
    firma = hmac.digest(bytes.fromhex("11" * 32), contenido, hashlib.sha256)
    ajena = hmac.digest(bytes.fromhex("22" * 32), contenido, hashlib.sha256)
    alterada = contenido[:40] + bytes([contenido[40] ^ 1]) + contenido[41:]
    muestras = (contenido, alterada + b"COMEMOS-BACKUP-V1:" + firma, contenido + b"COMEMOS-BACKUP-V1:" + ajena)
    entorno = {**os.environ, "PATH": f"{binarios}:{os.environ['PATH']}",
               "APP_DATA_ROOT": str(tmp_path / "datos"), "APP_BACKUP_ROOT": str(tmp_path / "copias"),
               "BACKUP_SIGNING_KEY": "11" * 32, "DATABASE_URL": "postgresql+psycopg://prueba:prueba@localhost/prueba"}
    for datos in muestras:
        copia = tmp_path / "copia.zip"
        copia.write_bytes(datos)
        resultado = subprocess.run([sys.executable, str(raiz / "scripts" / "restaurar_copia.py"), str(copia)], cwd=tmp_path, env=entorno, capture_output=True, text=True)
        assert resultado.returncode != 0
        assert "autenticar" in resultado.stderr.lower()
        assert not (tmp_path / "psql-ejecutado").exists()


def test_script_restaura_copia_sin_firma_con_opcion_explicita(tmp_path):
    """Restituye las imágenes y ejecuta el SQL al autorizar una copia sin firma."""
    raiz = Path(__file__).resolve().parents[2]
    binarios = tmp_path / "bin"
    binarios.mkdir()
    psql = binarios / "psql"
    psql.write_text(f"#!/bin/sh\ntouch '{tmp_path / 'psql-ejecutado'}'\n")
    psql.chmod(0o755)
    copia = tmp_path / "copia.zip"
    with zipfile.ZipFile(copia, "w") as archivo:
        archivo.writestr("database.sql", "SELECT 1;")
        archivo.writestr("images/comidas/foto.webp", b"imagen original")
    entorno = {**os.environ, "PATH": f"{binarios}:{os.environ['PATH']}",
               "APP_DATA_ROOT": str(tmp_path / "datos"), "APP_BACKUP_ROOT": str(tmp_path / "copias"),
               "DATABASE_URL": "postgresql+psycopg://prueba:prueba@localhost/prueba"}
    entorno.pop("BACKUP_SIGNING_KEY", None)
    resultado = subprocess.run([sys.executable, str(raiz / "scripts" / "restaurar_copia.py"), str(copia), "--sin-firma"], cwd=tmp_path, env=entorno, capture_output=True, text=True)
    assert resultado.returncode == 0, resultado.stderr
    assert "sin firma" in resultado.stderr.lower()
    assert (tmp_path / "psql-ejecutado").exists()
    assert (tmp_path / "datos" / "comidas" / "foto.webp").read_bytes() == b"imagen original"


def test_opcion_sin_firma_no_omite_verificacion_de_copia_firmada(tmp_path):
    """No trata como copia sin firma una copia que conserva un marcador de firma."""
    raiz = Path(__file__).resolve().parents[2]
    binarios = tmp_path / "bin"
    binarios.mkdir()
    psql = binarios / "psql"
    psql.write_text(f"#!/bin/sh\ntouch '{tmp_path / 'psql-ejecutado'}'\n")
    psql.chmod(0o755)
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w") as archivo:
        archivo.writestr("database.sql", "SELECT 1;")
    datos = memoria.getvalue()
    copia = tmp_path / "ajena.zip"
    copia.write_bytes(datos + b"COMEMOS-BACKUP-V1:" + hmac.digest(bytes.fromhex("22" * 32), datos, hashlib.sha256))
    entorno = {**os.environ, "PATH": f"{binarios}:{os.environ['PATH']}",
               "APP_DATA_ROOT": str(tmp_path / "datos"), "APP_BACKUP_ROOT": str(tmp_path / "copias"),
               "BACKUP_SIGNING_KEY": "11" * 32, "DATABASE_URL": "postgresql+psycopg://prueba:prueba@localhost/prueba"}
    resultado = subprocess.run([sys.executable, str(raiz / "scripts" / "restaurar_copia.py"), str(copia), "--sin-firma"], cwd=tmp_path, env=entorno, capture_output=True, text=True)
    assert resultado.returncode != 0
    assert not (tmp_path / "psql-ejecutado").exists()


def test_script_informa_fallo_de_restauracion_sin_anunciar_exito(tmp_path):
    """Avisa si la restauración falla después de aceptar una copia sin firma."""
    raiz = Path(__file__).resolve().parents[2]
    binarios = tmp_path / "bin"
    binarios.mkdir()
    psql = binarios / "psql"
    psql.write_text("#!/bin/sh\nexit 1\n")
    psql.chmod(0o755)
    copia = tmp_path / "copia.zip"
    with zipfile.ZipFile(copia, "w") as archivo:
        archivo.writestr("database.sql", "SELECT 1;")
    entorno = {**os.environ, "PATH": f"{binarios}:{os.environ['PATH']}",
               "APP_DATA_ROOT": str(tmp_path / "datos"), "APP_BACKUP_ROOT": str(tmp_path / "copias"),
               "DATABASE_URL": "postgresql+psycopg://prueba:prueba@localhost/prueba"}
    resultado = subprocess.run([sys.executable, str(raiz / "scripts" / "restaurar_copia.py"), str(copia), "--sin-firma"], cwd=tmp_path, env=entorno, capture_output=True, text=True)
    assert resultado.returncode != 0
    assert "recuperación manual" in resultado.stderr.lower()
    assert "correctamente" not in resultado.stdout.lower()


def test_script_informa_archivo_no_disponible_sin_iniciar_restauracion(tmp_path):
    """Muestra un error claro si el archivo seleccionado no existe."""
    raiz = Path(__file__).resolve().parents[2]
    entorno = {**os.environ, "APP_BACKUP_ROOT": str(tmp_path / "copias")}
    resultado = subprocess.run([sys.executable, str(raiz / "scripts" / "restaurar_copia.py"), str(tmp_path / "ausente.zip")], cwd=tmp_path, env=entorno, capture_output=True, text=True)
    assert resultado.returncode != 0
    assert "no se pudo leer" in resultado.stderr.lower()
    assert "traceback" not in resultado.stderr.lower()


def test_scripts_recuperan_copias_firmadas_y_sin_firma_en_postgres_aislado(tmp_path):
    """Prueba los dos modos con SQL e imágenes en almacenamiento desechable."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    url = os.getenv("HU024_ISOLATED_DATABASE_URL")
    if not url or os.getenv("RUN_DB_INTEGRATION") != "1":
        pytest.skip("Requiere PostgreSQL de prueba aislado")
    destino = make_url(url)
    assert destino.host in {"localhost", "127.0.0.1"} and destino.database == "hu024"
    raiz = Path(__file__).resolve().parents[2]
    motor = create_engine(url)
    with motor.begin() as conexion:
        conexion.execute(text("CREATE TABLE hu024_datos (valor text NOT NULL)"))
        conexion.execute(text("INSERT INTO hu024_datos VALUES ('original')"))
    imagen = tmp_path / "datos" / "comidas" / "foto.webp"
    imagen.parent.mkdir(parents=True)
    for sin_firma in (False, True):
        imagen.write_bytes(b"imagen original")
        with motor.begin() as conexion:
            conexion.execute(text("UPDATE hu024_datos SET valor='original'"))
        carpeta = tmp_path / ("copias-sin-firma" if sin_firma else "copias-firmadas")
        entorno = {**os.environ, "APP_DATA_ROOT": str(tmp_path / "datos"), "APP_BACKUP_ROOT": str(carpeta),
                   "DATABASE_URL": url, "BACKUP_SIGNING_KEY": "11" * 32}
        opcion = ["--sin-firma"] if sin_firma else []
        creacion = subprocess.run([sys.executable, str(raiz / "scripts" / "crear_copia.py"), *opcion], env=entorno, capture_output=True, text=True)
        assert creacion.returncode == 0, creacion.stderr
        copia = next(carpeta.glob("comemos-backup-*.zip"))
        with motor.begin() as conexion:
            conexion.execute(text("UPDATE hu024_datos SET valor='modificado'"))
        imagen.write_bytes(b"modificada")
        restauracion = subprocess.run([sys.executable, str(raiz / "scripts" / "restaurar_copia.py"), str(copia), *opcion], env=entorno, capture_output=True, text=True)
        assert restauracion.returncode == 0, restauracion.stderr
        with motor.connect() as conexion:
            assert conexion.execute(text("SELECT valor FROM hu024_datos")).scalar_one() == "original"
        assert imagen.read_bytes() == b"imagen original"
    motor.dispose()
