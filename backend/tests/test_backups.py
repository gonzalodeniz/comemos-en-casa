"""Verifica la creación de copias de seguridad desde la API."""
from meal_planning_test_support import api_delete, api_get, api_post, authenticate, meal_database


def test_copia_manual_nueva_usa_prefijo_comemos(meal_database, tmp_path, monkeypatch):
    """Comprueba el nombre de una copia manual creada por la API."""
    import re
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "copias")
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "imagenes")
    monkeypatch.setattr(backups, "create_database_dump", lambda destino: destino.write_bytes(b"datos"))
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    sesion = authenticate(meal_database)
    respuesta = api_post("/api/v1/backups", payload={}, cookies=sesion, csrf_token=sesion["csrf_token"])
    assert respuesta.status_code == 201
    assert re.fullmatch(r"comemos-backup-\d{8}T\d{6}Z\.zip", respuesta.json()["filename"])
    assert (backups.BACKUP_ROOT / respuesta.json()["filename"]).is_file()


def test_copia_automatica_nueva_usa_prefijo_comemos(meal_database, tmp_path, monkeypatch):
    """Comprueba el nombre de una copia creada por el programador."""
    import asyncio
    import re
    import app.backups as backups
    from app.models import BackupSchedule

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "copias")
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "imagenes")
    monkeypatch.setattr(backups, "create_database_dump", lambda destino: destino.write_bytes(b"datos"))
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    with meal_database() as db:
        db.add(BackupSchedule(id=1, frequency="daily", maximum=3))
        db.commit()
    assert asyncio.run(backups.run_scheduled_backup(session_factory=meal_database))
    copias = list(backups.BACKUP_ROOT.glob("*.zip"))
    assert len(copias) == 1
    assert re.fullmatch(r"comemos-backup-\d{8}T\d{6}Z\.zip", copias[0].name)


def test_listado_ordena_cronologicamente_ambos_formatos(meal_database, tmp_path, monkeypatch):
    """Muestra primero las copias más recientes sin depender del prefijo."""
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path)
    nombres = ["backup-20260103T000000Z.zip", "comemos-backup-20260102T000000Z.zip", "backup-20260101T000000Z.zip"]
    for nombre in nombres:
        (tmp_path / nombre).write_bytes(b"copia")
    sesion = authenticate(meal_database)
    respuesta = api_get("/api/v1/backups", cookies=sesion)
    assert respuesta.status_code == 200
    assert [copia["filename"] for copia in respuesta.json()["backups"]] == nombres


def test_descarga_acepta_nombres_anteriores_y_nuevos(meal_database, tmp_path, monkeypatch):
    """Permite descargar tanto copias existentes como copias con el nuevo prefijo."""
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path)
    sesion = authenticate(meal_database)
    for nombre in ("backup-20260101T000000Z.zip", "comemos-backup-20260102T000000Z.zip"):
        (tmp_path / nombre).write_bytes(b"copia")
        respuesta = api_get(f"/api/v1/backups/{nombre}", cookies=sesion)
        assert respuesta.status_code == 200
        assert respuesta.content == b"copia"


def test_subida_acepta_ambos_nombres_sin_relajar_la_firma(meal_database, tmp_path, monkeypatch):
    """Admite ambos nombres solo si la copia supera la comprobación de firma."""
    import asyncio
    import hashlib
    import hmac
    import io
    import zipfile
    from httpx import ASGITransport, AsyncClient
    import app.backups as backups
    from app.main import app

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path)
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    sesion = authenticate(meal_database)
    contenido = io.BytesIO()
    with zipfile.ZipFile(contenido, "w") as copia:
        copia.writestr("database.sql", "SELECT 1;")
    datos = contenido.getvalue()
    firmado = datos + b"COMEMOS-BACKUP-V1:" + hmac.digest(bytes.fromhex("11" * 32), datos, hashlib.sha256)

    async def subir(nombre, cuerpo):
        """Envía bytes de copia con una sesión autenticada."""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver", cookies=sesion) as cliente:
            return await cliente.post("/api/v1/backups/upload", params={"filename": nombre}, content=cuerpo, headers={"Origin": "http://localhost:5173", "X-CSRF-Token": sesion["csrf_token"]})

    for prefijo in ("backup", "comemos-backup"):
        nombre = f"{prefijo}-20260101T000000Z.zip"
        assert asyncio.run(subir(nombre, datos)).status_code == 400
        assert not (tmp_path / nombre).exists()
        assert asyncio.run(subir(nombre, firmado)).status_code == 201
        assert (tmp_path / nombre).read_bytes() == firmado


