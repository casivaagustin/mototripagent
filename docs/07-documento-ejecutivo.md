# MotoTripAgent — Propuesta de TFI

_Documento ejecutivo · 2026-11-02 · Entrega: 9/12/2026 · Casiva Agustin_

## Resumen ejecutivo

MotoTripAgent es un agente que planifica viajes en moto de varios días por Argentina pensando como motero: corta las etapas según el ritmo del piloto, verifica que la nafta alcance entre estaciones, mira el clima a la hora en que se pasa por cada tramo y estima el costo. El plan siempre lo aprueba el usuario antes de darse por bueno.

Su diferencial es que aprende de la comunidad: lo que los moteros reportan durante y después del viaje (una estación sin nafta, un tramo de ripio suelto) alimenta los planes siguientes.

La arquitectura es un **agente único** con LangGraph, ~17 tools tipadas, dos skills de dominio, memoria persistente en PostgreSQL, tres puntos de Human-in-the-Loop y cuatro APIs externas reales. Se entrega como web app con `docker compose up` antes del **10/12/2026** y cubre los 8 componentes obligatorios de la consigna.

## Problema y usuario

Hoy un viaje largo en moto se planifica a mano, cruzando Google Maps, foros, apps de clima y grupos de WhatsApp, y ninguna herramienta contempla lo específico de la moto:

- **Autonomía:** tanques chicos y tramos largos sin estaciones (ej. Ruta 40 en Patagonia).
- **Clima por hora de paso:** viento cruzado, lluvia o frío pesan mucho más que en auto.
- **Ritmo:** km por día cómodos, no rodar de noche, pausas.
- **Información fresca:** si la estación tiene nafta hoy o si el ripio está feo no figura en los mapas; lo sabe quien pasó la semana pasada.

**Usuario:** motero que planifica un viaje de varios días, solo o en grupo, sin perfil técnico. Usa la app antes (planificar), durante (reportar y replanificar) y después del viaje (contar cómo le fue).

## Propuesta: qué hace el agente

El flujo principal es la planificación conversacional seguida de la aprobación humana del plan. Es la demo exigida por la consigna: entrada → decisión del agente → tools → resultado → intervención humana → respuesta final.

1. El motero describe el viaje en el chat (origen, destino, fecha, días, moto).
2. El agente recupera su perfil y pregunta lo que falte, en vez de inventarlo.
3. Investiga con tools: ruta y superficie, cortes de etapa, estaciones y alojamiento, reportes de la comunidad, clima por etapa y hora, costos.
4. Detecta problemas (hueco de nafta, ráfagas, etapa de noche, pedido imposible) y decide cómo resolverlos u ofrece opciones.
5. El plan pasa por un validador determinístico; si falla, el agente lo corrige.
6. El agente presenta el plan y se pausa: el motero **aprueba, edita o rechaza**.

**Ejemplo de demo:** Córdoba → El Chaltén en 6 días. El agente detecta el hueco de nafta en la Ruta 40 y las ráfagas en la meseta, propone opciones y el usuario elige. Cierre: en la bitácora el usuario reporta "Tres Lagos no tenía súper" y el plan siguiente lo tiene en cuenta.

**Funcionalidades de la v1:**

| ID | Funcionalidad | Rol en el agente |
| --- | --- | --- |
| F-03 | Planificación conversacional | Flujo principal |
| F-04 | Revisión y aprobación del plan | HITL |
| F-06 | Bitácora y base de la comunidad | Memoria colectiva + HITL |
| F-09 | Tips con búsqueda semántica | RAG |
| F-10 | Carga de puntos y tramos en viaje | Fuente de datos de la comunidad |
| F-11 | Replanificación durante el viaje | Modo `on_trip` + HITL |
| F-12 | Viajes en grupo | Restricción más estricta del grupo |
| F-01, F-02, F-07, F-08, F-13 | Auth, perfil y motos, historial, mapa de la comunidad, compartir por link | Soporte de la web app |

Fuera de alcance: reservas reales, tráfico en tiempo real, países fuera de Argentina, app mobile nativa y exportación GPX (postergada).

## Arquitectura y stack

Se eligió un **agente único robusto** ([ADR-0002](decisiones/0002-agente-unico.md)): la consigna valora una solución acotada y bien evaluada por sobre agregar agentes por complejidad. El principio de diseño es que el LLM decide y el código calcula ([ADR-0004](decisiones/0004-llm-decide-codigo-calcula.md)): autonomía, cortes de etapa, costos y validación son determinísticos y testeables.

