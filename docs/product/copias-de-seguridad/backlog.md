# Backlog: copias de seguridad y restauración

El contexto, el alcance y las decisiones de producto están en [contexto.md](contexto.md).

Estados: `Pendiente`, `En curso`, `Hecha`.

## HIT-002 — Copias de seguridad y restauración

- **HU-010 · Hecha:** Como usuario, quiero crear desde una nueva vista una copia de la base de datos y las imágenes, para conservar su estado. [Criterios y validación](../../historias-usuarios/HIT-002-copias-de-seguridad/HU-010-crear-copia-de-seguridad.md).
- **HU-011 · Pendiente:** Como usuario, quiero descargar una copia de seguridad en mi equipo, para conservarla fuera del servidor.
- **HU-012 · Hecha:** Como usuario, quiero restaurar la base de datos y las imágenes desde una copia de seguridad, para recuperar un estado anterior. [Criterios y validación](../../historias-usuarios/HIT-002-copias-de-seguridad/HU-012-restaurar-copia-de-seguridad.md).
- **HU-013 · Hecha:** Como usuario, quiero automatizar las copias en el servidor indicando su frecuencia y el máximo de copias almacenadas, para mantener respaldos periódicos con retención limitada. [Criterios y validación](../../historias-usuarios/HIT-002-copias-de-seguridad/HU-013-automatizar-copias.md).
- **HU-022 · Hecha:** Como usuario, quiero crear y restaurar una copia manual autenticada, para recuperar mis datos sin aceptar copias alteradas o de origen no confiable. [Criterios y validación](../../historias-usuarios/HIT-002-copias-de-seguridad/HU-022-copia-manual-autenticada.md).
- **HU-023 · Hecha:** Como usuario, quiero que mis copias automáticas también estén autenticadas, para recuperarlas con la misma protección. Requiere: HU-022. [Criterios y validación](../../historias-usuarios/HIT-002-copias-de-seguridad/HU-023-copia-automatica-autenticada.md).
- **HU-024 · Hecha:** Como responsable de la instalación, quiero crear y restaurar copias mediante scripts del sistema cuando la web no esté disponible, para proteger y recuperar los datos sin depender de ella. [Criterios y validación](../../historias-usuarios/HIT-002-copias-de-seguridad/HU-024-copias-mediante-scripts.md).
- **HU-025 · Hecha:** Como usuario, quiero que todas las copias lleven el prefijo `comemos` en su nombre, para identificarlas fácilmente. [Criterios y validación](../../historias-usuarios/HIT-002-copias-de-seguridad/HU-025-prefijo-copias.md).
