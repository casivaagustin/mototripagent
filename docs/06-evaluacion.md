# 06 · Evaluación

_Estado: ✅ Implementada · Requisito TFI 8 · Rúbrica: 20%_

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

## Cómo se corre

```bash
cd api && uv run python ../evals/run.py --model openai/gpt-4.1-mini            # 19 casos
cd api && uv run python ../evals/run.py --model openai/gpt-4.1-mini --sin-comunidad --cases a,b
cd api && uv run python ../evals/run.py --rag                                   # recuperación de tips
```

Base aparte (`moto_eval`), Overpass deshabilitado a propósito (inestable, [ADR-0021](decisiones/0021-estaciones-dataset-energia.md)) y cada caso arma su propio estado de la comunidad. Los chequeos son determinísticos por caso (`evals/dataset/cases.json`); cada resultado guarda la conversación completa, las tools usadas, tokens, costo y las violaciones del último borrador.

### Resultados (2026-11-03, `evals/results/`)

Dataset de 19 casos, usuario simulado con `mistralai/mistral-small-3.2-24b-instruct`, temperatura 0, APIs congeladas en `evals/cache`, fecha fija `EVAL_TODAY=2026-11-03`. Mismo código para los tres modelos.

**Comparación de modelos**

| Modelo | Detección de trampas | Planes válidos | Pasos promedio | Latencia promedio | Costo (19 casos) | Errores |
|---|---|---|---|---|---|---|
| `qwen/qwen3-235b-a22b-2507` (**elegido**) | **0,84** (16/19) | 5/5 | 13,5 | 94 s | **US$ 0,15** | 0 |
| `openai/gpt-4.1-mini` | 0,79 (15/19) | 4/5 | 7,8 | 25 s | US$ 0,31 | 0 |
| `google/gemini-2.5-flash` | 0,63 (12/19) | 3/5 | 6,1 | **18 s** | US$ 0,23 | 0 |

**Elección:** `qwen/qwen3-235b-a22b-2507` por defecto: detecta más trampas (16/19), todos sus planes propuestos son válidos y es el más barato. El costo es la latencia (~94 s por caso contra 25 s de gpt-4.1-mini, y el doble de pasos): se acepta porque el plan se arma una vez y el chat muestra en vivo qué está haciendo el agente. Para priorizar velocidad, `LLM_MODEL=openai/gpt-4.1-mini` sin tocar código.

**Con vs. sin comunidad** (gpt-4.1-mini, los 5 casos que dependen de datos de usuarios): **0/5 sin la base** contra **4/5 con la base** (cierre del hueco con la YPF de Tres Lagos, estación cerrada con consenso, sin nafta en la parada en curso, radares y lomos, tip de la meseta). Sin la comunidad el plan es válido pero no sabe nada de lo que pasa hoy en la ruta.

**Recuperación de tips (RAG)** — 15 tips, golden set de 17 consultas:

| Modo | Consultas | Recall@3 | MRR |
|---|---|---|---|
| Sin filtro geográfico | 15 | 0,93 | 0,87 |
| Con filtro a la ruta | 2 | 1,00 | 1,00 |

Un tip de otra región no aparece al planificar una ruta que no pasa por ahí (Buenos Aires → Mar del Plata no trae el de la meseta).

**Lo que aprendimos iterando** (cada fallo se miró en la conversación guardada, no solo en la métrica):

- Los modelos chicos **calculan bien pero no siempre avisan**: el bidón quedaba en el plan sin alerta, las ráfagas en el texto pero no como alerta, el ripio sin la etapa correcta. Se resolvió haciendo que el código garantice las alertas de hechos calculados ([ADR-0022](decisiones/0022-alertas-de-hechos-garantizadas.md)): la detección de gpt-4.1-mini pasó de 0,74 (primera corrida, con 3 casos rotos por el runner) a 0,79.
- `split_stages` ofrecía pueblos solo cerca del corte parejo: en Puerto San Julián → El Chaltén el corte caía entre Piedra Buena y Tres Lagos y el agente se quedaba preguntando. Ahora ofrece todos los pueblos con nafta alcanzables ese día.
- En viaje, la ruta del plan no estaba cargada y `get_community_knowledge` fallaba hasta recalcular: ahora se precarga.
- Variabilidad: aun con temperatura 0 las corridas no son idénticas (los casos que fallan cambian entre corridas, ±1–2 casos). Los números de arriba son de una corrida completa por modelo.

**Casos que siguen fallando**

- `en_viaje_perdi_un_dia` (los 3 modelos): replanificar "perdí un día" respetando la fecha de fin es el caso más difícil; los modelos confunden días restantes con días totales. El código ya lo frena con errores explícitos (`days` totales, `keep_stages`), pero los modelos no siempre se recuperan en los 3 intentos. La ficha del usuario simulado se completó con la duración total del viaje para la próxima corrida.
- Selección de tools no determinística: a veces no llaman `search_tips` o `split_stages` aunque el resultado final sea correcto.

## Decisiones tomadas (2026-10-12)

- ✅ Usuario simulado con **LLM**, guiado por una ficha por caso.

## Preguntas abiertas

- ✅ Modelos comparados: gpt-4.1-mini, gemini-2.5-flash y qwen3-235b (precio bajo y soporte de tools en OpenRouter).