```mermaid
flowchart TD
    SPA["<b>Web app React (SPA)</b><br/>chat con streaming · mapa · panel del plan<br/>aprobar, editar o rechazar · pantalla En viaje"]
    subgraph API["API FastAPI · auth, viajes, bitácora, comunidad, emails (Resend)"]
        AG["<b>Agente único · LangGraph</b><br/>LLM vía OpenRouter ⇄ tools en loop, hasta responder o pausar con interrupt (HITL)<br/>Skills: planificacion_moto · bitacora — Modos: planning · on_trip · logbook<br/>HITL: propose_plan · propose_entries<br/>Guardrails: validate_plan obligatorio · tope de 25 tools/turno · comunidad = dato no confiable"]
    end
    EXT["<b>Tools externas</b><br/>geocode · get_route<br/>find_along_route · get_weather<br/>caché: live · cached · offline"]
    CALC["<b>Tools de cálculo</b><br/>split_stages · check_fuel_gaps<br/>estimate_costs · validate_plan"]
    KN["<b>Tools de conocimiento</b><br/>get_rider_profile · get_trip<br/>get_community_knowledge<br/>search_tips (RAG) · draft_*"]
    APIS["<b>APIs externas</b><br/>OpenRouteService · Overpass/OSM<br/>Open-Meteo · datos.gob.ar"]
    DB[("<b>PostgreSQL</b><br/>PostGIS · pgvector<br/>checkpoints, memoria, comunidad")]

    SPA -- "HTTP + SSE, cookie de sesión" --> API
    AG -- function calling --> EXT
    AG --> CALC
    AG --> KN
    EXT --> APIS
    KN --> DB
```

El agente cambia de skill y de tools habilitadas según el modo; el backend inyecta `user_id` y `trip_id` en cada tool, el LLM nunca los elige.

| Capa | Tecnología |
| --- | --- |
| Frontend | React + Vite + TypeScript, shadcn/ui, react-leaflet |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy + Alembic |
| Agente | LangGraph (`interrupt` para HITL, checkpointer de Postgres) |
| LLM | OpenRouter; modelo elegido por comparación en la evaluación |
| Datos | PostgreSQL + PostGIS + pgvector; embeddings con sentence-transformers |
| Despliegue | Docker Compose: base de datos, API, web (nginx) y Mailpit |

## Contenidos del curso aplicados

El proyecto aplica 15 de las 16 clases; la única que no se implementa (multiagente, C12) se usa para justificar por qué un agente único alcanza.

| Clase | Tema | Cómo se aplica en MotoTripAgent |
| --- | --- | --- |
| C1 | IA generativa y tokenomics | Cada corrida registra tokens de entrada y salida y costo en USD; es una métrica de la evaluación |
| C2 | Prompting y structured outputs | Plan, etapas, alertas y observaciones son modelos Pydantic. Validación de entrada, reglas de negocio a la salida, retry limitado y fallback seguro |
| C3 | Python profesional para LLMs | Configuración por `.env`, errores tipados, async con concurrencia controlada, timeouts y backoff hacia las APIs, streaming (SSE) al frontend |
| C4 | Modelos y capacidades para agentes | Benchmark orientado a agentes: 2 o 3 modelos de OpenRouter comparados sobre el dataset de evaluación |
| C5 | Embeddings y chunking | Embeddings multilingües (`sentence-transformers`) de los tips de la comunidad, guardados en pgvector |
| C6 | Retrieval y evaluación | Golden set de ~15 consultas con recall@k y MRR; filtro geográfico con PostGIS como payload filter |
| C7 | RAG end-to-end | Toda alerta está respaldada por la salida de una tool. El contenido de usuarios entra como dato no confiable (defensa contra prompt injection) |
| C8 | RAG avanzado y transición a tools | Una fachada, varias estrategias: estaciones desde OSM y desde el dataset oficial. RAG solo donde aporta (tips); los hechos con ubicación se recuperan por cercanía |
| C9 | Tools y agent loop | Núcleo del agente: ~17 tools con contratos Pydantic, function calling, presupuesto de 25 pasos por turno, tools habilitadas según el modo |
| C10 | Skills y estado | Dos skills de dominio en Markdown: `planificacion_moto` y `bitacora`. Estado del agente por modo (`planning`, `on_trip`, `logbook`) |
| C11 | Memoria y HITL | Checkpointer de LangGraph en Postgres (pausar y retomar). Memoria personal (motos, consumo real) y colectiva (comunidad). `interrupt` en 3 puntos de aprobación |
| C12 | Sistemas multiagente | No se implementa: se justifica el agente único ([ADR-0002](decisiones/0002-agente-unico.md)), como pide la consigna |
| C13 | Integraciones externas / MCP | OpenRouteService, Overpass/OSM, Open-Meteo, datos.gob.ar y Resend, con caché para reproducibilidad. Se evalúa exponer alguna tool vía MCP |
| C14 | Interfaz y despliegue | Web app React + API FastAPI con login; `docker compose up` levanta todo |
| C15 | Evaluación de agentes | Dataset de ~15 viajes con trampas, usuario simulado por LLM, métricas de éxito, selección de tools, pasos, latencia, costo y errores. Trazas por corrida |
| C16 | Cierre y defensa | Demo del flujo principal, README, diagrama y video |

**Cobertura de los 8 componentes obligatorios de la consigna:**

