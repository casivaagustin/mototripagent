# F-09 · Tips de la comunidad con búsqueda semántica (RAG)

**Estado:** ✔️ Implementada · **Casos de uso:** UC-03, UC-06 · **Decisión:** [ADR-0012](../decisiones/0012-embeddings-para-tips.md)

## Objetivo

Capturar el conocimiento "blando" que no entra en una observación estructurada ("en la meseta el viento afloja antes de las 10", "llevá bidón desde Perito Moreno", "en Bajo Caracoles cobran solo efectivo") y usarlo al planificar.

## Diferencia con las observaciones (F-06)

| | Observación | Tip |
|---|---|---|
| Forma | Estructurada (tipo, lugar, campos) | Texto libre |
| Ubicación | Siempre un punto | Opcional (puede ser una zona o una ruta) |
| Vida útil | Días o meses | Larga (meses o sin vencimiento) |
| Recuperación | Geográfica (PostGIS) | **Semántica (embeddings, pgvector)** + filtro geográfico si tiene ubicación |

## Cómo entran

- En la **bitácora** (F-06), el agente distingue hechos (→ observación) de consejos (→ tip) y propone ambos para confirmar (HITL).
- En los **reportes en vivo** (F-10).

## Cómo se usan

Tool `search_tips(consulta, ruta?)`: busca los tips más relevantes por similitud semántica, filtrando por cercanía a la ruta cuando el tip tiene ubicación. El agente la usa al planificar cada etapa y cita el tip en el plan ("Según 2 moteros: …").

Es la parte del proyecto que usa **RAG** (clases 5 a 8): chunking no hace falta (los tips son cortos), embeddings, búsqueda vectorial, filtros por metadata, y la validación de que el agente no afirme más de lo que dice el tip.

## Reglas

- Tips con contenido no confiable: se pasan al LLM delimitados como dato (igual que F-06).
- No se guardan tips que sean solo opinión sin contenido útil ("hermoso paisaje").
- Tips casi duplicados (similitud muy alta) se agrupan y suman consenso en vez de repetirse.

## Criterios de aceptación

- [ ] Del relato "en la meseta salí temprano porque a la tarde el viento es terrible", la bitácora propone un tip.
- [ ] Planificando un viaje por la meseta, `search_tips` devuelve ese tip.
- [ ] Un tip de otra región no aparece al planificar una ruta que no pasa por ahí.
- [ ] Métricas de recuperación sobre un set de consultas de referencia (ver [06 · Evaluación](../06-evaluacion.md)).

## Preguntas abiertas

- ❓ Umbral de similitud para agrupar tips duplicados.