def test_eliminacion_acepta_nombres_anteriores_y_nuevos(meal_database, tmp_path, monkeypatch):
    """Elimina una copia seleccionada con cualquiera de los dos nombres."""
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path)
    sesion = authenticate(meal_database)
    for nombre in ("backup-20260101T000000Z.zip", "comemos-backup-20260102T000000Z.zip"):
        (tmp_path / nombre).write_bytes(b"copia")
        respuesta = api_delete(f"/api/v1/backups/{nombre}", cookies=sesion)
        assert respuesta.status_code == 204
        assert not (tmp_path / nombre).exists()


def test_restauracion_acepta_ambos_nombres_sin_relajar_la_firma(meal_database, tmp_path, monkeypatch):
    """Restaura solo copias autenticadas con cualquiera de los nombres."""
    import hashlib
    import hmac
    import io
    import zipfile
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path)
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    contenido = io.BytesIO()
    with zipfile.ZipFile(contenido, "w") as copia:
        copia.writestr("database.sql", "SELECT 1;")
    datos = contenido.getvalue()
    firmado = datos + b"COMEMOS-BACKUP-V1:" + hmac.digest(bytes.fromhex("11" * 32), datos, hashlib.sha256)
    restauraciones = []
    monkeypatch.setattr(backups, "restore_backup_contents", lambda ruta: restauraciones.append(ruta.read_bytes()))
    sesion = authenticate(meal_database)
    for nombre in ("backup-20260101T000000Z.zip", "comemos-backup-20260102T000000Z.zip"):
        archivo = tmp_path / nombre
        archivo.write_bytes(datos)
        respuesta = api_post(f"/api/v1/backups/{nombre}/restore", payload={}, cookies=sesion, csrf_token=sesion["csrf_token"])
        assert respuesta.status_code == 400
        archivo.write_bytes(firmado)
        respuesta = api_post(f"/api/v1/backups/{nombre}/restore", payload={}, cookies=sesion, csrf_token=sesion["csrf_token"])
        assert respuesta.status_code == 200
    assert restauraciones == [firmado, firmado]


def test_retencion_ordena_cronologicamente_ambos_formatos(meal_database, tmp_path, monkeypatch):
    """Conserva las copias más recientes aunque sus prefijos sean distintos."""
    import asyncio
    import app.backups as backups
    from app.models import BackupSchedule

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path)
    for nombre in ("backup-20260101T000000Z.zip", "comemos-backup-20260102T000000Z.zip", "backup-20260103T000000Z.zip"):
        (tmp_path / nombre).write_bytes(b"previa")
    with meal_database() as db:
        db.add(BackupSchedule(id=1, frequency="daily", maximum=2))
        db.commit()
    monkeypatch.setattr(backups, "create_backup_archive", lambda: (tmp_path / "comemos-backup-20260104T000000Z.zip").write_bytes(b"nueva"))
    assert asyncio.run(backups.run_scheduled_backup(session_factory=meal_database))
    assert sorted(archivo.name for archivo in tmp_path.glob("*.zip")) == ["backup-20260103T000000Z.zip", "comemos-backup-20260104T000000Z.zip"]


def test_recupera_copia_automatica_en_postgres_aislado(meal_database, tmp_path, monkeypatch):
    """Restaura base de datos e imágenes a partir de una copia programada real."""
    import asyncio
    import os
    import pytest
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url
    import app.backups as backups
    from app.models import BackupSchedule

    url = os.getenv("HU023_ISOLATED_DATABASE_URL")
    if not url or os.getenv("RUN_DB_INTEGRATION") != "1":
        pytest.skip("Requiere PostgreSQL de prueba aislado")
    destino = make_url(url)
    assert destino.host in {"localhost", "127.0.0.1"} and destino.database == "hu023"
    motor = create_engine(url)
    with motor.begin() as conexion:
        conexion.execute(text("CREATE TABLE hu023_datos (valor text NOT NULL)"))
        conexion.execute(text("INSERT INTO hu023_datos VALUES ('original')"))
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "imagenes")
    imagen = backups.DATA_ROOT / "comidas" / "foto.webp"
    imagen.parent.mkdir(parents=True)
    imagen.write_bytes(b"original")
    with meal_database() as db:
        db.add(BackupSchedule(id=1, frequency="daily", maximum=2))
        db.commit()
    assert asyncio.run(backups.run_scheduled_backup(session_factory=meal_database))
    nombre = next(backups.BACKUP_ROOT.glob("comemos-backup-*.zip")).name
    with motor.begin() as conexion:
        conexion.execute(text("UPDATE hu023_datos SET valor = 'modificado'"))
    imagen.write_bytes(b"modificada")
    cookies = authenticate(meal_database)
    respuesta = api_post(f"/api/v1/backups/{nombre}/restore", payload={}, cookies=cookies, csrf_token=cookies["csrf_token"])
    assert respuesta.status_code == 200, respuesta.text
    with motor.connect() as conexion:
        assert conexion.execute(text("SELECT valor FROM hu023_datos")).scalar_one() == "original"
    assert imagen.read_bytes() == b"original"
    motor.dispose()


