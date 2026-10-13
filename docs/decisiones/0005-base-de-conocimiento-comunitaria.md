# ADR-0005 · Base de conocimiento comunitaria con observaciones

- **Fecha:** 2026-10-12
- **Estado:** Aceptada, refinada por [ADR-0015](0015-modelo-de-datos-de-la-comunidad.md) · Confirmado el 2026-10-12: la base es **compartida entre todos los usuarios**

## Contexto

Los datos públicos (OSM) dicen qué existe, pero no su estado actual: si la estación tiene nafta hoy, si el ripio está feo, si el hostel tiene cochera. Se quiere que el agente "aprenda" del feedback de los usuarios.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| Solo datos públicos | Simple | Pierde lo que hace distinto al proyecto |
| Hechos editables (wiki: el último reporte pisa al anterior) | Simple de consultar | Un reporte falso o viejo gana; se pierde historia |
| **Observaciones acumuladas con consenso y vencimiento** | Robusto ante datos falsos y viejos; conserva historia | Hay que definir confianza y vidas útiles |
| Reentrenar o hacer fine-tuning del modelo | — | Caro, lento, innecesario: el conocimiento es fáctico y cambia |

## Decisión

Se guardan **observaciones** (nunca se pisan) con tipo, ubicación, fecha y autor. Al planificar se calculan las vigentes con una confianza basada en consenso entre autores, recencia y vida útil por tipo. Las observaciones entran por la bitácora del viaje y los reportes en vivo y requieren confirmación del usuario (HITL). El texto de los usuarios se trata como dato no confiable.

## Consecuencias

- La memoria deja de ser un requisito a cumplir y pasa a ser el diferencial del proyecto.
- Habilita el experimento "con vs. sin comunidad" en la evaluación.
- Requiere seed inicial para que la demo arranque con conocimiento.
- Las observaciones se recuperan por cercanía geográfica (PostGIS), no por RAG. El conocimiento en texto libre (tips) sí usa RAG: ver [ADR-0012](0012-embeddings-para-tips.md).
