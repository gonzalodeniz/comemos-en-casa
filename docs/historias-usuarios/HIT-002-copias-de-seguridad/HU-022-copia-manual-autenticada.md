# HU-022 — Copia manual autenticada

**Estado:** Implementada; validación local completada.

## Historia

Como usuario, quiero crear y restaurar una copia manual autenticada, para recuperar mis datos sin aceptar copias alteradas o de origen no confiable.

## Criterios de aceptación

- [x] Dado un usuario con sesión activa, cuando crea una copia manual, entonces la copia autenticada de la base de datos y las imágenes aparece en la lista.
- [x] Dada una copia manual válida de la instalación, cuando el usuario confirma su restauración, entonces recupera la base de datos y las imágenes y recibe una confirmación, tanto si la copia seguía en el servidor como si la volvió a subir.
- [x] Dada una copia alterada, sin firma o cuyo origen no se puede autenticar, cuando el usuario intenta subirla o restaurarla si ya estaba almacenada, entonces se rechaza con un mensaje claro y sin modificar la base de datos ni las imágenes.

## Decisiones y alcance

- La clave de firma se configura en `.env`, fuera de las copias, y debe conservarse de forma segura para la recuperación en otra instalación. Véase el [procedimiento](../../../README.md#autenticación-de-copias).
- La restauración comprueba una copia temporal privada y usa esos mismos bytes; una firma válida no garantiza que el origen no esté comprometido.
- Las copias automáticas firmadas corresponden a HU-023; los scripts a HU-024 y el prefijo a HU-025. Las copias antiguas sin firma se rechazan.

## Validación

- Pruebas de la API para la creación firmada y el rechazo de subidas y restauraciones no autenticadas.
- Prueba de integración en PostgreSQL nuevo y aislado: recuperación de datos e imágenes desde una copia almacenada y tras descargarla y subirla de nuevo.
- Pruebas de la vista y compilación de producción del frontend.