def test_recupera_copia_firmada_descargada_en_postgres_aislado(meal_database, tmp_path, monkeypatch):
    """Recupera datos reales e imágenes tras descargar y subir una copia propia."""
    import asyncio
    import os
    import pytest
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url
    import app.backups as backups
    from app.main import app

    url = os.getenv("HU022_ISOLATED_DATABASE_URL")
    if not url or os.getenv("RUN_DB_INTEGRATION") != "1":
        pytest.skip("Requiere PostgreSQL de prueba aislado")
    destino = make_url(url)
    assert destino.host in {"localhost", "127.0.0.1"} and destino.database == "hu022"
    motor = create_engine(url)
    with motor.begin() as conexion:
        conexion.execute(text("CREATE TABLE hu022_datos (valor text NOT NULL)"))
        conexion.execute(text("INSERT INTO hu022_datos VALUES ('original')"))
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "images")
    imagen = backups.DATA_ROOT / "comidas" / "imagen.webp"
    imagen.parent.mkdir(parents=True)
    imagen.write_bytes(b"original")
    cookies = authenticate(meal_database)
    creada = api_post("/api/v1/backups", payload={}, cookies=cookies, csrf_token=cookies["csrf_token"])
    assert creada.status_code == 201
    nombre = creada.json()["filename"]
    descarga = api_get(f"/api/v1/backups/{nombre}", cookies=cookies)
    assert descarga.status_code == 200
    with motor.begin() as conexion:
        conexion.execute(text("UPDATE hu022_datos SET valor = 'modificado'"))
    imagen.write_bytes(b"modificada")
    almacenada = api_post(f"/api/v1/backups/{nombre}/restore", payload={}, cookies=cookies, csrf_token=cookies["csrf_token"])
    assert almacenada.status_code == 200, almacenada.text
    with motor.begin() as conexion:
        assert conexion.execute(text("SELECT valor FROM hu022_datos")).scalar_one() == "original"
        conexion.execute(text("UPDATE hu022_datos SET valor = 'modificado de nuevo'"))
    assert imagen.read_bytes() == b"original"
    imagen.write_bytes(b"modificada de nuevo")
    (backups.BACKUP_ROOT / nombre).unlink()

    async def subir():
        """Reimporta los bytes descargados mediante la API."""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver", cookies=cookies) as cliente:
            return await cliente.post("/api/v1/backups/upload", params={"filename": nombre}, content=descarga.content, headers={"Origin": "http://localhost:5173", "X-CSRF-Token": cookies["csrf_token"]})

    assert asyncio.run(subir()).status_code == 201
    restaurada = api_post(f"/api/v1/backups/{nombre}/restore", payload={}, cookies=cookies, csrf_token=cookies["csrf_token"])
    assert restaurada.status_code == 200, restaurada.text
    with motor.connect() as conexion:
        assert conexion.execute(text("SELECT valor FROM hu022_datos")).scalar_one() == "original"
    assert imagen.read_bytes() == b"original"
    motor.dispose()


def test_crea_copia_manual_firmada_y_listada(meal_database, tmp_path, monkeypatch):
    """Comprueba que la copia creada se autentica y aparece en el listado."""
    import hashlib
    import hmac
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "images")
    monkeypatch.setattr(backups, "create_database_dump", lambda target: target.write_bytes(b"database"))
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    cookies = authenticate(meal_database)
    respuesta = api_post("/api/v1/backups", payload={}, cookies=cookies, csrf_token=cookies["csrf_token"])
    assert respuesta.status_code == 201
    nombre = respuesta.json()["filename"]
    datos = (backups.BACKUP_ROOT / nombre).read_bytes()
    assert datos[-50:-32] == b"COMEMOS-BACKUP-V1:"
    assert hmac.compare_digest(datos[-32:], hmac.digest(bytes.fromhex("11" * 32), datos[:-50], hashlib.sha256))
    assert nombre in [copia["filename"] for copia in api_get("/api/v1/backups", cookies=cookies).json()["backups"]]


