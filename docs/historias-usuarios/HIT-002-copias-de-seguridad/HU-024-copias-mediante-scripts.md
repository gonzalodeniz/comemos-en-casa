# HU-024 — Copias y restauración mediante scripts

**Estado:** Implementada y validada; procedimiento aprobado por el usuario.

## Historia

Como responsable de la instalación, quiero crear y restaurar copias mediante scripts cuando la web no esté disponible, para proteger y recuperar los datos sin depender de ella.

## Criterios de aceptación

- [x] Dado que la web no está disponible, cuando ejecuto el script de copia, entonces obtengo una copia de la base de datos y las imágenes: firmada por defecto o sin firma si indico expresamente esa opción.
- [x] Dada una copia firmada válida, cuando ejecuto el script de restauración, entonces recupero la base de datos y las imágenes. Sin la opción de copia sin firma, se rechazan las copias que no puedan autenticarse.
- [x] Dada una copia sin firma, cuando indico expresamente esa condición al restaurarla, entonces puedo recuperar sus datos e imágenes sin depender de la web.

## Decisiones y límites

- La opción `--sin-firma` es explícita y solo afecta a los scripts. Una copia sin firma no acredita su procedencia ni integridad.
- La web sigue rechazando las copias sin firma. El prefijo de los nombres corresponde a HU-025.
- El bloqueo del backend no coordina otros procesos; el responsable debe garantizar una ventana sin escritores.
- Los scripts cubren la base de datos y las imágenes de comidas, productos y recetas, no el resto de archivos de `data/`.

## Validación

- Pruebas de línea de comandos: modos con y sin firma, clave ausente, errores, rechazo por defecto y protección de la API.
- Prueba con PostgreSQL aislado para recuperar la base de datos y las imágenes en ambos modos.
- Comandos Compose probados con backend web detenido y servicios y datos desechables.
- El usuario aprobó el [procedimiento y sus advertencias](../../manual/administracion.md#scripts-de-copia-y-restauración-cuando-la-web-no-está-disponible).
