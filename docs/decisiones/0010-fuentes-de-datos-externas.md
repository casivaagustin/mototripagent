# ADR-0010 · Fuentes de datos externas

- **Fecha:** 2026-10-12
- **Estado:** Propuesta (❓ validar cobertura de OSM en la semana 1)

## Contexto

El plan necesita rutas con tipo de superficie, estaciones de servicio, alojamiento, clima por hora y precios de combustible. Tienen que ser gratuitas y estables.

## Decisión

| Necesidad | Fuente | Por qué |
|---|---|---|
| Rutas, superficie, geocoding | **OpenRouteService** | Devuelve superficie por tramo (detecta ripio); plan gratis con key |
| Estaciones y alojamiento | **Overpass (OpenStreetMap)** | Sin key; datos abiertos |
| Clima por hora, amanecer y atardecer | **Open-Meteo** | Sin key; pronóstico horario |
| Precios de combustible | **datos.gob.ar** (Secretaría de Energía) | Oficial y por estación |

## Consecuencias

- Riesgo principal: estaciones faltantes en OSM en zonas remotas. Plan B: el dataset de estaciones de la Secretaría de Energía, que trae ubicación. Validar antes de seguir.
- Open-Meteo pronostica hasta ~16 días: más allá, el plan lo marca.
- Atribución de OSM requerida en el mapa.
