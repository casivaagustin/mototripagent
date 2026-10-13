# ADR-0007 · PostgreSQL + PostGIS

- **Fecha:** 2026-10-12
- **Estado:** Aceptada

## Contexto

Multiusuario, datos geográficos (observaciones cerca de una ruta) y checkpoints del agente.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| SQLite | Un archivo, sin servidor. *Fue la primera propuesta* | Concurrencia limitada; consultas geográficas a mano |
| **PostgreSQL + PostGIS** | Concurrencia; consultas geográficas nativas (`ST_DWithin` sobre la línea de la ruta); `jsonb`; pgvector disponible si hace falta RAG | Un contenedor más |

## Decisión

PostgreSQL con PostGIS (imagen `postgis/postgis`) y **pgvector** para los embeddings de los tips (agregado con un Dockerfile corto, porque la imagen de PostGIS no lo trae). SQLAlchemy 2 + Alembic para modelos y migraciones.

## Consecuencias

"¿Qué se sabe a menos de 5 km de esta ruta?" es una consulta. La búsqueda semántica de tips vive en la misma base (pgvector), sin un servicio vectorial aparte, y se combina con el filtro geográfico en una sola consulta.
