# F-10 · Carga de puntos y tramos durante el viaje

**Estado:** ✔️ Implementada · **Prioridad:** Alta (fundamental) · **Casos de uso:** UC-10 · **Requisito TFI:** memoria (3) · **Decisión:** [ADR-0015](../decisiones/0015-modelo-de-datos-de-la-comunidad.md)

## Objetivo

Que durante el viaje el motero cargue, en dos toques, lo que encuentra en la ruta: estaciones, alojamientos, paradas moteras, radares, baches, tramos de ripio, lugares para comer, puntos turísticos, notas. **Con esa data se alimenta al agente para tomar decisiones**: es la fuente principal de la base de la comunidad, más rica y más fresca que los datos públicos.

## Catálogo

Tres clases de dato, porque se comportan distinto ([ADR-0015](../decisiones/0015-modelo-de-datos-de-la-comunidad.md)):

### 1. Lugares (un punto que existe; dura mucho)

| Categoría | Atributos rápidos (opcionales) | Vida útil sin confirmar | Cómo lo usa el agente |
|---|---|---|---|
| ⛽ Estación de servicio | Combustibles (súper / premium / diésel), tarjeta sí/no, 24 h sí/no, baño | 1 año | **Autonomía**: estaciones que OSM no tiene |
| 🏨 Hotel / hostel / cabañas | Cochera para motos, precio aproximado | 1 año | **Corte de etapas** y pernocte; costo |
| ⛺ Camping | Servicios (agua, luz, duchas), precio | 1 año | Corte de etapas y pernocte; costo |
| 🏍️ Parada motera | — | 1 año | Paradas sugeridas, descansos |
| 🍽️ Lugar para comer | Rango de precio | 1 año | Parada de almuerzo según horario |
| 🔧 Gomería / taller | Atiende motos sí/no | 1 año | Alertas de tramos largos sin asistencia |
| 📸 Punto turístico / mirador | — | Sin vencimiento | Sugerencias y desvíos opcionales |
| 📷 Radar fijo | **Velocidad máxima (obligatoria)** | 1 año | Alerta en la etapa con la velocidad |
| 〰️ Lomo de burro / reductor | — | 1 año | Alerta en la etapa |

### 2. Estados (algo que pasa ahora en un lugar o punto; dura poco)

| Categoría | Ejemplo | Vida útil |
|---|---|---|
| Estado de un lugar | "Sin nafta", "solo súper", "cerrado", "cerrado de noche" | 3–14 días según el estado |
| 🕳️ Bache / pozo | — | 30 días |
| 📷 Radar móvil | **Velocidad máxima (obligatoria)** — "radar móvil a 80 en el km 412" | 6 horas |
| 🚓 Control policial | — | 6 horas |
| ⚠️ Peligro puntual | Animales sueltos, piedras, árbol caído | 2 días |

### 3. Tramos (algo que tiene inicio y fin)

| Categoría | Atributos | Vida útil | Cómo lo usa el agente |
|---|---|---|---|
| 🪨 Ripio | Estado: bueno / suelto / serrucho / barro | 60 días (el estado), el tramo en sí más | **Superficie real**: corrige lo que dice OpenRouteService; alerta según la tolerancia del perfil y la moto |
| 🚧 Obra / desvío | — | 30 días | Tiempo extra, alerta |
| 🌬️ Tramo peligroso | Viento, curvas, niebla | 1 año | Alerta en la etapa |

### 4. Notas

Texto libre con ubicación ("acá el viento pega de costado fuerte a la tarde"). Se guardan como **tips** y se recuperan con búsqueda semántica ([F-09](F-09-tips-rag.md)).

## Cómo se carga

Pantalla **"En viaje"**, pensada para el celular y para cargar **detenido** (nunca manejando):

1. Botón grande **＋** → grilla de categorías con íconos grandes (se usa con guantes).
2. Al tocar una categoría se toma la **ubicación del GPS** del celular.
3. Si ya existe un punto de la misma categoría a menos de ~150 m: _"¿Es la YPF de Tres Lagos?"_ → **confirmar** (suma consenso y renueva la vigencia), **actualizar estado** ("hoy sin nafta") o **es otro**.
4. Opcional: nombre, atributos rápidos (chips), nota corta (teclado o dictado).
5. Guardar. **Dos toques en el caso mínimo** (＋ → categoría). Excepción: los radares piden **fijo o móvil** y la **velocidad máxima**, que son obligatorios.

**Tramos:** _"Empieza ripio"_ deja un tramo abierto, visible arriba de la pantalla (_"Ripio en curso · 12 km · tocar para terminar"_). _"Termina ripio"_ lo cierra. Si queda abierto al final del día, la bitácora pregunta dónde terminó.