def test_no_crea_copias_si_falta_clave_de_firma(meal_database, tmp_path, monkeypatch):
    """Evita publicar copias sin autenticar cuando falta la clave."""
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "images")
    monkeypatch.setattr(backups, "create_database_dump", lambda target: target.write_bytes(b"database"))
    monkeypatch.delenv("BACKUP_SIGNING_KEY", raising=False)
    cookies = authenticate(meal_database)
    respuesta = api_post("/api/v1/backups", payload={}, cookies=cookies, csrf_token=cookies["csrf_token"])
    assert respuesta.status_code == 500
    assert list(backups.BACKUP_ROOT.glob("*.zip")) == []


def test_rechaza_subida_de_copia_sin_firma(meal_database, tmp_path, monkeypatch):
    """Impide almacenar un ZIP sin autenticar aunque tenga un volcado SQL."""
    import asyncio
    import io
    import zipfile
    from httpx import ASGITransport, AsyncClient
    import app.backups as backups
    from app.main import app

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path)
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    cookies = authenticate(meal_database)
    contenido = io.BytesIO()
    with zipfile.ZipFile(contenido, "w") as archivo:
        archivo.writestr("database.sql", "SELECT 1;")

    async def enviar():
        """Sube una copia sin firma con una sesión activa."""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver", cookies=cookies) as cliente:
            return await cliente.post("/api/v1/backups/upload", params={"filename": "backup-20261117T100000Z.zip"}, content=contenido.getvalue(), headers={"Origin": "http://localhost:5173", "X-CSRF-Token": cookies["csrf_token"]})

    respuesta = asyncio.run(enviar())
    assert respuesta.status_code == 400
    assert not (tmp_path / "backup-20261117T100000Z.zip").exists()


def test_rechaza_copia_alterada_y_de_otra_instalacion(meal_database, tmp_path, monkeypatch):
    """Comprueba que subir y restaurar no aceptan datos modificados ni claves ajenas."""
    import asyncio
    import hashlib
    import hmac
    import io
    import zipfile
    from httpx import ASGITransport, AsyncClient
    import app.backups as backups
    from app.main import app

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path)
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    contenido = io.BytesIO()
    with zipfile.ZipFile(contenido, "w") as archivo:
        archivo.writestr("database.sql", "SELECT 1;")
    datos = contenido.getvalue()
    propia = datos + b"COMEMOS-BACKUP-V1:" + hmac.digest(bytes.fromhex("11" * 32), datos, hashlib.sha256)
    ajena = datos + b"COMEMOS-BACKUP-V1:" + hmac.digest(bytes.fromhex("22" * 32), datos, hashlib.sha256)
    alterada = propia[:40] + bytes([propia[40] ^ 1]) + propia[41:]
    cookies = authenticate(meal_database)
    llamadas = []
    monkeypatch.setattr(backups, "restore_backup_contents", lambda fuente: llamadas.append(fuente))
    nombre = "backup-20261117T100000Z.zip"

    async def subir(datos):
        """Sube la copia de prueba con una sesión activa."""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver", cookies=cookies) as cliente:
            return await cliente.post("/api/v1/backups/upload", params={"filename": nombre}, content=datos, headers={"Origin": "http://localhost:5173", "X-CSRF-Token": cookies["csrf_token"]})

    for datos in (alterada, ajena):
        assert asyncio.run(subir(datos)).status_code == 400
        assert not (tmp_path / nombre).exists()
        (tmp_path / nombre).write_bytes(datos)
        respuesta = api_post(f"/api/v1/backups/{nombre}/restore", payload={}, cookies=cookies, csrf_token=cookies["csrf_token"])
        assert respuesta.status_code == 400
        assert not llamadas
        (tmp_path / nombre).unlink()


def test_rechaza_restaurar_copia_almacenada_sin_firma(meal_database, tmp_path, monkeypatch):
    """Rechaza la copia antes de llamar al restaurador o modificar imágenes."""
    import zipfile
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    backups.BACKUP_ROOT.mkdir()
    copia = backups.BACKUP_ROOT / "backup-20261117T100000Z.zip"
    with zipfile.ZipFile(copia, "w") as archivo:
        archivo.writestr("database.sql", "SELECT 1;")
    llamadas = []
    monkeypatch.setattr(backups, "restore_backup_contents", lambda fuente: llamadas.append(fuente))
    cookies = authenticate(meal_database)
    respuesta = api_post(f"/api/v1/backups/{copia.name}/restore", payload={}, cookies=cookies, csrf_token=cookies["csrf_token"])
    assert respuesta.status_code == 400
    assert not llamadas


def test_backup_endpoint_requires_authenticated_user(meal_database):
    response = api_post("/api/v1/backups", payload={})

    assert response.status_code == 401


