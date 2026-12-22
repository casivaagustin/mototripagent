# 01 · Requisitos del TFI

Fuente: consigna del TFI (ITBA, no se publica). Entrega: **8/11/2026 23:59**.

> Prioridad declarada en la consigna: _"Una solución acotada, estable y bien evaluada vale más que una arquitectura ambiciosa pero incompleta."_
> Criterio: _"No se valorará agregar agentes, frameworks o componentes únicamente para aumentar la complejidad."_

## Los 8 componentes obligatorios

| # | Requisito (clase) | Qué pide | Cómo lo cubrimos | Dónde |
|---|---|---|---|---|
| 1 | **Capacidad agéntica** (C9) | ≥2 tools, selección dinámica, validación de entradas/salidas, manejo de errores. No una secuencia fija | El agente decide qué investigar, dónde cortar los días, qué hacer ante un hueco de nafta o mal clima, y cuándo preguntar. ~12 tools con entrada/salida en Pydantic, reintentos y errores tipados | [F-03](funcionalidades/F-03-planificacion.md), [05](05-arquitectura.md#agente) |
| 2 | **Skill reutilizable** (C10) | ≥1 skill del dominio: instrucciones, procedimientos, conocimiento, ejemplos, tools | Dos skills: **planificación de viajes en moto** (reglas de motero, umbrales, checklist) y **bitácora** (cómo extraer observaciones y tips de un relato) | [05](05-arquitectura.md#skills) |
| 3 | **Estado y memoria** (C10–C11) | Estado durante la ejecución + persistencia básica | Estado del agente con checkpoints de LangGraph en Postgres (pausar y retomar). Memoria personal (motos, consumo real, ritmo) y memoria colectiva (observaciones de la comunidad) | [F-02](funcionalidades/F-02-perfil-y-motos.md), [F-06](funcionalidades/F-06-comunidad-debrief.md) |
| 4 | **Human-in-the-Loop** (C11) | ≥1 acción pausable; aprobar, modificar o rechazar | Tres puntos: (a) aprobar/editar/rechazar el plan antes de darlo por bueno; (b) aprobar cada replanificación durante el viaje; (c) confirmar cada observación o tip antes de guardarlo en la base común | [F-04](funcionalidades/F-04-aprobacion-hitl.md), [F-06](funcionalidades/F-06-comunidad-debrief.md) |
| 5 | **Integración externa** (C9/C13) | ≥1 sistema externo que aporte valor real | OpenRouteService (rutas y superficie), Overpass/OSM (estaciones, alojamiento), Open-Meteo (clima por hora), datos.gob.ar (precios de combustible). Sin ellas no hay plan. Además, envío de correos de invitación con Resend | [05](05-arquitectura.md#integraciones-externas) |
| 6 | **Interfaz accesible** (C14) | Usable sin tocar código | Web app React + API FastAPI, con login | [05](05-arquitectura.md) |
| 7 | **Ejecución reproducible** (C3/C14) | Repo, README, `.env.example`, dependencias, Docker, sin secretos | `docker compose up` con Postgres, API, web y Mailpit (los correos se ven sin cuenta de email real). La cuenta se crea en el login y se aprueba desde Mailpit. Caché de APIs para correr tests y evaluación offline | [ADR-0009](decisiones/0009-cache-de-apis-externas.md) |
| 8 | **Evidencia de calidad** (C15) | Tests de tools y del recorrido principal, dataset de evaluación, trazabilidad | Tests de tools y del flujo principal, dataset de ~15 viajes con trampas conocidas, validador de planes como métrica, trazas por corrida (tools, tokens, latencia, costo) | [06](06-evaluacion.md) |

## Arquitectura elegida

**A. Agente único robusto** — justificación en [ADR-0002](decisiones/0002-agente-unico.md).

## RAG

Opcional según la consigna. Se usa **donde aporta valor y solo ahí**:

- **Observaciones** (hechos con ubicación: estación sin nafta, ruta en mal estado): **sin RAG**. Se recuperan por cercanía geográfica (PostGIS).
- **Tips** (conocimiento en texto libre: "en la meseta el viento afloja antes de las 10"): **con RAG**. Embeddings en pgvector y búsqueda semántica con filtro geográfico ([F-09](funcionalidades/F-09-tips-rag.md)).

Esa distinción es una decisión técnica a justificar en el README.

## Rúbrica

| Criterio | Peso | Qué lo sostiene en nuestro proyecto |
|---|---|---|
| Funcionamiento end-to-end | 30% | Flujo principal F-03 → F-04 estable, con caché de APIs para que la demo no dependa de la red |
| Diseño agéntico | 25% | Decisiones reales del agente (ver tabla en F-03), validador como guardrail, HITL con sentido |
| Evaluación y trazabilidad | 20% | Validador automático, dataset con trampas, experimento con/sin comunidad, comparación de modelos |
| Arquitectura y decisiones técnicas | 15% | ADRs en `decisiones/` |
| Presentación y documentación | 10% | README de entrega, diagrama, video |

## Demo exigida

> Entrada del usuario → decisión del agente → uso de tools → resultado → intervención humana → respuesta final.

Guion tentativo: el usuario pide Córdoba → El Chaltén en 6 días con su moto → el agente pregunta preferencias → detecta hueco de nafta y ráfagas → propone opciones → el usuario elige (HITL) → plan aprobado. Cierre: bitácora del viaje donde reporta "la estación de Tres Lagos no tenía súper" y se ve que el próximo plan lo tiene en cuenta.

## README de entrega (13 secciones obligatorias)

1. Nombre del proyecto · 2. Integrantes · 3. Problema · 4. Usuario · 5. Descripción y flujo principal · 6. Arquitectura (diagrama + LLM, tools, skill, memoria, HITL, integraciones) · 7. Decisiones técnicas · 8. Instalación · 9. Configuración y `.env.example` · 10. Ejecución · 11. Uso (ejemplo reproducible) · 12. Evaluación · 13. Limitaciones.

## Entregas parciales

| Parcial | Cuándo | Contenido | Estado |
|---|---|---|---|
| 1 | Después de C10 | Nombre, problema y usuario, caso de uso y alcance, solución, arquitectura preliminar, tools previstas, skill propuesta | ⏳ Sale de estos documentos |
| 2 | Después de C14 | Agente funcionando, tools, integración, memoria, HITL, interfaz, demo del flujo principal | ⏳ |

## Checklist final (de la consigna)

- [ ] Repositorio accesible para el equipo docente
- [ ] Versión identificada (tag `v1.0-tfi`)
- [ ] README permite entender, instalar y ejecutar
- [ ] `.env.example` y ninguna credencial real versionada
- [ ] ≥2 tools y una decisión agéntica real
- [ ] ≥1 skill reutilizable
- [ ] Estado/memoria y persistencia funcionan
- [ ] ≥1 instancia de HITL
- [ ] ≥1 integración externa
- [ ] API o interfaz accesible
- [ ] Tests corren y hay evidencia de evaluación
- [ ] Recorrido principal reproducible
- [ ] Diagrama coincide con la implementación
- [ ] Decisiones técnicas justificadas
- [ ] Links de repo, demo y video cargados
