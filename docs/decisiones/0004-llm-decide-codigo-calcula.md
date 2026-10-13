# ADR-0004 · El LLM decide, el código calcula

- **Fecha:** 2026-10-12
- **Estado:** Aceptada

## Contexto

El plan está lleno de números (km, litros, horas, costos, horarios). Los LLMs se equivocan con la aritmética y pueden inventar datos.

## Decisión

Todo cálculo lo hacen tools determinísticas (`split_stages`, `check_fuel_gaps`, `estimate_costs`, `validate_plan`). El LLM decide qué consultar, interpreta los resultados, elige entre opciones y explica. Ningún número del plan puede salir del texto del modelo: todos se trazan a una tool.

## Consecuencias

- Los números son correctos por construcción y testeables con tests unitarios.
- `validate_plan` sirve a la vez de guardrail y de métrica de evaluación.
- El agente tiene más tools y más pasos por turno (más tokens), a cambio de confiabilidad.