def test_backup_excludes_nested_backup_and_temporary_directories(tmp_path, monkeypatch):
    """Evita que la copia se incluya a sí misma o incorpore archivos temporales."""
    import zipfile
    import app.backups as backups

    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "data")
    monkeypatch.setattr(backups, "BACKUP_ROOT", backups.DATA_ROOT / "backups")
    monkeypatch.setattr(backups, "create_database_dump", lambda target: target.write_bytes(b"database"))
    (backups.DATA_ROOT / "comidas").mkdir(parents=True)
    (backups.DATA_ROOT / "comidas" / "image.webp").write_bytes(b"image")
    (backups.DATA_ROOT / ".tmp").mkdir()
    (backups.DATA_ROOT / ".tmp" / "temporary").write_bytes(b"temporary")
    (backups.DATA_ROOT / "other").mkdir()
    (backups.DATA_ROOT / "other" / "keep.txt").write_bytes(b"other")
    filename = backups.create_backup_archive()
    with zipfile.ZipFile(backups.BACKUP_ROOT / filename) as archive:
        assert set(archive.namelist()) == {"database.sql", "images/comidas/image.webp"}


def test_backup_endpoint_creates_database_and_images_snapshot(meal_database, tmp_path, monkeypatch):
    import app.backups as backups

    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "images")
    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setattr(backups, "create_database_dump", lambda target: target.write_bytes(b"database"))
    backups.DATA_ROOT.mkdir()
    (backups.DATA_ROOT / "example.webp").write_bytes(b"image")
    cookies = authenticate(meal_database)

    response = api_post("/api/v1/backups", payload={}, cookies=cookies, csrf_token=cookies["csrf_token"])

    assert response.status_code == 201
    assert response.json()["status"] == "created"
    archive = backups.BACKUP_ROOT / response.json()["filename"]
    assert archive.is_file()


def test_backup_list_requires_authenticated_user(meal_database):
    response = api_get("/api/v1/backups")

    assert response.status_code == 401


def test_backup_list_returns_available_archives(meal_database, tmp_path, monkeypatch):
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    backups.BACKUP_ROOT.mkdir()
    (backups.BACKUP_ROOT / "backup-20261117T100000Z.zip").write_bytes(b"archive")
    (backups.BACKUP_ROOT / "unrelated.zip").write_bytes(b"ignore")
    cookies = authenticate(meal_database)

    response = api_get("/api/v1/backups", cookies=cookies)

    assert response.status_code == 200
    assert response.json() == {"backups": [{"filename": "backup-20261117T100000Z.zip", "size": 7}]}


def test_backup_delete_requires_authenticated_user(meal_database):
    response = api_delete("/api/v1/backups/backup-20261117T100000Z.zip")

    assert response.status_code == 401


def test_backup_delete_removes_selected_archive(meal_database, tmp_path, monkeypatch):
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    backups.BACKUP_ROOT.mkdir()
    archive = backups.BACKUP_ROOT / "backup-20261117T100000Z.zip"
    archive.write_bytes(b"archive")
    cookies = authenticate(meal_database)

    response = api_delete(f"/api/v1/backups/{archive.name}", cookies=cookies)

    assert response.status_code == 204
    assert not archive.exists()


def test_backup_download_returns_selected_archive(meal_database, tmp_path, monkeypatch):
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    backups.BACKUP_ROOT.mkdir()
    (backups.BACKUP_ROOT / "backup-20261117T100000Z.zip").write_bytes(b"archive bytes")
    cookies = authenticate(meal_database)

    response = api_get("/api/v1/backups/backup-20261117T100000Z.zip", cookies=cookies)

    assert response.status_code == 200
    assert response.content == b"archive bytes"
    assert response.headers["content-type"] == "application/zip"


def test_backup_download_rejects_unknown_filename(meal_database, tmp_path, monkeypatch):
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    backups.BACKUP_ROOT.mkdir()
    (backups.BACKUP_ROOT / "backup-20261117T100000Z.zip").write_bytes(b"archive")
    cookies = authenticate(meal_database)

    response = api_get("/api/v1/backups/../../secret.zip", cookies=cookies)

    assert response.status_code == 404


def test_backup_restore_requires_authenticated_user(meal_database):
    response = api_post("/api/v1/backups/backup-20261117T100000Z.zip/restore", payload={})

    assert response.status_code == 401


