# 02 · El curso aplicado

Qué tomamos de cada clase y cómo lo usamos. Las clases 1 a 9 ya se cursaron (los notebooks están en el repo `itba-curso-agentes`); las 10 a 16 se completan a medida que avanza la cursada.

| Clase | Tema | Qué usamos en MotoTripAgent | Cómo |
|---|---|---|---|
| **C1** | Fundamentos de IA generativa y tokenomics | Medición de tokens y costo por corrida | Cada corrida del agente registra tokens de entrada/salida y costo estimado (OpenRouter devuelve el uso). Es una métrica de la evaluación |
| **C2** | Prompting y structured outputs | Salidas estructuradas validadas | El plan, cada etapa, cada veredicto y cada observación son modelos Pydantic. Validar inputs antes de llamar al modelo, reglas de negocio después, retry limitado y fallback seguro |
| **C3** | Python profesional para LLMs y APIs | Base del backend | Configuración por `.env`, errores con semántica, contrato común de providers, async con concurrencia controlada, timeouts y reintentos con backoff hacia las APIs externas, streaming de la respuesta al frontend |
| **C4** | Modelos locales y capacidades para agentes | Benchmark de modelos | No usamos modelos locales (ver [ADR-0003](decisiones/0003-llm-via-openrouter.md)), pero sí la idea de benchmark orientado a agentes: comparar modelos de OpenRouter sobre el dataset de evaluación |
| **C5** | Embeddings y chunking | Tips de la comunidad ([F-09](funcionalidades/F-09-tips-rag.md)) | Embeddings de los tips con un modelo multilingüe (el mismo tipo que en la clase), guardados en pgvector. Sin chunking: los tips son cortos |
| **C6** | Retrieval y evaluación | Métricas y golden dataset | Golden set de consultas → tips esperados, con las métricas de retrieval de la clase (recall@k, MRR). Payload filters → filtro geográfico en PostGIS. Actualización y borrado seguro de tips duplicados |
| **C7** | RAG end-to-end | Validación de evidencia y contenido no confiable | Auditoría de "fuente existente ≠ afirmación sustentada": cada alerta del plan está respaldada por una tool y cada tip citado dice lo que el agente afirma. Lo que escriben los usuarios se trata como dato, no como instrucción (prompt injection) |
| **C8** | RAG avanzado y transición a tools | Router / selección de capacidades | La idea de "una fachada, varias estrategias" para las fuentes de estaciones (OSM + dataset oficial) |
| **C9** | Tools, function calling y agent loop | **Núcleo del agente** | Contratos de tools, function calling, agent loop con presupuesto de pasos, políticas de qué tool puede usar cada modo (planificación, bitácora, en viaje) |
| **C10** | Skills y estado _(próxima)_ | Skills de planificación y bitácora; estado del agente | ⏳ Completar después de la clase |
| **C11** | Memoria y Human-in-the-Loop _(próxima)_ | Checkpoints, pausa y retoma; memoria entre sesiones | LangGraph ([ADR-0014](decisiones/0014-langgraph.md)): `interrupt` para el HITL y checkpointer de Postgres para pausar y retomar. ⏳ Completar con lo visto en la clase |
| **C12** | Sistemas multiagente | No aplica | Elegimos agente único ([ADR-0002](decisiones/0002-agente-unico.md)). Usar lo aprendido para justificar por qué no |
| **C13** | Integraciones externas / MCP | APIs externas | ⏳ Completar después de la clase. Evaluar si conviene exponer alguna tool vía MCP |
| **C14** | Interfaz y despliegue | Web app y Docker | ⏳ Completar después de la clase |
| **C15** | Evaluación de agentes | Dataset, métricas, trazabilidad | ⏳ Completar después de la clase. Métricas sugeridas por la consigna: task success, tool selection, pasos, latencia, costo, errores |
| **C16** | Cierre y defensa | Demo y defensa | — |

## Qué reutilizamos del proyecto del curso (`ai_agent_project/`)

- **Patrones**, no código copiado tal cual: contrato de provider (C3), retry/backoff (C3), schemas Pydantic (C2), contrato de tools y agent loop (C9), formato de reporte de evaluación (`artifacts/classNN_report.json`).
- El caso de estudio del curso (agente de emails) **no** se reutiliza: el dominio es otro.
