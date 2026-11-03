# 00 · Master plan

_Última actualización: 2026-11-03_

## Visión

Un agente que planifica viajes en moto **pensando como motero**: no solo traza la ruta, sino que corta los días según tu ritmo, verifica que la nafta alcance entre estaciones, mira el clima en el momento en que vas a pasar por cada tramo y estima cuánto vas a gastar. Además, aprende de lo que reportan los usuarios después de cada viaje, así el conocimiento no depende solo de los datos públicos.

## Problema

Planificar un viaje largo en moto hoy se hace a mano, cruzando Google Maps, foros, apps de clima y grupos de WhatsApp. Ninguna herramienta contempla lo específico de la moto:

- **Autonomía:** tanques chicos y tramos largos sin estaciones (ej. Ruta 40 en Patagonia).
- **Clima por hora de paso:** viento cruzado, lluvia o frío afectan mucho más que en auto.
- **Ritmo:** km por día cómodos, no rodar de noche, pausas.
- **Información fresca:** si la estación *tiene nafta hoy*, si el ripio está feo, si el hostel tiene cochera. Eso no está en los mapas, está en la cabeza de quien pasó la semana pasada.

## Usuario

**Motero que planifica un viaje de varios días**, solo o en grupo. No es técnico. Usa la app antes del viaje (planificar) y después (contar cómo le fue).

## Alcance

### v1 — lo que se entrega el 8/11

| # | Funcionalidad | Spec |
|---|---|---|
| F-01 | Registro y login internos | [F-01](funcionalidades/F-01-auth.md) |
| F-02 | Perfil del motero y sus motos | [F-02](funcionalidades/F-02-perfil-y-motos.md) |
| F-03 | Planificación de viaje conversacional (**flujo principal**) | [F-03](funcionalidades/F-03-planificacion.md) |
| F-04 | Revisión y aprobación del plan (HITL) | [F-04](funcionalidades/F-04-aprobacion-hitl.md) |
| F-06 | Base de conocimiento de la comunidad + bitácora del viaje | [F-06](funcionalidades/F-06-comunidad-debrief.md) |
| F-07 | Historial de viajes del usuario | [F-07](funcionalidades/F-07-historial.md) |
| F-08 | Mapa de reportes de la comunidad | [F-08](funcionalidades/F-08-mapa-comunidad.md) |
| F-09 | Tips de la comunidad con búsqueda semántica (RAG) | [F-09](funcionalidades/F-09-tips-rag.md) |
| F-10 | **Carga de puntos y tramos durante el viaje** (fuente principal de la comunidad) | [F-10](funcionalidades/F-10-reportes-en-vivo.md) |
| F-11 | Replanificación durante el viaje | [F-11](funcionalidades/F-11-replanificacion.md) |
| F-12 | Viajes en grupo | [F-12](funcionalidades/F-12-viajes-en-grupo.md) |
| F-13 | Compartir un viaje por link | [F-13](funcionalidades/F-13-compartir-por-link.md) |

Alcance geográfico: **Argentina**.

> F-08 a F-13 eran v2 y se sumaron a v1 el 2026-10-12 ([ADR-0011](decisiones/0011-alcance-v1-ampliado.md)). Ya no hay un v2 definido.

### Postergado

| # | Funcionalidad | Motivo |
|---|---|---|
| F-05 | Exportación del plan (GPX + resumen) — [spec](funcionalidades/F-05-exportacion.md) | No hace falta todavía ([ADR-0011](decisiones/0011-alcance-v1-ampliado.md)) |

### Fuera de alcance

- Reservas reales de alojamiento (no hay API; solo se sugieren lugares).
- Tráfico en tiempo real.
- Costos exactos de alojamiento (se estiman por categoría).
- Países fuera de Argentina.
- Fotos en las cargas de viaje, mapas offline, grabación de la traza GPS.
- Verificación de email, recupero de contraseña, SSO.
- App mobile.

