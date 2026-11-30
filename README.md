# Comemos en casa — base local

Esta rama contiene React/TypeScript, FastAPI y PostgreSQL. El código incluye flujos de cuenta, gestión de usuarios, recuperación y planificación semanal/mensual de comidas con etiquetas predeterminadas. En HU-002, T1–T10 están verificadas localmente: 22 escenarios de navegador contra FastAPI/Vite y SQLite temporal, además de registro bootstrap, login explícito y logout en una sesión limpia sin usuarios/sesiones sembrados. Esto no sustituye la evidencia PostgreSQL aislada de T9 ni prueba la URL publicada. `make test` pasó fuera de sandbox autorizado: 61 pruebas backend y 15 frontend. Consulta el [plan de arquitectura](docs/planes/arquitectura-base.md), [estado de HU-001](odd/tasks/hu-001-gestion-de-usuarios.md) y [evidencia de HU-002](odd/tasks/hu-002-planificacion-de-comidas.md#evidencia-de-t10-y-cobertura-de-escenarios).

## Arranque local

Requisitos: Docker con Compose. Elegí una contraseña y una clave HMAC propias para la base local; no las guardes en Git. Configuración de ejemplo (los valores de marcador no son credenciales):

```sh
export POSTGRES_PASSWORD='<elegí-una-contraseña-local>'
export AUTH_RATE_LIMIT_HMAC_KEY="$(openssl rand -hex 32)"
export APP_PUBLIC_URL='https://gonzalodeniz.com/comemos'
make up
make mailhog-up
make alembic-upgrade
```

La interfaz local empaquetada está en <http://localhost:5173/comemos/> (solo loopback); para desarrollo con recarga rápida ejecuta `cd frontend && npm run dev`. La API y PostgreSQL no se publican al host. El proxy público solo atenderá <https://gonzalodeniz.com/comemos/> después de obtener y activar el certificado TLS. El backend ofrece `/health` (proceso vivo) y `/ready` (conexión a PostgreSQL; HTTP 503 si no está disponible) dentro de la red Docker. Compose conserva PostgreSQL en el volumen `postgres_data`. Las migraciones `0002_user_auth`, `0003_login_attempt_events` y `0004_password_reset_rate_scopes` incluyen persistencia para cuentas, sesiones, recuperación y límites de acceso. `AUTH_RATE_LIMIT_HMAC_KEY` debe ser una clave hexadecimal aleatoria de 32 bytes; consérvala entre reinicios y compártela entre instancias del mismo entorno. `APP_PUBLIC_URL` es obligatorio y debe apuntar a la ruta pública de interfaz. MailHog captura los correos de desarrollo en <http://127.0.0.1:8025>; abre la interfaz de usuario y revisa el buzón después de generar un correo de recuperación. SMTP (1025) solo está disponible dentro de la red Docker compartida `comemos-dev`, y MailHog solo se publica en loopback. El almacenamiento es en memoria y desaparece al reiniciar/eliminar MailHog. Es una herramienta exclusivamente de desarrollo; no la uses para producción ni conectes datos reales. `make mailhog-down` detiene y elimina únicamente MailHog (sin borrar el volumen PostgreSQL). Opcionalmente, `POSTGRES_USER` y `POSTGRES_DB` modifican usuario y nombre de base.

Compose usa PostgreSQL 16. Para reutilizar un volumen con una base heredada incompatible, consulta el [procedimiento seguro de separación](docs/manual/administracion.md#volúmenes-existentes-y-bases-heredadas); no borres datos ni apliques migraciones a un esquema ajeno.

### Autenticación de copias

Configura `BACKUP_SIGNING_KEY` en `.env` con una clave aleatoria de al menos 32 bytes expresados en hexadecimal (por ejemplo, genera una vez el valor con `openssl rand -hex 32`). Protege el fichero y conserva la misma clave en un lugar seguro separado del servidor y de las copias: perderla impide verificar y restaurar las copias firmadas. Para recuperar en otra instalación, configura previamente la misma clave. No la publiques ni la incluyas en las copias.

Sin una clave válida no se crean copias manuales ni automáticas. Si falla la firma automática, no se publica la nueva copia ni se eliminan las anteriores. La aplicación rechaza antes de restaurar cualquier copia sin firma, alterada o firmada con otra clave; esto incluye copias antiguas sin firma. La firma prueba la integridad y la procedencia respecto a la clave, pero no cifra los datos ni garantiza que la instalación de origen no estuviera comprometida.

Las copias automáticas creadas antes de esta versión no están firmadas y no se pueden restaurar desde la aplicación. Antes de actualizar, conserva un procedimiento de recuperación aislado para ellas. No firmes automáticamente copias antiguas de procedencia no verificada.

Para crear o restaurar copias sin la web, incluidos respaldos antiguos sin firma mediante una opción explícita, consulta los [scripts y sus precauciones](docs/manual/administracion.md#scripts-de-copia-y-restauración-cuando-la-web-no-está-disponible).

La API usa `/api/v1`. Autenticación: `GET /auth/bootstrap`, `POST /auth/register-initial`, `POST /auth/login`, `GET /auth/session`, `POST /auth/logout` y `POST /users` (creación privada). HU-002 añade `GET /food-labels`, `GET /meal-planning`, `POST /meal-planning/preview` y `POST /meal-planning/operations`. Las escrituras requieren un `Origin` permitido; los POST de planificación requieren además el token CSRF de la sesión. El registro inicial no inicia sesión automáticamente. Consulta los manuales para detalles y el estado HU-002 para las limitaciones de verificación actuales.

La última vista principal se guarda por usuario con `PUT /auth/last-view` (requiere sesión y CSRF) y se recupera mediante `GET /auth/session`, también desde otro dispositivo. Si no existe o ya no es válida, se abre Planificación. Requiere aplicar la migración `0021_user_last_view`.

### Recordatorios móviles

Aplica la migración `0025_notification_preferences`. Cada cuenta puede elegir correo y notificaciones móviles en su perfil; las cuentas existentes conservan el correo activado. Para activar push, configura en el entorno de Compose `PUSH_PUBLIC_KEY`, `PUSH_PRIVATE_KEY` y `PUSH_CONTACT` (por ejemplo, `mailto:administrador@example.org`). Conserva la pareja de claves entre reinicios y mantenla privada; no la subas al repositorio. Si falta configuración, no se podrán activar notificaciones móviles. El correo de recuperación de contraseña no depende de estas preferencias.

Con las dependencias del backend instaladas, puedes generar una pareja VAPID local con el siguiente comando; sus resultados incluyen un secreto, así que no compartas la salida:

```sh
.venv/bin/python -c 'from cryptography.hazmat.primitives.asymmetric import ec; from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat; from base64 import urlsafe_b64encode as b; k=ec.generate_private_key(ec.SECP256R1()); enc=lambda x:b(x).rstrip(b"=").decode(); print("PUSH_PRIVATE_KEY="+enc(k.private_numbers().private_value.to_bytes(32,"big"))); print("PUSH_PUBLIC_KEY="+enc(k.public_key().public_bytes(Encoding.X962,PublicFormat.UncompressedPoint)))'
```

Las notificaciones requieren un contexto seguro y permiso del navegador. En iPhone, usa la aplicación instalada en la pantalla de inicio. Activa cada dispositivo desde el perfil. El servidor debe poder llegar a los servicios push de los navegadores compatibles. La entrega puede fallar si el navegador revoca el permiso o el dispositivo pierde su suscripción.

El catálogo permite renombrar categorías y exige nombres únicos sin distinguir mayúsculas ni espacios en los extremos, como para los productos. Aplica la migración `0022_category_name_unique` antes de usar esta versión. Si ya hay categorías con nombres coincidentes, la migración se detiene para que se revisen y corrijan los duplicados sin perder productos.

## Pruebas

Para probar la integración, usá un **proyecto Compose aislado** sobre una base nueva; no ejecutes estas comprobaciones contra datos que quieras conservar. Si ya tenés otra instancia ocupando los puertos 80, 443 o 5173, detenela primero o usa otro host/proyecto aislado. Desde la raíz:

```sh
PROJECT="cec-foundation-test-$$"
export AUTH_RATE_LIMIT_HMAC_KEY="$(openssl rand -hex 32)"
export APP_PUBLIC_URL='https://gonzalodeniz.com/comemos'
docker compose -p "$PROJECT" up -d --build --wait
docker compose -p "$PROJECT" exec -T backend python -m alembic upgrade head
docker compose -p "$PROJECT" exec -T -e RUN_DB_INTEGRATION=1 backend python -m pytest -q
docker compose -p "$PROJECT" stop
docker compose -p "$PROJECT" up -d --wait
docker compose -p "$PROJECT" exec -T backend python -m alembic current
docker compose -p "$PROJECT" exec -T -e RUN_DB_INTEGRATION=1 backend python -m pytest -q tests/test_database_integration.py
```

La prueba de integración debe pasar después de migrar y nuevamente tras el reinicio: la versión persiste. Para detener el proyecto de prueba sin borrar sus datos, ejecutá `docker compose -p "$PROJECT" down` (sin `-v`). El nombre del proyecto y el volumen quedan separados del entorno habitual.

Si ya instalaste dependencias locales, las pruebas aisladas de la API se ejecutan con `cd backend && python -m pytest -q` y las del frontend con `cd frontend && npm test && npm run build`. La prueba de integración se omite en la suite local salvo que establezcas `RUN_DB_INTEGRATION=1` con una base aislada. Consultá también [backend/README.md](backend/README.md) y [frontend/README.md](frontend/README.md).

## Publicación HTTPS

El procedimiento inicial, prerrequisitos HTTP-01, activación TLS y renovación están en [administración](docs/manual/administracion.md#proxy-público-y-https). No se afirma disponibilidad pública hasta validar DNS, emisión y respuesta HTTPS.

### Edición de cantidades en la lista de la compra

Al añadir un producto o seleccionar uno pendiente se puede elegir una cantidad y unidad o escribir una descripción libre. Las entradas con texto libre se mantienen separadas y no se suman a otras entradas. Una cantidad numérica editada no puede coincidir con otra entrada pendiente del mismo producto y unidad; primero hay que modificar o eliminar la otra entrada. Tras actualizar la aplicación, aplica las migraciones de Alembic antes de utilizar esta función. La reversión de la migración `0015_shopping_quantity_text` elimina las descripciones libres guardadas.