**Geometría del tramo:** es la **porción de la ruta planificada** entre el punto de inicio y el de fin. Si el viaje no tiene plan, o los puntos quedan lejos de la ruta, se usa la línea recta entre ambos. No se graba la traza GPS (menos batería y menos complejidad).

**Sin LLM en la carga.** Es un formulario: rápido, determinístico, sin costo. Como lo carga el propio motero, no hace falta la confirmación HITL de los datos que extrae el agente (F-06).

## Sin señal

En la Patagonia hay cientos de km sin señal. Las cargas se guardan en el celular (IndexedDB del navegador) y se **sincronizan solas** al recuperar señal, con la hora y la ubicación del momento de la carga ([ADR-0016](../decisiones/0016-cargas-sin-senal.md)).

- La pantalla muestra cuántas cargas están pendientes de sincronizar.
- Cada carga lleva un id generado en el celular: reintentar no duplica.
- Sin señal no se puede consultar "¿es este punto?" contra el servidor: la carga se guarda igual y la deduplicación se resuelve al sincronizar (si hay un punto igual cerca, se convierte en confirmación).
- No incluye mapas offline.

## Cómo se cierra el ciclo con la bitácora y el agente

- Todo lo cargado en el día aparece en la **bitácora** de esa etapa ([F-06](F-06-comunidad-debrief.md)). El agente puede completar: _"Marcaste una estación en Gobernador Gregores, ¿qué combustibles tenía?"_.
- **Verificación de la comunidad:** en la bitácora del día, el agente pregunta por puntos de otros usuarios que el motero pasó y tienen poca confianza o están por vencer: _"Pasaste por un radar reportado hace 8 meses en la RN 3 km 1520, ¿seguía ahí?"_. Así la base se mantiene viva.
- Si una carga afecta el plan en curso (estación sin nafta en una parada planificada, ripio no previsto), el agente ofrece **replanificar** ([F-11](F-11-replanificacion.md)).

## Cómo influye en las decisiones del agente

| Dato de la comunidad | Decisión que cambia |
|---|---|
| Estación nueva o "sin nafta" | Cálculo de huecos de nafta, paradas de carga |
| Hotel, camping, parada motera | Dónde cortar cada etapa |
| Tramo de ripio y su estado | Superficie real del tramo, ruta alternativa, alerta según moto y perfil |
| Radar, lomos, baches, peligros | Alertas en la etapa |
| Obra / desvío | Tiempo extra en la etapa |
| Lugar para comer, punto turístico | Paradas y desvíos sugeridos |
| Notas | Contexto citado en el plan (vía RAG) |

Cuando el dato de la comunidad contradice a OSM u OpenRouteService, el agente no elige en silencio: lo informa con la fuente, la cantidad de reportes y la fecha.

## Reglas

- Ubicación obligatoria (GPS, o elegida en el mapa si el GPS no está disponible).
- Un usuario puede confirmar un punto ajeno, pero no el propio, para no inflar el consenso.
- El texto libre (nombre, nota) es dato no confiable para el LLM (igual que F-06).
- Se muestra el alias del autor, nunca el email.
- Coordenadas dentro de Argentina.

## Criterios de aceptación

- [ ] Cargar una estación toma 2 toques en el caso mínimo y guarda la ubicación del GPS.
- [ ] Cargar una categoría cerca de un punto existente del mismo tipo ofrece confirmar o actualizar en vez de duplicar.
- [ ] "Empieza ripio" + "Termina ripio" crean un tramo con su geometría.
- [ ] Sin conexión, la carga queda pendiente y se sincroniza al volver la señal, con la hora original.
- [ ] Una estación cargada por la comunidad que OSM no tiene cierra un hueco de nafta en un plan nuevo.
- [ ] Un tramo de ripio reportado (sin que ORS lo marque) genera alerta para un perfil "sin ripio".
- [ ] Un control policial o un radar móvil deja de aparecer a las 6 horas.
- [ ] No se puede guardar un radar sin indicar fijo/móvil y velocidad.

## Preguntas abiertas


## Decisiones tomadas (2026-10-12)

- ✅ **Sin señal:** cola local con sincronización automática, en v1. Sin mapas offline ([ADR-0016](../decisiones/0016-cargas-sin-senal.md)).
- ✅ **Geometría del ripio:** porción de la ruta planificada entre inicio y fin; línea recta si no hay plan.
- ✅ **Fotos:** fuera de v1.
- ✅ **Radares:** se indica si es **fijo** (lugar, dura 1 año) o **móvil** (estado, dura 6 h), con la **velocidad máxima obligatoria**. El agente incluye la velocidad en la alerta de la etapa.

## Fuera de alcance

Fotos en la carga, mapas offline, grabación de la traza GPS.
