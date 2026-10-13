# ADR-0014 · LangGraph para el agente

- **Fecha:** 2026-10-12
- **Estado:** Aceptada

## Contexto

El agente necesita: loop de function calling, tres modos con tools distintas, pausas HITL en varios puntos (plan, replanificación, observaciones y tips), y retomar una ejecución pausada horas o días después, incluso tras reiniciar el servidor.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| Loop propio (patrón de la clase 9) | Control total, sin dependencias | Pausar, persistir y retomar el estado hay que construirlo a mano |
| **LangGraph** | `interrupt` + checkpointer resuelven pausa y retoma de fábrica; checkpointer oficial para Postgres; el grafo hace explícito el flujo (útil para el diagrama de la entrega); trazas por nodo | Dependencia y curva de aprendizaje; abstracción sobre el loop |

## Decisión

LangGraph para el agente, con:

- un grafo con nodos de LLM, ejecución de tools y validación;
- `interrupt` en `propose_plan` y `propose_entries`, retomado con `Command(resume=decisión)` desde `POST /.../decision`;
- checkpointer de Postgres (`langgraph-checkpoint-postgres`) en la misma base, con `thread_id` = viaje + modo;
- LLM vía OpenRouter con el cliente compatible con OpenAI.

## Consecuencias

- El estado y la memoria de ejecución (requisito 3) y el HITL (requisito 4) se apoyan en mecanismos estándar, fáciles de explicar en la defensa.
- Las tools siguen siendo funciones Python con Pydantic: no dependen de LangGraph y se testean solas.
- El checkpointer crea sus propias tablas en Postgres.
- Hay que fijar versiones de `langgraph` y del checkpointer: la API evoluciona rápido.