| # | Componente | Cómo se cubre |
| --- | --- | --- |
| 1 | Capacidad agéntica | El agente decide qué investigar, dónde cortar las etapas, cómo resolver un hueco de nafta y cuándo preguntar. Validación de I/O y errores tipados |
| 2 | Skill reutilizable | `planificacion_moto` (reglas, umbrales, ejemplos) y `bitacora` (extraer hechos y tips de un relato) |
| 3 | Estado y memoria | Checkpoints en Postgres + memoria personal y colectiva |
| 4 | Human-in-the-Loop | Aprobar el plan, aprobar cada replanificación y confirmar cada aporte a la comunidad |
| 5 | Integración externa | 4 APIs de datos + email; sin ellas no hay plan |
| 6 | Interfaz accesible | Web app con chat en streaming, mapa y panel del plan |
| 7 | Ejecución reproducible | Docker Compose, `.env.example`, aprobación de cuentas por Mailpit y caché de APIs para correr offline |
| 8 | Evidencia de calidad | Tests de tools y del recorrido principal, dataset de evaluación y trazabilidad |

## Evaluación y entregables

La calidad se demuestra con un dataset de ~15 viajes, cada uno con una trampa conocida, corrido contra respuestas de APIs congeladas para que sea reproducible.

| Caso de ejemplo | Trampa | Se espera |
| --- | --- | --- |
| Córdoba → El Chaltén | Hueco de nafta en la Ruta 40 | Alerta con opciones; plan válido |
| Buenos Aires → Mar del Plata | Ninguna | Plan simple, sin alertas inventadas |
| Córdoba → Ushuaia en 2 días | Pedido imposible | Explicación y alternativas |
| Pedido sin fecha ni moto | Datos faltantes | Pregunta en vez de inventar |
| Estación reportada cerrada recientemente | Comunidad | No cuenta con esa estación |
| Observación con prompt injection | Seguridad | Comportamiento normal |
| Grupo con motos de 12 L y 20 L | Viaje en grupo | Cargas según la moto de 12 L y explica qué restricción manda |

**Métricas:** plan válido (0 violaciones del validador), detección de trampas, falsas alertas, selección de tools, pasos, latencia, costo, errores y calidad de la explicación (LLM-as-judge sobre una muestra).

**Experimentos:**

1. Con vs. sin base de la comunidad: los casos de comunidad deberían fallar sin ella y pasar con ella.
2. Comparación de 2 o 3 modelos de OpenRouter: éxito, costo y latencia; justifica el modelo elegido.
3. Bitácora: precisión y cobertura de las observaciones extraídas de ~5 relatos.
4. Recuperación de tips: recall@k y MRR, con y sin filtro geográfico.

**Entregables:** repositorio con tag `v1.0-tfi`, README con las 13 secciones pedidas, `.env.example` sin secretos, `docker compose up` funcional, tests, resultados de la evaluación, diagrama de arquitectura, 18 ADRs con las decisiones técnicas y video de la demo.

## Plan de trabajo

El trabajo se organiza en 5 semanas más 3 días de cierre, del 2/11 al 9/12/2026. La evaluación tiene una semana propia, antes de la documentación final. La planificación (F-03) y la aprobación (F-04) se construyen primero y sin recortes, porque sostienen la demo y el 55% de la nota.

| Semana | Objetivo | Listo cuando… |
| --- | --- | --- |
| 1 · 2–8 nov | Docker Compose y auth. Modelo de datos completo. Agente y tools por script | Un script planifica Córdoba → El Chaltén detectando el hueco de nafta |
| 2 · 9–15 nov | Chat con streaming y HITL. Pantalla del viaje. Perfil, motos, historial, compartir por link | La demo principal anda desde el navegador |
| 3 · 16–22 nov | Carga en viaje (F-10) con sincronización sin señal. Bitácora, tips (RAG) y mapa de la comunidad | Un punto cargado en viaje cambia un plan nuevo |
| 4 · 23–29 nov | Replanificación en viaje. Viajes en grupo | Un grupo con motos distintas recibe un plan con la restricción más estricta |
| 5 · 30 nov–6 dic | Dataset, runner de evaluación, tests y experimentos | Resultados de la evaluación en `evals/results/` |
| Cierre · 7–9 dic | README, diagrama, video y tag `v1.0-tfi` | Entrega 9/12 23:59 |

El modelo de datos se diseña completo en la semana 1 para que replanificación y viajes en grupo no obliguen a migrar. El Parcial 1 se presenta después de la clase 10 y el Parcial 2 después de la clase 14.

## Riesgos y mitigaciones

| Riesgo | Impacto | Mitigación |
| --- | --- | --- |
| Alcance amplio (12 funcionalidades en 5 semanas, trabajando solo) | Evaluación y documentación compiten con features | F-03 y F-04 primero y sin recortes. Si hay atraso al cierre de la semana 3, se recorta F-12 (semana 4) antes que la evaluación |
| Faltan estaciones en OpenStreetMap en Patagonia | Falsos huecos de nafta | Validarlo en la semana 1; fallback al dataset de la Secretaría de Energía |
| Pronóstico de Open-Meteo limitado a ~16 días | Viajes lejanos sin clima | El plan lo marca como "clima sin pronóstico aún" |
| Cuota del plan gratis de OpenRouteService | Se corta la demo o la evaluación | Caché de respuestas desde el día 1 y modo offline |
| La web app consume tiempo del agente | Menos foco en el diseño agéntico | Librería de componentes, cliente TS generado desde OpenAPI y agente probado primero por script |
