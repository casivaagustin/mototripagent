# 05 · Arquitectura

_Estado: ✅ Implementada (v1, 2026-11-03) · Decisiones en [decisiones/](decisiones/README.md)_

## Vista general

```
┌─────────────────────┐
│  React SPA          │   chat (streaming) · mapa · panel del plan · HITL
│  (Vite + TS)        │
└──────────┬──────────┘
           │ mismo origen: nginx sirve la SPA y hace proxy de /api
           │ cookie de sesión httpOnly
┌──────────▼──────────────────────────────────────────────────┐
│  FastAPI                                                    │
│  auth · me · bikes · trips · messages (SSE) · decision      │
│  logbook · live reports · members · share · community       │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  AGENTE                                               │  │
│  │  LangGraph: LLM (OpenRouter) ⇄ tools, hasta respuesta │  │
│  │  o interrupt (HITL) · skills · guardrails · checkpoints│  │
│  └───────────────────────────────────────────────────────┘  │
└───────┬──────────────────────┬──────────────────────┬───────┘
        │                      │                      │
┌───────▼────────┐  ┌──────────▼─────────┐  ┌─────────▼───────┐
│ tools externas │  │ tools de cálculo   │  │ tools de        │
│ (con caché)    │  │ (determinísticas)  │  │ conocimiento    │
└───────┬────────┘  └────────────────────┘  └─────────┬───────┘
        │                                             │
┌───────▼──────────────────────┐        ┌─────────────▼─────────┐
│ OSRM · Valhalla · Nominatim  │
│ Overpass                     │        │ PostgreSQL + PostGIS  │
│ Open-Meteo · datos.gob.ar    │        │ + pgvector            │
│                              │        └───────────────────────┘
└──────────────────────────────┘
```

**Servicios del `docker-compose`:** `mailpit` (servidor SMTP de prueba con bandeja web para ver los correos enviados; [ADR-0017](decisiones/0017-envio-de-emails.md)), `db` (PostgreSQL + PostGIS + pgvector; imagen `postgis/postgis` con pgvector agregado en un Dockerfile corto), `api` (FastAPI), `web` (nginx con el build de React + proxy a `api`).

## Stack

| Capa | Tecnología | ADR |
|---|---|---|
| Frontend | React + Vite + TypeScript, `react-leaflet`, TanStack Query, **shadcn/ui** (Tailwind), cliente TS generado del OpenAPI. Pantalla "En viaje" mobile-first con cola local de cargas (IndexedDB) que sincroniza al recuperar señal | [0006](decisiones/0006-react-spa-y-api-fastapi.md), [0013](decisiones/0013-shadcn-ui.md) |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy 2 + Alembic | [0006](decisiones/0006-react-spa-y-api-fastapi.md) |
| Base de datos | PostgreSQL + PostGIS + pgvector | [0007](decisiones/0007-postgresql-postgis.md) |
| Embeddings (tips) | `paraphrase-multilingual-MiniLM-L12-v2` vía **fastembed** (ONNX), local en el contenedor de la API | [0012](decisiones/0012-embeddings-para-tips.md) |
| Auth | Interna: argon2 (`pwdlib`) + JWT en cookie `httpOnly` (`PyJWT`) | [0008](decisiones/0008-auth-interna.md) |
| LLM | OpenRouter (SDK de `openai` con otra `base_url`), modelo por variable de entorno | [0003](decisiones/0003-llm-via-openrouter.md) |
| Agente | **LangGraph**: grafo del agente, `interrupt` para el HITL, checkpointer de Postgres (`langgraph-checkpoint-postgres`) | [0014](decisiones/0014-langgraph.md) |
| Datos externos | OSRM, Valhalla, Nominatim, Overpass/OSM, Open-Meteo, datos.gob.ar ([0020](decisiones/0020-ruteo-sin-openrouteservice.md)) | [0010](decisiones/0010-fuentes-de-datos-externas.md) |
| Email | **Resend** vía SMTP; Mailpit en local (configuración por defecto del `.env.example`) | [0018](decisiones/0018-resend-para-emails.md) |

## Agente

Un único agente ([ADR-0002](decisiones/0002-agente-unico.md)) con tres **modos**, que cambian la skill cargada y las tools habilitadas:

| Modo | Cuándo | Skill | Tools habilitadas |
|---|---|---|---|
| `planning` | Viaje en borrador (individual o en grupo) | `planificacion_moto` | Todas las de planificación + `propose_plan` |
| `on_trip` | Viaje en curso: replanificación (las cargas de F-10 no pasan por el agente) | `planificacion_moto` + `replanificacion` | Las de planificación + `get_trip`, `get_trip_progress` (`build_plan` con `keep_stages`) |
| `logbook` | Bitácora: entrada del día o relato completo | `bitacora` | `get_trip`, `get_community_knowledge`, `search_tips`, `draft_observation`, `draft_tip`, `draft_fuel_log`, `propose_entries` |

**Contexto de usuario:** el backend inyecta `user_id` y `trip_id` en cada tool. El LLM nunca los elige ([F-01](funcionalidades/F-01-auth.md)).

**Presupuesto:** máximo de llamadas a tools por turno (propuesto 25) y timeout total.

### Skills

Archivos Markdown en `app/skills/`, cargados en el prompt de sistema según el modo.

- **`planificacion_moto`**: reglas de motero (margen de autonomía, no rodar de noche, pausas cada 2 h), umbrales de clima (viento cruzado, ráfagas, lluvia, frío), criterios para cortar etapas, cuándo preguntar en vez de decidir, formato de las alertas, ejemplos de buenas decisiones.
- **`replanificacion`**: en viaje, determinar la etapa (y preguntar ante señales contradictorias), conservar las etapas hechas y replanificar solo lo que falta.
- **`bitacora`**: qué preguntar según el plan y la modalidad (día o relato completo), cómo distinguir un hecho (observación) de un consejo (tip), qué no registrar (opiniones sin contenido útil), ejemplos.
- Para viajes en grupo, `planificacion_moto` incluye las reglas de "restricción más estricta" de [F-12](funcionalidades/F-12-viajes-en-grupo.md).

### Tools

| Tool | Familia | Entrada → salida | Fuente |
|---|---|---|---|
| `get_rider_profile` | conocimiento | — → preferencias, motos, autonomía útil. En grupo: de todos los miembros y la restricción efectiva | DB |
| `save_rider_data` | conocimiento | moto y preferencias que dijo el motero → perfil y moto efectivos. El usuario lo pone el backend | DB |
| `geocode` | externa | texto → lugar con coordenadas | Nominatim |
| `get_route` | externa | puntos, preferencias → geometría, km, tiempo, **superficie por tramo** | OSRM + Valhalla ([ADR-0020](decisiones/0020-ruteo-sin-openrouteservice.md)) |
| `split_stages` | cálculo | ruta, km/h máximas, fecha → etapas candidatas | — |
| `find_along_route` | externa | ruta, tipo (nafta / alojamiento), radio → POIs | Nafta: dataset de Energía + Overpass ([ADR-0021](decisiones/0021-estaciones-dataset-energia.md)); alojamiento: Overpass |
| `check_fuel_gaps` | cálculo | ruta, estaciones, autonomía útil → tramos problemáticos | — |
| `get_community_knowledge` | conocimiento | ruta o punto → lugares, estados y tramos vigentes con confianza y fuente | DB (PostGIS) |
| `search_tips` | conocimiento | consulta, ruta? → tips relevantes | DB (pgvector + PostGIS) |
| `get_weather` | externa | punto, fecha y hora → viento, ráfagas, lluvia, temperatura, amanecer/atardecer | Open-Meteo |
| `build_plan` | cálculo | cortes elegidos, salida, paradas, alertas, bidón → plan con km, horas, ripio, clima, costos (`estimate_costs`) y violaciones (`validate_plan`) ([ADR-0019](decisiones/0019-build-plan-y-estado-del-grafo.md)) | — |
| `propose_plan` | HITL | — (último borrador) → **`interrupt`**, espera decisión. Se niega si hay violaciones y quedan intentos | — |
| `get_trip` | conocimiento | — → plan vigente del viaje actual | DB |
| `get_trip_progress` | conocimiento | posición actual? → etapa estimada, etapas hechas y pendientes, señales usadas (indicación / ubicación / fecha) y si se contradicen | DB |
| `draft_observation` | conocimiento | relato → observación estructurada (sin guardar) | — |
| `draft_tip` | conocimiento | relato → tip (sin guardar) | — |
| `propose_entries` | HITL | observaciones y tips → **`interrupt`**, espera confirmación de cada uno | — |

Todas las tools reciben y devuelven modelos Pydantic y devuelven errores tipados (`ToolError` con código y mensaje para el LLM) en vez de excepciones crudas.

### Guardrails

