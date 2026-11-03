# ADR-0020 · Ruteo sin OpenRouteService: OSRM + Valhalla + Nominatim

- **Fecha:** 2026-11-02
- **Estado:** Aceptada (reemplaza a OpenRouteService en ADR-0010)

## Contexto

OpenRouteService está fuera de servicio (incidente de seguridad) a 6 días de la entrega. Necesitamos geocoding, ruta y **superficie del camino** (para la regla de ripio) sin depender de él.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| GraphHopper (API) | Ruta + superficie en una llamada | Requiere key y cuenta; cuota diaria baja |
| Valhalla público (FOSSGIS) para todo | Sin key, perfil `motorcycle`, superficie vía `trace_attributes` | Tope de **1500 km** por ruta: Córdoba → El Chaltén (~2700 km) no entra |
| **OSRM público + Valhalla `trace_attributes` + Nominatim** | Sin key; OSRM no tiene tope de distancia; Valhalla da `unpaved` por tramo | Tres servicios; políticas de uso de ~1 pedido/s; perfil de auto en OSRM |

## Decisión

- **Geocoding:** Nominatim (`countrycodes=ar`), 1 pedido/s.
- **Ruta:** OSRM público (`router.project-osrm.org`, perfil `driving`).
- **Superficie:** Valhalla público `trace_attributes` (`edge.unpaved`) en tramos de ~300 km.
- **POIs (Overpass):** consultas por **bbox en tramos de ~150 km** y filtro de distancia local. Con polilíneas `around` largas Overpass devuelve 0 elementos sin error (verificado: 92 puntos → 108 estaciones; 241 puntos → 0).
- Todos los clientes mandan un `User-Agent` identificable, respetan un intervalo mínimo entre llamadas, reintentan ante 429/5xx y no cachean respuestas con error.

## Consecuencias

- No hace falta ninguna key para rutas: solo `OPENROUTER_API_KEY`.
- La primera planificación de un viaje largo es lenta (decenas de pedidos con pausa); después queda en la caché (ADR-0009). Para la demo y la evaluación se precalienta la caché.
- Las horas de manejo salen del perfil de auto de OSRM (sin diferencia relevante en rutas argentinas).
- Los servidores públicos son "best effort": si la demo depende de ellos, correr en `CACHE_MODE=cached` con la caché llena.
