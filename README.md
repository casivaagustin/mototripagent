# MotoTripAgent

Agente de IA que planifica viajes en moto por Argentina **pensando como motero**: corta los días según tu ritmo, verifica que la nafta alcance entre estaciones, mira el clima a la hora en que vas a pasar, estima costos y aprende de lo que reportan otros moteros en la ruta.

Trabajo Final Integrador · **Certificación Profesional en AI Agent Developer (ITBA)**.

## 1. Proyecto

**MotoTripAgent** — planificador conversacional de viajes en moto con base de conocimiento comunitaria. Versión de entrega: tag `v1.0-tfi`.

## 2. Integrantes

- Agustín Casiva

## 3. Problema

Planificar un viaje largo en moto se hace a mano, cruzando Google Maps, foros, apps de clima y grupos de WhatsApp. Ninguna herramienta contempla lo específico de la moto: **autonomía** (tanques chicos y cientos de km sin estaciones, como en la Patagonia), **clima por hora de paso** (viento cruzado, ráfagas, frío), **ritmo** (km cómodos por día, no rodar de noche) e **información fresca** (si la estación tiene nafta hoy, si el ripio está suelto), que no está en los mapas sino en la cabeza de quien pasó la semana pasada.

## 4. Usuario

Motero que planifica un viaje de varios días, solo o en grupo. No es técnico. Usa la app **antes** del viaje (planificar), **durante** (cargar lo que encuentra, replanificar) y **después** (contar cómo le fue).

## 5. Descripción y flujo principal

1. El motero pide en lenguaje natural: _"Quiero ir de Córdoba a El Chaltén, salgo el 10/11 y tengo 6 días"_. El agente ya conoce su perfil y su moto (memoria) y pregunta solo lo que falta.
2. El agente **decide qué investigar**: ruta y superficie, cortes de etapa en pueblos reales, estaciones a lo largo de la ruta, huecos de nafta según la autonomía útil de **esa** moto, lo que reportó la comunidad (estaciones cerradas, radares, ripio), consejos de otros moteros (RAG) y clima por etapa.
3. Ante un problema **elige entre opciones**: hueco de nafta → bidón, desvío o cortar la etapa; ripio fuera de tolerancia → alerta con opciones o preguntar; pedido imposible → explicar y proponer alternativas.
4. `build_plan` calcula todos los números (el LLM no hace cuentas) y `validate_plan` verifica las reglas.
5. **HITL**: el plan se pausa para que el motero lo **apruebe, pida cambios o lo rechace**. Aprobado, queda como versión 1.
6. En viaje: carga puntos y tramos en dos toques (sin señal también), **replanifica** si algo cambia (nueva versión, HITL) y al final escribe la **bitácora**: el agente pregunta lo que falta y propone datos para la comunidad que el motero confirma uno por uno (HITL). El próximo plan de cualquier motero los usa.

## 6. Arquitectura

```mermaid
flowchart TB
    subgraph Web["React SPA (Vite + TS + shadcn/ui)"]
        UI["Chat con streaming · mapa · panel del plan · HITL<br/>En viaje (cola IndexedDB) · bitácora · mapa de la comunidad"]
    end
    subgraph API["FastAPI"]
        R["auth · perfil/motos · viajes · SSE · decisiones · grupo · comunidad"]
        subgraph Agente["Agente único (LangGraph)"]
            LLM["LLM vía OpenRouter"] <--> TN["Tools"]
            LLM --> P{"¿plan válido sin proponer?"}
            P -->|sí| HITL["interrupt → aprobar / editar / rechazar"]
        end
        CALC["Cálculo determinístico<br/>etapas · nafta · bidón · costos · validador · progreso · grupo"]
    end
    subgraph Ext["Servicios externos (con caché en disco)"]
        OSRM["OSRM (ruta)"]
        VAL["Valhalla (superficie)"]
        NOM["Nominatim (geocoding)"]
        EN["Dataset de Energía<br/>(estaciones y precios)"]
        OVP["Overpass/OSM (complemento)"]
        OM["Open-Meteo (clima por hora)"]
        SMTP["Mailpit / Resend (invitaciones)"]
    end
    DB[("PostgreSQL + PostGIS + pgvector<br/>usuarios · viajes · versiones · checkpoints<br/>comunidad · tips con embeddings · trazas")]
    UI -- "cookie httpOnly · /api" --> R
    R --> Agente
    TN --> CALC
    TN --> Ext
    TN --> DB
    Agente -- "checkpointer" --> DB
    R --> SMTP
```

