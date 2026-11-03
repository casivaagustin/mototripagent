# ADR-0022 · Las alertas que salen de hechos calculados las garantiza el código

- **Fecha:** 2026-11-03
- **Estado:** Aceptada · Complementa [ADR-0004](0004-llm-decide-codigo-calcula.md) y [ADR-0019](0019-build-plan-y-estado-del-grafo.md)

## Contexto

En las corridas reales (gpt-4.1-mini, navegador y evaluación) el agente calculaba bien, pero a veces **no avisaba**: el plan cerraba un hueco de nafta con un bidón sin decirlo, mencionaba las ráfagas en el texto sin generar la alerta, o no marcaba "sin pronóstico" en un viaje a 30 días. También pasaba que el LLM preguntaba "¿querés que te lo proponga?" en lugar de proponer, o que la alerta de ripio no tenía la etapa correcta y el plan nunca llegaba a la aprobación.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| Reforzar el prompt (skill) | Sin código | Probado: los modelos chicos lo siguen a medias; no es verificable |
| **El código agrega la alerta del hecho si el LLM no la puso** | Determinístico, testeable; el LLM sigue redactando y eligiendo las opciones | Dos fuentes de alertas (se deduplican por tipo y etapa) |

## Decisión

`build_plan` agrega, solo si el LLM no lo hizo para esa etapa:

| Hecho calculado | Alerta |
|---|---|
| Hueco de nafta que solo cierra con bidón | `nafta` crítica con los litros y las alternativas (bidón, desvío, cortar la etapa) |
| Ripio fuera de la tolerancia | `ripio` con opciones; el motero la acepta al aprobar |
| Pronóstico sobre los umbrales de la skill (ráfagas > 60, viento > 40, lluvia, < 5 °C) | `clima` con opciones (salir antes, descanso, ruta alternativa) |
| Etapas fuera del horizonte del pronóstico | `sin_datos` |

Y el grafo garantiza el HITL: un borrador válido sin proponer va a la aprobación aunque el LLM no llame a `propose_plan`.

## Consecuencias

- La detección de trampas deja de depender de que el modelo "se acuerde" de avisar: la evaluación mide la decisión y la explicación del agente sobre una base de alertas correctas.
- El LLM sigue siendo quien decide cortes, opciones y cómo explicarlo; puede escribir sus propias alertas y el código no las duplica.
