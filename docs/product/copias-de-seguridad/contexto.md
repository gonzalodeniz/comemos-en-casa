# Copias de seguridad y restauración

## Contexto

Nueva vista para que los usuarios puedan proteger y recuperar la base de datos y las imágenes de la aplicación.

## Alcance confirmado

- Crear manualmente copias de seguridad de la base de datos y las imágenes desde una nueva vista.
- Descargar las copias en el equipo local del usuario.
- Restaurar la base de datos y las imágenes desde una copia de seguridad.
- Automatizar las copias de seguridad en el servidor.
- Permitir al usuario indicar la frecuencia de las copias automatizadas y el número máximo de copias almacenadas.
- Autenticar las copias manuales y automáticas para rechazar, antes de restaurarlas, las alteradas o de origen no confiable.
- Crear y restaurar copias mediante scripts del sistema cuando la web no esté disponible.
- Añadir el prefijo `comemos` al nombre de todas las copias, también las creadas mediante scripts.

## Decisiones de producto

- Todos los usuarios podrán crear, descargar y restaurar copias, así como configurar su automatización; no se limita esta funcionalidad a administradores.
- Las copias firmadas mantienen el modelo de permisos actual, sin añadir roles, multiorganización, funcionamiento sin conexión ni idiomas.
- Los scripts firman por defecto y requieren una opción explícita para crear o restaurar copias sin firma; la excepción no modifica la política de la web.
- Las nuevas copias usan el prefijo `comemos-backup-`; las existentes conservan su nombre anterior y sus reglas de autenticación.

## Stack

Se utilizará el stack actual del proyecto, sin introducir decisiones técnicas adicionales en esta definición de producto.

## Backlog

El [backlog](backlog.md) recoge el hito HIT-002 y sus historias. Esta documentación no incluye criterios de aceptación ni autoriza la implementación.