| Pieza | Implementación |
|---|---|
| **LLM** | OpenRouter (SDK de OpenAI con otra `base_url`), modelo por variable de entorno; temperatura 0 |
| **Agente** | **Uno solo** (ADR-0002) en LangGraph con tres modos: `planning`, `on_trip` (replanificación) y `logbook` (bitácora), cada uno con su skill y sus tools |
| **Tools** | `get_rider_profile`, `geocode`, `get_route`, `split_stages`, `find_along_route`, `check_fuel_gaps`, `get_community_knowledge`, `search_tips`, `get_weather`, `build_plan`, `propose_plan` · en viaje: `get_trip`, `get_trip_progress` · bitácora: `draft_observation`, `draft_tip`, `draft_fuel_log`, `propose_entries`. Entradas y salidas en Pydantic, errores tipados (`ToolError`) en vez de excepciones |
| **Skills** | `api/app/skills/`: **planificación de viajes en moto** (reglas de motero, umbrales de clima, cuándo preguntar), **replanificación** y **bitácora** (hecho vs. consejo vs. nada) |
| **Estado y memoria** | Checkpoints de LangGraph en Postgres por viaje y modo (cerrar el navegador no pierde nada). Memoria personal: perfil, motos y **consumo real** calculado de las cargas. Memoria colectiva: la base de la comunidad |
| **HITL** | (a) aprobar/editar/rechazar el plan; (b) aprobar cada replanificación en viaje; (c) confirmar/corregir/descartar cada dato de la bitácora antes de guardarlo. **Garantizado por el grafo**: un plan válido siempre pasa por la aprobación aunque el LLM no llame a `propose_plan` |
| **Integraciones** | OSRM, Valhalla, Nominatim, dataset de Energía (datos.gob.ar), Overpass, Open-Meteo, SMTP (Mailpit/Resend) |
| **RAG** | Solo para los **tips** en texto libre: embeddings multilingües locales + pgvector con filtro geográfico PostGIS. Las observaciones (hechos con ubicación) se recuperan por cercanía, **sin** RAG |

## 7. Decisiones técnicas

Todas documentadas como ADRs en [`docs/decisiones/`](docs/decisiones/README.md). Las principales:

| Decisión | Por qué |
|---|---|
| **El LLM decide, el código calcula** ([0004](docs/decisiones/0004-llm-decide-codigo-calcula.md), [0019](docs/decisiones/0019-build-plan-y-estado-del-grafo.md)) | Ningún número del plan (km, litros, horas, $) sale del texto del modelo. Las tools guardan ruta y POIs en el estado del grafo y el LLM solo elige cortes, horarios y alertas. Hace los números correctos por construcción y testeables |
| **Agente único** ([0002](docs/decisiones/0002-agente-unico.md)) | El problema es una sola conversación con un solo objetivo; varios agentes sumaban complejidad sin valor (criterio de la consigna) |
| **Validador como guardrail y métrica** | `validate_plan` (km, horas, autonomía, luz, ripio, consistencia, días) bloquea proponer planes inválidos y es la métrica principal de la evaluación |
| **Comunidad con ciclos de vida** ([0015](docs/decisiones/0015-modelo-de-datos-de-la-comunidad.md)) | Lugares, estados, peligros y tramos vencen distinto; la confianza sale de autores distintos y recencia, y un estado negativo solo saca una estación con consenso |
| **Ruteo sin key** ([0020](docs/decisiones/0020-ruteo-sin-openrouteservice.md)) | OpenRouteService quedó fuera de servicio: OSRM + Valhalla + Nominatim, sin cuentas |
| **Estaciones del dataset oficial** ([0021](docs/decisiones/0021-estaciones-dataset-energia.md)) | Overpass resultó inestable; el CSV de la Secretaría de Energía trae 4.600 estaciones con precio y se filtra local en ~1,5 s. OSM y la comunidad completan lo que falta |
| **Caché de APIs** ([0009](docs/decisiones/0009-cache-de-apis-externas.md)) | Evaluación y tests reproducibles y sin red; la demo no depende de servicios públicos |
| **Cargas sin señal** ([0016](docs/decisiones/0016-cargas-sin-senal.md)) | Cola en IndexedDB con ids generados en el celular: sincronizar es idempotente |
| **Embeddings locales** ([0012](docs/decisiones/0012-embeddings-para-tips.md)) | Modelo multilingüe con fastembed (ONNX): sin key ni PyTorch en la imagen |

## 8. Instalación

Requisitos: Docker con Compose. Nada más.

```bash
git clone <repo> mototripagent && cd mototripagent
cp .env.example .env
```

## 9. Configuración (`.env`)

| Variable | Para qué | Por defecto |
|---|---|---|
| `OPENROUTER_API_KEY` | **Obligatoria** para hablar con el agente | — |
| `LLM_MODEL` | Modelo de OpenRouter | `qwen/qwen3-235b-a22b-2507` |
| `CACHE_MODE` | `live` / `cached` / `offline` para las APIs externas | `cached` |
| `SECRET_KEY` | Firma de la sesión (obligatoria en producción) | clave de desarrollo |
| `SMTP_*`, `SMTP_FROM`, `APP_URL` | Correos de invitación: Mailpit en local, Resend en producción | Mailpit |
| `FUEL_PRICE_ARS`, `LODGING_*_ARS` | Precio de respaldo de la nafta y tabla de alojamiento | ver `.env.example` |

El ruteo, el clima y las estaciones no necesitan keys. Ninguna credencial está versionada.

## 10. Ejecución

```bash
docker compose up --build
```

| Servicio | URL |
|---|---|
| App | http://localhost:8090 |
| API (OpenAPI) | http://localhost:8090/api/docs |
| Mailpit (correos enviados) | http://localhost:8026 |

Al arrancar se aplican las migraciones y se carga la **base inicial de la comunidad** (datos reales de la ruta Córdoba → El Chaltén). Para entrar, pedí una cuenta en el login y aprobala con el link que llega a Mailpit.

Tests (con la base de compose levantada):

```bash
cd api && uv run pytest -q
```

## 11. Uso (ejemplo reproducible)

1. Entrá con tu cuenta, cargá tu moto en **Perfil y motos** y tocá **Planificar un viaje**.
2. Escribí: _"Quiero ir de Córdoba a El Chaltén, salgo el 10 de noviembre de 2026 y tengo 6 días"_.
3. Mirá al agente trabajar (eventos de tools en vivo): ruta, cortes en pueblos reales, estaciones, comunidad, tips, clima.
4. Se abre **Revisá el plan propuesto**: etapas con km, horas, salida, cargas y clima; alertas con evidencia y opciones; costo con el precio real de la nafta. La YPF de Tres Lagos, cargada por la comunidad, cierra el hueco de nafta de 340 km entre Piedra Buena y El Chaltén.
5. **Aprobar** (o pedir cambios / elegir una opción de una alerta / rechazar). El plan queda como v1.
6. **Arranco el viaje** → **📍 En viaje** (desde el celular): cargá una estación, un radar o un tramo de ripio. Funciona sin señal.
7. En el chat del viaje: _"Perdí un día, sigo mañana"_ → replanificación de lo que falta, nueva versión con HITL.
8. **Bitácora**: _"En Tres Lagos no había súper, cargué 14 L con 290 km"_ → el agente propone una observación y una carga privada; confirmalas y miralas en **Comunidad**.
9. **Grupo**: invitá un email y miralo llegar en Mailpit.