def test_backup_restore_replaces_database_and_images_from_archive(meal_database, tmp_path, monkeypatch):
    import zipfile
    import app.backups as backups

    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    backups.BACKUP_ROOT.mkdir()
    archive = backups.BACKUP_ROOT / "backup-20261117T100000Z.zip"
    with zipfile.ZipFile(archive, "w") as package:
        package.writestr("database.sql", "-- valid dump")
        package.writestr("images/comidas/item.webp", b"image")
    backups.firmar_copia(archive)
    restored = []
    monkeypatch.setattr(backups, "restore_backup_contents", lambda source: restored.append(source))
    cookies = authenticate(meal_database)

    response = api_post(f"/api/v1/backups/{archive.name}/restore", payload={}, cookies=cookies, csrf_token=cookies["csrf_token"])

    assert response.status_code == 200
    assert response.json() == {"status": "restored"}
    assert len(restored) == 1


def test_backup_restore_rejects_invalid_archive_and_reports_manual_recovery(meal_database, tmp_path, monkeypatch):
    import app.backups as backups

    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    backups.BACKUP_ROOT.mkdir()
    (backups.BACKUP_ROOT / "backup-20261117T100000Z.zip").write_bytes(b"not a zip")
    backups.firmar_copia(backups.BACKUP_ROOT / "backup-20261117T100000Z.zip")
    cookies = authenticate(meal_database)

    response = api_post("/api/v1/backups/backup-20261117T100000Z.zip/restore", payload={}, cookies=cookies, csrf_token=cookies["csrf_token"])

    assert response.status_code == 500
    assert "recuperación debe realizarse manualmente" in response.json()["detail"]


def test_restore_service_applies_database_and_restores_image_files(tmp_path, monkeypatch):
    import zipfile
    import app.backups as backups

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "data")
    backups.BACKUP_ROOT.mkdir()
    (backups.DATA_ROOT / "backups").mkdir(parents=True)
    (backups.DATA_ROOT / "backups" / "keep.zip").write_bytes(b"keep")
    (backups.DATA_ROOT / "other").mkdir()
    (backups.DATA_ROOT / "other" / "keep.txt").write_bytes(b"keep")
    archive = backups.BACKUP_ROOT / "backup-20261117T100000Z.zip"
    with zipfile.ZipFile(archive, "w") as package:
        package.writestr("database.sql", "-- dump")
        package.writestr("images/comidas/new.webp", b"new image")
    executed = []
    monkeypatch.setattr(backups, "restore_database_dump", lambda source: executed.append(source.read_text()))

    backups.restore_backup_contents(archive)

    assert executed == ["-- dump"]
    assert (backups.DATA_ROOT / "comidas/new.webp").read_bytes() == b"new image"
    assert (backups.DATA_ROOT / "backups/keep.zip").read_bytes() == b"keep"
    assert (backups.DATA_ROOT / "other/keep.txt").read_bytes() == b"keep"


def test_restore_removes_postgres_17_setting_unsupported_by_postgres_16(tmp_path, monkeypatch):
    from pathlib import Path
    import app.backups as backups

    dump = tmp_path / "database.sql"
    dump.write_text("SET statement_timeout = 0;\nSET transaction_timeout = 0;\nSELECT 1;\n")
    command = []

    def run(args, **kwargs):
        command.extend(args)
        assert "SET transaction_timeout" not in Path(args[-1]).read_text()

    monkeypatch.setattr(backups.subprocess, "run", run)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user:pass@localhost:5432/db")

    backups.restore_database_dump(dump)

    assert "--single-transaction" in command


def test_backup_schedule_requires_authenticated_user(meal_database):
    response = api_post("/api/v1/backups/schedule", payload={})

    assert response.status_code == 401


def test_user_can_save_daily_or_weekly_schedule_and_maximum(meal_database):
    cookies = authenticate(meal_database)

    response = api_post("/api/v1/backups/schedule", payload={"frequency": "weekly", "maximum": 5}, cookies=cookies, csrf_token=cookies["csrf_token"])

    assert response.status_code == 200
    assert response.json() == {"frequency": "weekly", "maximum": 5, "enabled": True}


def test_copia_programada_contiene_datos_imagenes_y_firma(meal_database, tmp_path, monkeypatch):
    """Comprueba el contenido y la autenticidad de una copia programada."""
    import asyncio
    import hashlib
    import hmac
    import io
    import zipfile
    import app.backups as backups
    from app.models import BackupSchedule

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "imagenes")
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    monkeypatch.setattr(backups, "create_database_dump", lambda destino: destino.write_bytes(b"datos"))
    imagen = backups.DATA_ROOT / "comidas" / "foto.webp"
    imagen.parent.mkdir(parents=True)
    imagen.write_bytes(b"imagen")
    with meal_database() as db:
        db.add(BackupSchedule(id=1, frequency="daily", maximum=2))
        db.commit()
    assert asyncio.run(backups.run_scheduled_backup(session_factory=meal_database))
    archivo = next(backups.BACKUP_ROOT.glob("comemos-backup-*.zip"))
    datos = archivo.read_bytes()
    assert datos[-50:-32] == b"COMEMOS-BACKUP-V1:"
    assert hmac.compare_digest(datos[-32:], hmac.digest(bytes.fromhex("11" * 32), datos[:-50], hashlib.sha256))
    with zipfile.ZipFile(io.BytesIO(datos)) as copia:
        assert copia.read("database.sql") == b"datos"
        assert copia.read("images/comidas/foto.webp") == b"imagen"


