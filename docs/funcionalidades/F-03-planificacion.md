# F-03 · Planificación de viaje conversacional

**Estado:** ✔️ Implementada · **Casos de uso:** UC-03, UC-08 · **Requisitos TFI:** capacidad agéntica (1), skill (2), integración externa (5)

## Objetivo

A partir de un pedido en lenguaje natural, producir un **plan de viaje por etapas** que respete las restricciones del motero y de su moto, con alertas y opciones cuando hay un problema. Es el **flujo principal de la demo**.

## Entrada

Conversación libre. El agente necesita, como mínimo: origen, destino, fecha de salida, días disponibles, moto. Lo que falte lo pregunta; lo que esté en el perfil no lo pregunta.

## Salida: el plan

| Nivel | Contenido |
|---|---|
| **Viaje** | Origen, destino, fechas, moto, km totales, costo total estimado, alertas generales |
| **Etapa (día)** | Desde / hasta, km, horas de manejo estimadas, hora de salida sugerida, superficie (% ripio), paradas de carga, lugar de pernocte sugerido, clima esperado por tramo, costo de la etapa, alertas |
| **Alerta** | Tipo (nafta / clima / noche / ripio / sin datos), severidad, explicación, evidencia (qué tool la respalda), opciones propuestas |

## Decisiones del agente

Lo que hace que esto sea un agente y no un pipeline fijo:

| Situación | Qué decide el agente |
|---|---|
| Faltan datos | Qué preguntar y qué inferir del perfil |
| Corte de días | Dónde terminar cada etapa: respeta km y horas máximas, llega con luz, y busca un punto con alojamiento y nafta |
| Hueco de nafta (tramo sin estaciones mayor a la autonomía útil) | Desviar a otra estación, sugerir bidón, o partir la etapa en otro lugar. Si las opciones tienen costos distintos, se las ofrece al usuario |
| Observación de la comunidad contradice a OSM ("estación cerrada") | No contar con ese dato y avisar con la fuente y la fecha del reporte |
| Mal clima en un tramo | Adelantar la salida, sugerir día de descanso o ruta alternativa |
| Dilema real (ruta corta con ripio vs. larga por asfalto) | Preguntar al usuario en vez de decidir solo |
| Pedido imposible | Explicar por qué y proponer alternativas (más días, otro destino) |
| Una API falla | Seguir con lo que sí puede verificar y marcar qué quedó sin verificar |

## Tools que usa

`geocode`, `get_route`, `split_stages`, `find_along_route`, `check_fuel_gaps`, `get_community_knowledge`, `search_tips`, `get_weather`, `estimate_costs`, `get_rider_profile`, `validate_plan`, `propose_plan` — detalle en [05 · Arquitectura](../05-arquitectura.md#tools).

## Reglas

- **El LLM no hace cuentas.** Distancias, autonomía, tiempos y costos salen de tools determinísticas. El LLM decide qué consultar y explica.
- Antes de presentar un plan, **siempre** pasa por `validate_plan`. Si falla, el agente corrige (máximo 3 intentos); si no puede, presenta el plan marcando qué regla no cumple y por qué.
- Cada alerta tiene evidencia (la salida de una tool). Sin evidencia, no hay alerta.
- Presupuesto de pasos del loop: propuesto ~25 llamadas a tools por turno; si se agota, presenta lo que tiene y avisa.
- La respuesta se transmite en streaming: texto y eventos de tools ("buscando estaciones entre X e Y…").

## Validador de planes (`validate_plan`)

| Regla | Condición |
|---|---|
| Km por día | Ninguna etapa supera el máximo del perfil |
| Horas de manejo | Ninguna etapa supera el máximo del perfil |
| Autonomía | Ningún tramo entre cargas supera la autonomía útil |
| Luz | Ninguna etapa termina después del atardecer (si el perfil no permite rodar de noche) |
| Ripio | Respeta la tolerancia del perfil, o hay una alerta explícita aceptada |
| Consistencia | Las etapas son contiguas y suman el recorrido total |
| Días | No hay más etapas que los días pedidos |

El mismo validador es la métrica principal de la evaluación.

## Criterios de aceptación

- [ ] Córdoba → El Chaltén, 6 días, Tenere 700, máximo 550 km/día: plan con 6 etapas válidas y alerta de nafta en la Ruta 40 con al menos 2 opciones.
- [ ] Con un reporte de la comunidad "estación X cerrada", el plan no cuenta con X y lo dice.
- [ ] Un pedido imposible no produce un plan inválido: produce una explicación y alternativas.
- [ ] Si se corta la red a mitad de un turno, al reabrir el viaje se retoma desde el último checkpoint (UC-08).
- [ ] Ningún número del plan (km, litros, $) sale del texto del LLM: todos se trazan a una tool.

## Relación con otras funcionalidades

- **Viajes en grupo** ([F-12](F-12-viajes-en-grupo.md)): mismo flujo, con las restricciones más estrictas del grupo.
- **Replanificación** ([F-11](F-11-replanificacion.md)): mismo flujo, aplicado solo a las etapas que faltan.
- **Tips** ([F-09](F-09-tips-rag.md)): el agente también usa `search_tips` al planificar cada etapa.

## Fuera de alcance

Pasos fronterizos y trámites aduaneros, tráfico.

## Preguntas abiertas

- ✅ Velocidad por tipo de camino: asfalto 75 km/h, ripio 40 km/h, más 1 h de paradas cada 3 h de manejo (la llegada con luz se mide con paradas).
- ❓ ¿Cómo se estima el costo de alojamiento: tabla fija por categoría y región?
- ❓ Umbrales de clima (viento, ráfagas, lluvia, temperatura) → van en la skill; definir valores.