- `validate_plan` obligatorio antes de `propose_plan`.
- Toda alerta referencia la salida de una tool.
- El contenido de la comunidad entra al prompt delimitado como dato no confiable.
- El presupuesto de pasos evita loops infinitos.

## Integraciones externas

| Servicio | Uso | Key | Límite / riesgo |
|---|---|---|---|
| OSRM (público) | Rutas | No | Uso liviano, ~1 pedido/s → caché |
| Valhalla FOSSGIS | Superficie (`trace_attributes`) | No | ~1 pedido/s, tramos de 300 km |
| Nominatim | Geocoding | No | 1 pedido/s |
| Overpass (OSM) | Estaciones, alojamiento | No | Cobertura en zonas remotas ❓ validar semana 1 |
| Open-Meteo | Pronóstico por hora, amanecer/atardecer | No | Pronóstico hasta ~16 días |
| datos.gob.ar (Energía) | Estaciones y precios de combustible | No | CSV nacional, actualización diaria ([ADR-0021](decisiones/0021-estaciones-dataset-energia.md)) |
| OpenRouter | LLM | Sí | Costo por token → se mide |

**Caché** ([ADR-0009](decisiones/0009-cache-de-apis-externas.md)): cada cliente externo guarda respuestas en disco por hash de la request. Modos: `live` (consulta y guarda), `cached` (usa la caché y consulta solo si falta), `offline` (solo caché; si falta, error). Los tests y la evaluación corren en `offline`.

## Modelo de datos (preliminar)

```
users           id, email, alias, password_hash, created_at, approved_at?, is_admin
rider_profiles  user_id, max_km_day, max_hours_day, gravel_tolerance,
                night_riding, lodging_pref, daily_budget
bikes           id, user_id, model, tank_l, declared_kml, real_kml,
                gravel_ok, is_primary
trips           id, owner_id, status, origin, destination, start_date, days,
                current_plan_version
trip_members    trip_id, user_id, bike_id, role (owner | member)
trip_invites    id, trip_id, email, invited_user_id (null si no es usuario), token,
                status (pending | accepted | declined | expired), expires_at, used_at,
                email_status (queued | sent | failed), email_sent_at
plan_versions   id, trip_id, version, plan (jsonb), reason, approved_by, approved_at
trip_shares     id, trip_id, token, created_at, revoked_at
logbook_entries id, trip_id, author_id, stage_index (null = relato completo),
                text, created_at
trip_events     id, trip_id, type (message | tool_call | decision), payload (jsonb), created_at
places          id, category, name, geom (PostGIS point), attrs (jsonb),
                created_by, created_at, status (activo | dado_de_baja)
place_reports   id, place_id, author_id, trip_id, kind (alta | confirmacion | estado | baja),
                state (jsonb, ej. {"fuel": "sin_nafta"}), observed_at, expires_at, source
                (carga | bitacora)
hazards         id, category (bache | control | peligro), geom (point), author_id, trip_id,
                note, observed_at, expires_at, confirmations
segments        id, category (ripio | obra | peligroso), geom (PostGIS linestring),
                attrs (jsonb, ej. {"estado": "suelto"}), author_id, trip_id,
                observed_at, expires_at, status (abierto | cerrado)
captures        id (uuid generado en el celular), user_id, trip_id, payload (jsonb),
                captured_at, synced_at   # registro de lo sincronizado; idempotencia
tips            id, author_id, trip_id, logbook_entry_id, text, geom (PostGIS, opcional),
                embedding (vector), created_at, status
fuel_logs       id, user_id, bike_id, liters, km_since_last, observed_at
(checkpoints)   tablas propias del checkpointer de LangGraph; thread_id = trip_id + modo
traces          id, trip_id, run_id, model, steps, tokens_in, tokens_out,
                cost_usd, latency_ms, tool_calls (jsonb), created_at
```

## API (preliminar)

