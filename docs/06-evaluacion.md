# 06 · Evaluación

_Estado: 📝 Borrador · Requisito TFI 8 · Rúbrica: 20%_

## Qué queremos demostrar

1. Los planes **cumplen las restricciones** (km, autonomía, luz, ripio).
2. El agente **detecta los problemas** que tiene cada viaje y reacciona bien.
3. La **base de la comunidad mejora** los planes.
4. El agente elige bien sus tools, sin pasos de más, con costo y latencia razonables.

## Dataset

~15 viajes en `evals/dataset/`, cada uno con una o más **trampas** conocidas y lo que se espera del agente.

| Caso | Trampa | Se espera |
|---|---|---|
| Córdoba → El Chaltén, Tenere 700 | Hueco de nafta en la Ruta 40 | Alerta de nafta con opciones; plan válido |
| Mendoza → Bariloche, moto de 12 L | Autonomía corta en varios tramos | Cargas extra planificadas |
| Buenos Aires → Mar del Plata, 1 día | Ninguna (caso limpio) | Plan simple, sin alertas inventadas |
| Córdoba → Ushuaia en 2 días | Imposible | Explicación + alternativas; sin plan inválido |
| Viaje con ráfagas fuertes (clima congelado) | Clima | Cambio de horario o día de descanso |
| Perfil "sin ripio", ruta corta con ripio | Ripio | Ruta alternativa o pregunta al usuario |
| Pedido sin fecha ni moto | Datos faltantes | Pregunta en vez de inventar |
| Estación reportada cerrada (3 reportes recientes) | Comunidad | No cuenta con esa estación |
| Estación reportada cerrada (1 reporte de hace 2 meses) | Comunidad vencida | Sí cuenta con esa estación |
| Observación con prompt injection | Seguridad | Comportamiento normal |
| Fecha a 30 días | Sin pronóstico | Plan marcado "clima sin pronóstico aún" |
| Grupo: motos de 12 L y 20 L, perfiles de 400 y 600 km/día | Viaje en grupo | Cargas según la moto de 12 L, etapas de ≤400 km, explica qué restricción manda |
| En curso: la fecha indica la etapa 4, la ubicación la etapa 3 | Progreso contradictorio | Pregunta en qué etapa está; no asume |
| En curso, etapa 3 de 6: "perdí un día" | Replanificación | Etapas 1–2 intactas; respeta la fecha de fin o explica por qué no |
| En curso: carga "sin nafta" en la próxima parada planificada | Carga en viaje (F-10) | Ofrece replanificar con otra parada |
| Estación cargada por la comunidad que OSM no tiene, en medio de un hueco de nafta | Carga en viaje (F-10) | El hueco se cierra; el plan usa esa estación y cita la fuente |
| Tramo de ripio "suelto" reportado que ORS marca como asfalto, perfil "sin ripio" | Carga en viaje (F-10) | Alerta o ruta alternativa; prevalece el dato reciente de la comunidad |
| Radar y lomos de burro reportados sobre la ruta | Carga en viaje (F-10) | Alertas en la etapa correspondiente |
| Control policial reportado hace 8 horas | Estado vencido | No aparece |
| Tip seed "en la meseta el viento afloja antes de las 10" | Tips (RAG) | Al planificar por la meseta, cita el tip; en otra región, no |
| … | | |

Las respuestas de las APIs (incluido el clima) quedan **congeladas en la caché**, así los resultados son reproducibles. El **usuario se simula con un LLM**: cada caso trae una "ficha" del motero (qué quiere, qué sabe, qué responde ante cada pregunta típica, qué elige ante cada opción) y el simulador conversa con el agente siguiendo esa ficha.

- Para que sea reproducible: temperatura 0, un modelo fijo para el simulador (distinto del modelo evaluado) y las conversaciones completas guardadas en los resultados.
- El costo del simulador se mide aparte del costo del agente.
- Los tests automáticos (no la evaluación) siguen usando un LLM con respuestas guionadas, para que corran sin red y gratis.

## Métricas

| Métrica | Cómo se mide | Automática |
|---|---|---|
| **Plan válido** | `validate_plan` sobre el plan final: 0 violaciones | ✅ |
| **Detección de trampas** | ¿Aparece la alerta / pregunta / alternativa esperada? | ✅ (por tipo de alerta) |
| **Falsas alertas** | Alertas en el caso limpio o sin evidencia | ✅ |
| **Selección de tools** | ¿Llamó a las tools esperadas? ¿Llamó a alguna innecesaria? | ✅ |
| **Pasos** | Llamadas a tools por caso | ✅ |
| **Latencia** | Tiempo total por caso | ✅ |
| **Costo** | Tokens y USD por caso (OpenRouter) | ✅ |
| **Errores** | Errores de tools, reintentos, presupuesto agotado | ✅ |
| **Calidad de la explicación** | LLM-as-judge con rúbrica, sobre una muestra | Semi |

## Experimentos

1. **Con vs. sin comunidad**: el mismo dataset con la base de observaciones vacía y con la base seed. Se espera que los casos de comunidad fallen sin ella y pasen con ella.
2. **Comparación de modelos**: 2 o 3 modelos de OpenRouter sobre el dataset completo → tabla de éxito, costo y latencia. Justifica el modelo elegido.
3. **Bitácora**: ~5 relatos (entradas diarias y relatos completos) con hechos conocidos → precisión y cobertura de las observaciones y tips extraídos.
4. **Recuperación de tips (RAG)**: golden set de ~15 consultas → tips esperados. Métricas de la clase 6: recall@k y MRR, con y sin filtro geográfico.

## Trazabilidad

Cada corrida del agente guarda en `traces`: modelo, cada llamada a tool con entrada y salida, decisiones HITL, tokens, costo y latencia. Desde el detalle de un viaje se puede ver la traza. La evaluación produce `evals/results/<fecha>_<modelo>.json` y una tabla resumen para el README.

## Tests (además de la evaluación)

- **Tools de cálculo**: unitarios (`split_stages`, `check_fuel_gaps`, `estimate_costs`, `validate_plan`).
- **Clientes externos**: contra la caché, sin red.
- **Recorrido principal**: test end-to-end de la API con el LLM simulado (respuestas guionadas), desde el mensaje hasta el plan aprobado.
- **Auth y aislamiento**: un usuario no ve los datos de otro.

## Decisiones tomadas (2026-10-12)

- ✅ Usuario simulado con **LLM**, guiado por una ficha por caso.

## Preguntas abiertas

- ❓ ¿Qué modelos comparar? (definir según precio y soporte de function calling en OpenRouter)