Sin navegador: `cd api && uv run python -m scripts.plan "Córdoba a El Chaltén, salgo el 10/11/2026, 6 días"`.

## 12. Evaluación

Detalle en [`docs/06-evaluacion.md`](docs/06-evaluacion.md). Se corre con:

```bash
cd api && uv run python ../evals/run.py --model openai/gpt-4.1-mini   # casos del agente
cd api && uv run python ../evals/run.py --rag                         # recuperación de tips
```

- **Dataset**: 19 casos en [`evals/dataset/cases.json`](evals/dataset/cases.json), cada uno con una **trampa** conocida (hueco de nafta, tanque chico, caso limpio, pedido imposible, ráfagas, ripio, datos faltantes, estación cerrada con consenso y con reporte vencido, prompt injection, sin pronóstico, grupo, progreso contradictorio, "perdí un día", radares, control vencido, tip de la meseta) y chequeos determinísticos.
- **Usuario simulado** por otro LLM con una ficha por caso; temperatura 0; APIs congeladas en `evals/cache` y fecha fija.
- **Métricas**: detección de trampas, planes válidos (`validate_plan`), falsas alertas, selección de tools, pasos, latencia, costo, errores. Trazas de cada corrida en `traces` (también por viaje en la app).

**Resultados** (detalle en [`docs/06-evaluacion.md`](docs/06-evaluacion.md#resultados-2026-11-03-evalsresults)):

| Modelo | Detección de trampas | Planes válidos | Pasos | Latencia | Costo (19 casos) |
|---|---|---|---|---|---|
| **qwen3-235b** (elegido) | **0,84** | 5/5 | 13,5 | 94 s | **US$ 0,15** |
| gpt-4.1-mini | 0,79 | 4/5 | 7,8 | 25 s | US$ 0,31 |
| gemini-2.5-flash | 0,63 | 3/5 | 6,1 | **18 s** | US$ 0,23 |

- **Comunidad**: en los 5 casos que dependen de datos de usuarios, **0/5 sin la base vs. 4/5 con ella**.
- **RAG de tips**: recall@3 = 0,93 y MRR = 0,87 sin filtro; 1,0 con el filtro geográfico; un tip de otra región no aparece.
- **Tests**: 50 tests (`cd api && uv run pytest -q`) de cálculo, clientes, agente con LLM guionado, API de punta a punta, comunidad, grupos y RAG.

## 13. Limitaciones

- **Servicios públicos**: OSRM, Valhalla, Nominatim y Overpass son servidores comunitarios "best effort". Overpass estuvo caído durante el desarrollo: las estaciones salen del dataset oficial + comunidad, y el **alojamiento sin Overpass queda "sin verificar"**. La caché cubre la demo.
- **Ruta en auto**: OSRM usa el perfil de auto; las horas son las de un auto.
- **Precio de alojamiento** por tabla fija por categoría (sin fuente pública); la nafta sí usa precios reales.
- **Primera planificación de un viaje largo** lenta (decenas de pedidos a servicios con límite de ~1/s); después queda en caché.
- **GPS y cámara del celular** requieren HTTPS fuera de `localhost`: para usar "En viaje" desde un teléfono hay que servir la app con TLS.
- Sin mapas offline, fotos ni traza GPS (fuera de alcance, ADR-0016). Exportación GPX postergada (F-05).
- La calidad depende del modelo: los modelos chicos a veces no llaman `propose_plan` (el grafo lo garantiza igual) o preguntan de más.