def test_fallo_firma_no_publica_ni_elimina_copias_previas(meal_database, tmp_path, monkeypatch):
    """Conserva los respaldos y la programación si falla la firma."""
    import asyncio
    import pytest
    import app.backups as backups
    from app.models import BackupSchedule

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path)
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "imagenes")
    monkeypatch.setattr(backups, "create_database_dump", lambda destino: destino.write_bytes(b"datos"))
    anteriores = {"backup-20200101T000000Z.zip": b"primera", "backup-20200102T000000Z.zip": b"segunda"}
    for nombre, contenido in anteriores.items():
        (tmp_path / nombre).write_bytes(contenido)
    with meal_database() as db:
        db.add(BackupSchedule(id=1, frequency="daily", maximum=1))
        db.commit()

    def fallar_firma(archivo):
        """Simula un error después de escribir una firma parcial."""
        with archivo.open("ab") as destino:
            destino.write(b"firma parcial")
        raise OSError("fallo de firma")

    monkeypatch.setattr(backups, "firmar_copia", fallar_firma)
    with pytest.raises(OSError, match="fallo de firma"):
        asyncio.run(backups.run_scheduled_backup(session_factory=meal_database))
    assert {archivo.name: archivo.read_bytes() for archivo in tmp_path.glob("*.zip")} == anteriores
    with meal_database() as db:
        assert db.get(BackupSchedule, 1).last_run_at is None


def test_rechaza_restaurar_copia_automatica_alterada(meal_database, tmp_path, monkeypatch):
    """Rechaza una copia programada modificada antes de llamar al restaurador."""
    import asyncio
    import app.backups as backups
    from app.models import BackupSchedule

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path)
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "imagenes")
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    monkeypatch.setattr(backups, "create_database_dump", lambda destino: destino.write_bytes(b"datos"))
    with meal_database() as db:
        db.add(BackupSchedule(id=1, frequency="daily", maximum=2))
        db.commit()
    asyncio.run(backups.run_scheduled_backup(session_factory=meal_database))
    archivo = next(tmp_path.glob("comemos-backup-*.zip"))
    datos = archivo.read_bytes()
    archivo.write_bytes(datos[:40] + bytes([datos[40] ^ 1]) + datos[41:])
    llamadas = []
    monkeypatch.setattr(backups, "restore_backup_contents", lambda fuente: llamadas.append(fuente))
    cookies = authenticate(meal_database)
    respuesta = api_post(f"/api/v1/backups/{archivo.name}/restore", payload={}, cookies=cookies, csrf_token=cookies["csrf_token"])
    assert respuesta.status_code == 400
    assert not llamadas


def test_automatic_backup_runs_using_saved_schedule(meal_database, monkeypatch):
    import asyncio
    import app.backups as backups
    from app.models import BackupSchedule

    with meal_database() as db:
        db.add(BackupSchedule(id=1, frequency="daily", maximum=3))
        db.commit()
    created = []
    monkeypatch.setattr(backups, "create_backup_archive", lambda: created.append(True))

    asyncio.run(backups.run_scheduled_backup(session_factory=meal_database))

    assert created == [True]
    with meal_database() as db:
        schedule = db.get(BackupSchedule, 1)
        assert schedule.last_run_at is not None


def test_backup_retention_removes_oldest_when_limit_is_reached(meal_database, tmp_path, monkeypatch):
    import asyncio
    from datetime import datetime, timezone
    import app.backups as backups
    from app.models import BackupSchedule

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path / "backups")
    backups.BACKUP_ROOT.mkdir()
    for filename in ("backup-20261110T020000Z.zip", "backup-20261111T020000Z.zip"):
        (backups.BACKUP_ROOT / filename).write_bytes(b"old")
    with meal_database() as db:
        db.add(BackupSchedule(id=1, frequency="daily", maximum=2))
        db.commit()
    monkeypatch.setattr(backups, "create_backup_archive", lambda: (backups.BACKUP_ROOT / "backup-20261112T020000Z.zip").write_bytes(b"new"))

    asyncio.run(backups.run_scheduled_backup(now=datetime(2026, 11, 12, 2, tzinfo=timezone.utc), session_factory=meal_database))

    assert sorted(path.name for path in backups.BACKUP_ROOT.glob("backup-*.zip")) == ["backup-20261111T020000Z.zip", "backup-20261112T020000Z.zip"]


