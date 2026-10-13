# ADR-0009 · Caché de APIs externas para reproducibilidad

- **Fecha:** 2026-10-12
- **Estado:** Propuesta

## Contexto

El clima cambia todos los días, las APIs tienen cuotas y pueden fallar durante la demo. Los tests y la evaluación tienen que dar el mismo resultado siempre y correr sin red.

## Decisión

Cada cliente externo guarda las respuestas en disco, indexadas por un hash de la request. Tres modos por variable de entorno:

- `live`: consulta y guarda.
- `cached`: usa la caché y consulta solo lo que falta (desarrollo y demo).
- `offline`: solo caché; si falta, error (tests y evaluación).

La caché del dataset de evaluación se versiona en `evals/cache/`.

## Consecuencias

- Evaluación determinística y gratis; se puede comparar modelos sobre exactamente los mismos datos.
- La demo tiene respaldo si una API se cae.
- Hay que regenerar la caché a propósito cuando se agregan casos.
