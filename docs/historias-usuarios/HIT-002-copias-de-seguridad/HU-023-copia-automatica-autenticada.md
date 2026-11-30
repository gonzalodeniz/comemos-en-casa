# HU-023 — Copias automáticas autenticadas

**Estado:** Implementada; validación local completada.

## Historia

Como usuario, quiero que mis copias automáticas también estén autenticadas, para recuperarlas con la misma protección.

## Criterios de aceptación

- [x] Dada una automatización configurada, cuando llega el momento de ejecutarla, entonces se crea una copia autenticada de la base de datos y las imágenes.
- [x] Dada una copia automática válida, cuando el usuario confirma su restauración, entonces recupera los datos y las imágenes; si la copia está alterada o no es de origen confiable, se rechaza sin restaurarla.
- [x] Dado el máximo de copias configurado, cuando se crea una nueva copia automática, entonces se mantiene el límite de retención establecido.

## Decisión de producto

- Si falla la firma, no se publica la copia ni se eliminan copias anteriores.
- Las copias antiguas sin firma siguen fuera de alcance y se rechazan. Los scripts corresponden a HU-024 y el prefijo a HU-025.

## Validación

- Pruebas del servicio y la API para firma, retención, fallo de firma y rechazo de copias alteradas.
- Restauración de datos e imágenes probada en un PostgreSQL nuevo y aislado.
