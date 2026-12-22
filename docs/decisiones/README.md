# Decisiones (ADRs)

Registro histórico de decisiones. Una decisión nunca se borra: si cambia, se escribe un ADR nuevo y el viejo pasa a *Reemplazada por ADR-XXXX*. Para una nueva, copiar [plantilla.md](plantilla.md).

| ADR | Decisión | Fecha | Estado |
|---|---|---|---|
| [0001](0001-tema-del-proyecto.md) | Tema: planificador de viajes en moto | 2026-10-12 | Aceptada |
| [0002](0002-agente-unico.md) | Agente único (no multiagente) | 2026-10-12 | Aceptada |
| [0003](0003-llm-via-openrouter.md) | LLM vía OpenRouter | 2026-10-12 | Aceptada |
| [0004](0004-llm-decide-codigo-calcula.md) | El LLM decide, el código calcula | 2026-10-12 | Aceptada |
| [0005](0005-base-de-conocimiento-comunitaria.md) | Base de conocimiento comunitaria con observaciones | 2026-10-12 | Aceptada |
| [0006](0006-react-spa-y-api-fastapi.md) | React SPA + API FastAPI | 2026-10-12 | Aceptada |
| [0007](0007-postgresql-postgis.md) | PostgreSQL + PostGIS + pgvector | 2026-10-12 | Aceptada |
| [0008](0008-auth-interna.md) | Registro y auth internos | 2026-10-12 | Aceptada |
| [0009](0009-cache-de-apis-externas.md) | Caché de APIs externas para reproducibilidad | 2026-10-12 | Propuesta |
| [0010](0010-fuentes-de-datos-externas.md) | Fuentes de datos externas | 2026-10-12 | Propuesta |
| [0011](0011-alcance-v1-ampliado.md) | Alcance v1 ampliado (v2 entra a v1, exportación postergada, bitácora) | 2026-10-12 | Aceptada |
| [0012](0012-embeddings-para-tips.md) | Embeddings para los tips (modelo multilingüe local + pgvector) | 2026-10-12 | Aceptada |
| [0013](0013-shadcn-ui.md) | shadcn/ui para el frontend | 2026-10-12 | Aceptada |
| [0014](0014-langgraph.md) | LangGraph para el agente | 2026-10-12 | Aceptada |
| [0015](0015-modelo-de-datos-de-la-comunidad.md) | Modelo de la comunidad: lugares, estados y tramos | 2026-10-12 | Aceptada |
| [0016](0016-cargas-sin-senal.md) | Cargas en viaje sin señal: cola local + sincronización | 2026-10-12 | Aceptada |
| [0017](0017-envio-de-emails.md) | Envío de emails: SMTP + Mailpit | 2026-10-12 | Reemplazada por 0018 |
| [0018](0018-resend-para-emails.md) | Resend (vía SMTP) para enviar los emails; Mailpit en local | 2026-10-12 | Aceptada |
| [0019](0019-build-plan-y-estado-del-grafo.md) | `build_plan` y datos de trabajo en el estado del grafo | 2026-11-02 | Aceptada |
| [0020](0020-ruteo-sin-openrouteservice.md) | Ruteo sin OpenRouteService: OSRM + Valhalla + Nominatim | 2026-11-02 | Aceptada |
| [0021](0021-estaciones-dataset-energia.md) | Estaciones: dataset de Energía como base, OSM como complemento | 2026-11-02 | Aceptada |
| [0022](0022-alertas-de-hechos-garantizadas.md) | Las alertas que salen de hechos calculados las garantiza el código | 2026-11-03 | Aceptada |
| [0023](0023-aprobacion-de-cuentas.md) | Las cuentas nuevas las aprueba el administrador por correo | 2026-12-22 | Aceptada |
| [0024](0024-recupero-de-contrasena.md) | Recupero y cambio de contraseña sin guardar tokens | 2026-12-22 | Aceptada |
| [0025](0025-perfil-desde-el-chat.md) | El agente completa el perfil desde el chat | 2026-12-22 | Aceptada |
