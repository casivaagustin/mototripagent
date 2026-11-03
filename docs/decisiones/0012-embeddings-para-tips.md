# ADR-0012 · Embeddings para los tips

- **Fecha:** 2026-10-12
- **Estado:** Aceptada (ver Implementación)

## Contexto

Los tips de la comunidad ([F-09](../funcionalidades/F-09-tips-rag.md)) son texto libre en español y se recuperan por similitud semántica. Hace falta elegir el modelo de embeddings y dónde guardar los vectores.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| **`sentence-transformers` multilingüe local** (como en la clase 5, ej. `paraphrase-multilingual-MiniLM-L12-v2`) | Sin key ni costo; reproducible; ya probado en el curso; bueno en español | Suma el modelo (~400 MB) a la imagen de la API |
| API de embeddings de un proveedor | Sin modelo local | Otra key y otro proveedor; costo; los docentes necesitarían la key |
| Vector DB aparte (Qdrant, como en la clase 6) | Ya usado en el curso | Un servicio más, cuando Postgres ya está |

## Decisión

Modelo multilingüe de `sentence-transformers` corriendo dentro del contenedor de la API; vectores en **pgvector** en la misma base que el resto, combinando similitud y filtro geográfico en una sola consulta.

## Consecuencias

- Los tips se indexan al confirmarse (HITL), uno a la vez: el costo de cómputo es despreciable.
- La imagen de la API es más pesada; el modelo se descarga en el build, no en runtime.
- Cambiar de modelo obliga a recalcular todos los embeddings (se documenta el modelo usado junto a cada vector).

## Implementación (2026-11-03)

- **Estado:** Aceptada.
- El mismo modelo (`paraphrase-multilingual-MiniLM-L12-v2`, 384 dimensiones) corre con **fastembed** (ONNX) en lugar de `sentence-transformers`: evita sumar PyTorch (~2 GB) a la imagen. El modelo se baja en el build a `/models` (~240 MB).
- Búsqueda: similitud coseno en pgvector, filtro `ST_DWithin` a 30 km de la ruta para tips con ubicación (los que no tienen ubicación valen para cualquier ruta), umbral mínimo 0,35 y agrupamiento de casi duplicados (similitud ≥ 0,9) que suman consenso.
- Los tests usan un embedding falso determinístico (bolsa de palabras hasheada) para no bajar el modelo.