| Método y ruta | Qué hace |
|---|---|
| `POST /auth/register` · `/auth/login` · `/auth/logout` | Auth (el registro deja la cuenta pendiente) |
| `POST /auth/approve/{token}` | Aprueba una cuenta desde el link del correo al administrador (ADR-0023) |
| `POST /auth/forgot` · `/auth/reset` | Recupero de contraseña por correo (ADR-0024) |
| `GET /me` · `PUT /me/profile` | Perfil |
| `PUT /me/account` · `POST /me/password` | Alias y cambio de contraseña |
| `GET/POST/PUT/DELETE /me/bikes` | Motos |
| `GET/POST /trips` · `GET /trips/{id}` | Viajes propios y de los que soy miembro |
| `POST /trips/{id}/start` · `/finish` | "Arranco el viaje" (→ *en curso*) / terminar (→ *realizado*) |
| `POST /trips/{id}/progress` | Indicación del motero: arranca el día / terminó la etapa (`{event, stage_index?, lat?, lon?}`) |
| `GET /trips/{id}/versions` | Versiones del plan |
| `POST /trips/{id}/invites` (`{email}`) | Invitar y enviar el correo (misma respuesta sea o no usuario) |
| `GET /trips/{id}/invites` · `POST /trips/{id}/invites/{id}/resend` | Estado de las invitaciones y reenvío |
| `GET /me/invites` · `POST /invites/{id}/accept\|decline` | Invitaciones recibidas |
| `POST /join/{token}` | Sumarse con link de invitación (requiere sesión; el frontend lleva a registro/login antes) |
| `POST /trips/{id}/shares` · `DELETE /trips/{id}/shares/{share_id}` | Crear y revocar link |
| `GET /shared/{token}` | Vista pública de solo lectura (sin sesión) |
| `POST /trips/{id}/messages` → SSE | Turno de chat; transmite texto, eventos de tools y, al pausar, `pending_decision` |
| `POST /trips/{id}/decision` | HITL del plan: `{action: approve \| edit \| reject, comment?, option_id?}` |
| `POST /trips/{id}/logbook/messages` → SSE | Turno de bitácora (`{stage_index?}`: día o relato completo) |
| `POST /trips/{id}/captures` | Sincroniza un lote de cargas de F-10 (idempotente por `id` generado en el celular) |
| `GET /community/nearby?lat=&lon=&category=` | Puntos cercanos de la misma categoría (para "¿es este?" antes de duplicar) |
| `POST /trips/{id}/live/messages` → SSE | Pedido de replanificación en viaje (`{text, lat?, lon?}`) |
| `POST /trips/{id}/entries/decision` | HITL de observaciones y tips: confirmar / corregir / descartar cada uno |
| `GET /community/map?bbox=&categories=` | Mapa de la comunidad: lugares, estados, peligros, tramos y notas vigentes |
| `GET /community/tips?q=` | Búsqueda semántica de tips (F-09) |
| `GET /trips/{id}/logbook` | Entradas, chat y borradores pendientes de la bitácora |
| `PUT /trips/{id}/me/bike` | Moto con la que va cada miembro (F-12) |
| `GET /trips/{id}/traces` | Trazas de las corridas del agente (modelo, tools, tokens, latencia) |

## Estructura del repo

```
mototripagent/
├── README.md · .env.example · docker-compose.yml · CLAUDE.md
├── docs/                      # este directorio
├── db/                        # imagen de Postgres con PostGIS + pgvector
├── api/
│   ├── pyproject.toml · uv.lock · Dockerfile · alembic/
│   ├── app/
│   │   ├── main.py            # FastAPI: auth, perfil, motos, lifespan (grafos por modo)
│   │   ├── trips.py           # viajes, chat SSE, HITL, versiones, bitácora, en viaje, links
│   │   ├── groups.py          # invitaciones y viajes en grupo (F-12)
│   │   ├── community.py       # catálogo, cargas, confianza, conocimiento sobre la ruta
│   │   ├── community_routes.py# sincronización de cargas, "¿es este?", mapa, tips
│   │   ├── agent/             # graph.py (grafo + HITL), tools.py, logbook.py, on_trip.py
│   │   ├── skills/            # planificacion_moto.md, replanificacion.md, bitacora.md
│   │   ├── tools/calc.py      # cálculo determinístico (etapas, nafta, costos, validador, progreso, grupo)
│   │   ├── clients/           # routing (OSRM/Valhalla/Nominatim), energia, overpass, openmeteo, caché
│   │   ├── tips.py · embeddings.py   # RAG de tips (F-09)
│   │   ├── email.py · auth.py · seed.py · geo.py · models.py · db.py · config.py
│   ├── scripts/plan.py        # planificar desde la terminal
│   └── tests/
├── web/                       # React (Vite + TS + shadcn/ui), nginx
└── evals/
    ├── dataset/               # cases.json (casos con trampas), rag_golden.json, fixtures/
    ├── cache/                 # respuestas de APIs congeladas (versionadas)
    ├── run.py                 # runner con usuario simulado
    └── results/
```

## Preguntas abiertas

- ✅ El plan se guarda como `jsonb` (una fila por versión en `plan_versions`): cada versión es un documento que se lee entero y no se modifica.
