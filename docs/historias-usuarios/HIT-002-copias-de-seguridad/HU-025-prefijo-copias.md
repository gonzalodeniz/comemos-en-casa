# HU-025 — Identificar las copias por su nombre

**Estado:** Implementada y validada localmente.

## Historia

Como usuario, quiero que todas las copias nuevas lleven el prefijo `comemos` en su nombre, para identificarlas fácilmente.

## Criterios de aceptación

- [x] Dada una copia nueva, cuando se crea manualmente, automáticamente o mediante scripts, entonces su nombre comienza por `comemos-backup-`, tanto si está firmada como si no.
- [x] Dadas copias con el nombre anterior o el nuevo, cuando el usuario las gestiona, entonces puede seguir listándolas, descargándolas, subiéndolas, eliminándolas y restaurándolas según las reglas de firma existentes.
- [x] Dadas copias con ambos formatos de nombre, cuando se muestran o se aplica la retención automática, entonces se respeta su orden cronológico.

## Decisiones y límites

- Las copias existentes conservan su nombre; el formato anterior sigue siendo compatible.
- La compatibilidad de nombres no cambia las reglas de autenticación: la web sigue rechazando copias sin firma.
- Si dos copias tienen exactamente la misma fecha y hora, se aplica un desempate determinista por nombre.

## Validación

- Pruebas de API, servicio, scripts y vista para ambos formatos y la retención mixta.
- Pruebas de restauración con PostgreSQL aislado para copias manuales, automáticas y mediante scripts.
