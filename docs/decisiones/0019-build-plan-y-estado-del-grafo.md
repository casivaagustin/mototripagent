# ADR-0019 · `build_plan` y datos de trabajo en el estado del grafo

- **Fecha:** 2026-11-02
- **Estado:** Aceptada

## Contexto

Al implementar F-03 aparecieron dos problemas con las tools tal como estaban en 05-arquitectura:

1. Si el LLM pasa la ruta, las estaciones o el plan completo como argumentos entre tools, maneja miles de coordenadas y números: es caro y abre la puerta a que copie mal un número (contradice ADR-0004).
2. Con `estimate_costs` y `validate_plan` separados, el LLM tendría que armar él mismo los km, horas y ripio de cada etapa para pasárselos.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| Tools tal cual la spec, todo por argumentos | Fiel al documento | El LLM transporta números y geometrías |
| Estado del grafo + `build_plan` que arma, estima y valida | El LLM solo elige cortes (km), salida y paradas; los números salen del código | Una tool hace más de una cosa |

## Decisión

- `get_route`, `find_along_route` y `check_fuel_gaps` guardan la ruta y los POIs en el **estado de LangGraph** (persistido por el checkpointer). El LLM recibe resúmenes.
- **`build_plan`** recibe los cortes elegidos (`to_km`, `to_name`, `departure`, `fuel_stops_km`), alertas y `jerrycan_l`; calcula km, horas, ripio, clima y atardecer por etapa, llama a `estimate_costs` y `validate_plan` (siguen siendo funciones puras testeadas en `app/tools/calc.py`) y guarda el borrador en el estado.
- **`propose_plan`** no recibe argumentos: propone el último borrador, y **se niega** si tiene violaciones y quedan intentos (máx. 3), así el guardrail "validar antes de proponer" está en el código y no solo en el prompt.
- **Bidón** (`jerrycan_l`): suma autonomía en el validador. Es una de las opciones del hueco de nafta (F-03).
- El borrador lleva la geometría de la ruta muestreada cada ~2 km para el mapa.

## Consecuencias

- Ningún número del plan pasa por el texto del LLM: se cumple ADR-0004 por construcción.
- `estimate_costs` y `validate_plan` no son tools que el LLM llame directamente; en la evaluación la selección de tools se mide sobre `build_plan`.
- Precios de nafta y alojamiento fijos por variable de entorno hasta integrar datos.gob.ar (ADR-0010).