## Cronograma

Entrega final: **domingo 8/11/2026, 23:59**. Parcial 1 sugerido después de la clase 10.

| Semana | Objetivo | Listo cuando… |
|---|---|---|
| **1** · 12–18 oct | Specs (este directorio) y documento del Parcial 1. Compose (Postgres con PostGIS y pgvector, API, web) y auth de punta a punta. **Modelo de datos completo**, incluidos miembros de viaje, versiones del plan y links compartidos. Agente con tools y validador funcionando por script | Te logueás en React y un script planifica Córdoba → El Chaltén detectando el hueco de nafta |
| **2** · 19–25 oct | API de viajes, chat con streaming y HITL. Pantalla de viaje (chat, mapa, panel). Perfil y motos. Historial. Compartir por link. **Pantalla "En viaje" con carga de puntos y tramos (F-10)** | La demo principal anda desde el navegador y se cargan puntos desde el celular |
| **3** · 26 oct–1 nov | Comunidad: bitácora (con verificación de puntos), tips con RAG, mapa de la comunidad, sincronización sin señal. Replanificación durante el viaje | Un punto cargado en viaje cambia un plan nuevo y una replanificación |
| **4** · 2–8 nov | Viajes en grupo. Dataset de evaluación, runner y tests. README de entrega, diagrama, video y tag `v1.0-tfi` | Una persona nueva clona, corre `docker compose up` y lo usa |

**Orden de construcción:** F-03 y F-04 primero y sin recortes (son la demo y el 55% de la nota). Las demás se construyen en el orden del cronograma. El modelo de datos se diseña completo desde la semana 1 para que F-11 y F-12 no obliguen a migrar lo ya hecho.

## Estado

| Área | Estado |
|---|---|
| Tema y alcance | ✅ Definido |
| Arquitectura y stack | ✅ Implementada (ADRs 0001–0022) |
| Funcionalidades v1 (F-01 a F-04, F-06 a F-13) | ✔️ Implementadas y probadas (tests + navegador) |
| F-05 Exportación | ⏸️ Postergada |
| Evaluación | ✅ Dataset de 19 casos, runner con usuario simulado, experimentos de modelos, comunidad y RAG |
| Documentación de entrega | ✅ README con las 13 secciones |
| Pendiente | Video de la demo, tag `v1.0-tfi` |

## Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Faltan estaciones de servicio en OpenStreetMap en Patagonia | El cálculo de autonomía da falsos negativos | ✅ Mitigado: el dataset de Energía es la fuente base y OSM complementa ([ADR-0021](decisiones/0021-estaciones-dataset-energia.md)) |
| El pronóstico de Open-Meteo llega a ~16 días | Viajes más lejanos no tienen clima | El agente lo dice explícitamente ("sin pronóstico aún") y el plan guarda qué falta re-chequear |
| Servicios públicos de ruteo y OSM (ORS caído, Overpass inestable) | La evaluación o la demo se cortan | Ruteo sin key ([ADR-0020](decisiones/0020-ruteo-sin-openrouteservice.md)), dataset de Energía ([ADR-0021](decisiones/0021-estaciones-dataset-energia.md)), caché precalentada para la demo |
| Alcance de la web app (React + auth) | Se come tiempo del agente | Librería de componentes, cliente TS generado desde OpenAPI, agente primero por script |
| **Alcance v1 ampliado** (13 funcionalidades en 4 semanas, trabajando solo) | La semana 4 queda muy cargada; evaluación y documentación (30% de la nota) compiten con viajes en grupo | Modelo de datos completo desde la semana 1. Si al cierre de la semana 3 hay atraso, revisar el alcance de F-12 antes de tocar evaluación o documentación |

## Preguntas abiertas

- ✅ Modelo: `qwen/qwen3-235b-a22b-2507`, elegido comparando tres modelos en la evaluación ([06](06-evaluacion.md)).