def test_retencion_conserva_el_maximo_tras_copia_automatica_firmada(meal_database, tmp_path, monkeypatch):
    """Aplica la retención solo después de generar la copia autenticada."""
    import asyncio
    import app.backups as backups
    from app.models import BackupSchedule

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path)
    monkeypatch.setattr(backups, "DATA_ROOT", tmp_path / "imagenes")
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    monkeypatch.setattr(backups, "create_database_dump", lambda destino: destino.write_bytes(b"datos"))
    for nombre in ("backup-20200101T000000Z.zip", "backup-20200102T000000Z.zip"):
        (tmp_path / nombre).write_bytes(b"anterior")
    with meal_database() as db:
        db.add(BackupSchedule(id=1, frequency="daily", maximum=2))
        db.commit()
    asyncio.run(backups.run_scheduled_backup(session_factory=meal_database))
    nombres = sorted(archivo.name for archivo in tmp_path.glob("*.zip"))
    assert len(nombres) == 2
    assert nombres[0] == "backup-20200102T000000Z.zip"
    assert api_esperada_copia_firmada(tmp_path / nombres[1])


def api_esperada_copia_firmada(ruta):
    """Comprueba de forma independiente la firma del archivo generado."""
    import hashlib
    import hmac
    datos = ruta.read_bytes()
    return datos[-50:-32] == b"COMEMOS-BACKUP-V1:" and hmac.compare_digest(datos[-32:], hmac.digest(bytes.fromhex("11" * 32), datos[:-50], hashlib.sha256))


def test_consultar_automatizacion_requiere_sesion(meal_database):
    """Protege también la lectura de configuración global."""
    assert api_get("/api/v1/backups/schedule").status_code == 401


def test_consultar_automatizacion_ausente_y_guardada(meal_database):
    """Distingue la ausencia de programación y devuelve los valores persistidos."""
    cookies = authenticate(meal_database)
    response = api_get("/api/v1/backups/schedule", cookies=cookies)
    assert response.json() == {"enabled": False, "frequency": None, "maximum": None}
    api_post("/api/v1/backups/schedule", payload={"frequency": "weekly", "maximum": 5}, cookies=cookies, csrf_token=cookies["csrf_token"])
    assert api_get("/api/v1/backups/schedule", cookies=cookies).json() == {"enabled": True, "frequency": "weekly", "maximum": 5}


def test_subir_copia_valida_y_rechaza_duplicados(meal_database, tmp_path, monkeypatch):
    """Admite ZIP sin restaurar y nunca reemplaza una copia existente."""
    import asyncio
    import io
    import zipfile
    from httpx import ASGITransport, AsyncClient
    import app.backups as backups
    from app.main import app

    monkeypatch.setattr(backups, "BACKUP_ROOT", tmp_path)
    monkeypatch.setenv("BACKUP_SIGNING_KEY", "11" * 32)
    cookies = authenticate(meal_database)
    contenido = io.BytesIO()
    with zipfile.ZipFile(contenido, "w") as archivo:
        archivo.writestr("database.sql", "SELECT 1;")
    import hashlib
    import hmac
    datos = contenido.getvalue()
    datos += b"COMEMOS-BACKUP-V1:" + hmac.digest(bytes.fromhex("11" * 32), datos, hashlib.sha256)

    async def enviar(datos, nombre="backup-20261117T100000Z.zip", sesion=True):
        """Envía bytes directamente sin acceder a datos reales."""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver", cookies=cookies if sesion else None) as cliente:
            return await cliente.post("/api/v1/backups/upload", params={"filename": nombre}, content=datos, headers={"Origin": "http://localhost:5173", "X-CSRF-Token": cookies["csrf_token"]})

    assert asyncio.run(enviar(contenido.getvalue(), sesion=False)).status_code == 401
    assert asyncio.run(enviar(b"invalido")).status_code == 400
    assert asyncio.run(enviar(contenido.getvalue(), "../backup.zip")).status_code == 400
    assert asyncio.run(enviar(datos)).status_code == 201
    assert asyncio.run(enviar(datos)).status_code == 409
    assert (tmp_path / "backup-20261117T100000Z.zip").read_bytes() == datos
