# ADR-0011 · Alcance v1 ampliado

- **Fecha:** 2026-10-12
- **Estado:** Aceptada

## Contexto

El master plan inicial separaba un v1 (lo que se entrega el 8/11) de un v2 (si sobra tiempo). Al revisarlo se decidió que todo lo de v2 entra en la entrega, y que la exportación del plan no hace falta todavía.

## Decisión

**Entran a v1** (antes v2):

| Funcionalidad | Spec |
|---|---|
| Mapa de reportes de la comunidad | [F-08](../funcionalidades/F-08-mapa-comunidad.md) |
| Tips con búsqueda semántica (RAG) | [F-09](../funcionalidades/F-09-tips-rag.md) |
| Reportes en vivo durante el viaje | [F-10](../funcionalidades/F-10-reportes-en-vivo.md) |
| Replanificación durante el viaje | [F-11](../funcionalidades/F-11-replanificacion.md) |
| Viajes en grupo | [F-12](../funcionalidades/F-12-viajes-en-grupo.md) |
| Compartir un viaje por link | [F-13](../funcionalidades/F-13-compartir-por-link.md) |

**Se posterga:** la exportación del plan (GPX + resumen, [F-05](../funcionalidades/F-05-exportacion.md)). La spec se conserva.

**Se redefine:** el feedback del viaje pasa de "debrief al final" a una **bitácora** con dos modalidades: entrada por día o relato completo al final ([F-06](../funcionalidades/F-06-comunidad-debrief.md)).

## Consecuencias

- Pasan de 7 a 12 funcionalidades activas en 4 semanas, trabajando solo. El cronograma del master plan se reorganizó y la semana 4 queda muy cargada.
- El **modelo de datos se diseña completo desde la semana 1** (miembros, versiones del plan, links, bitácora, tips) para no migrar lo ya construido.
- Aparecen un tercer modo del agente (`on_trip`) y un tercer punto de HITL (aprobar cada replanificación).
- Se usa RAG de forma justificada (tips), lo que permite aplicar las clases 5 a 8 y sumar métricas de recuperación a la evaluación.
- Riesgo aceptado: si al cierre de la semana 3 hay atraso, se revisa el alcance de F-12 antes de tocar evaluación o documentación (30% de la nota).
