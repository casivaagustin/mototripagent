# ADR-0021 · Estaciones de servicio: dataset de Energía como base, OSM como complemento

- **Fecha:** 2026-11-02
- **Estado:** Aceptada

## Contexto

`check_fuel_gaps` depende de saber dónde hay estaciones. El 2026-11-02 Overpass (servidor principal y mirrors) respondió 502/504 o devolvió 0 elementos sin error durante horas. El master plan ya preveía como fallback el dataset de estaciones de la Secretaría de Energía.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| Solo Overpass | Más cobertura en pueblos chicos (Tres Lagos, El Chaltén, Bajo Caracoles) | Inestable; un viaje largo son ~18 consultas |
| Solo dataset de Energía | Un CSV nacional (~9 MB, se actualiza a diario), 4.600 estaciones con coordenadas, bandera y **precio**; filtrar una ruta tarda ~1,5 s | Le faltan algunas estaciones remotas de Patagonia |
| **Energía como base + Overpass como complemento** | Siempre hay datos; si Overpass responde, suma lo que falta | Dos fuentes que deduplicar |

## Decisión

- `energia.along_route` es la fuente base: el CSV se baja una vez por día a la caché y se filtra localmente con una grilla (`geo.near_route`).
- Overpass se consulta después, con **falla rápida** (timeout 60 s, un reintento). Si falla, el plan sigue con Energía y las tools le pasan al LLM un `aviso` ("fuentes sin respuesta: osm; puede haber nafta que no aparece") para que lo diga en el plan.
- Si las dos fuentes tienen la misma estación (a menos de 0,5 km sobre la ruta), queda la oficial porque trae precio.
- **Precio de la nafta:** la mediana del precio de súper de las estaciones de la ruta, en lugar del valor fijo (`FUEL_PRICE_ARS` queda como fallback). Cumple la parte de datos.gob.ar de ADR-0010.

## Consecuencias

- Los huecos de nafta pueden **sobreestimarse** si Overpass no respondió y la estación remota no está en el dataset oficial. Es el lado seguro: el agente avisa de más, nunca cuenta con una estación que no existe. Las cargas de la comunidad (F-10) cierran estos huecos.
- Córdoba → El Chaltén (Tenere 700, 282 km útiles): con datos de Energía aparece un hueco de 340 km entre Piedra Buena y El Chaltén, así que la demo de F-03 muestra la alerta de nafta.
- **Actualización (2026-12-22):** la dirección del CSV cambia en cada publicación, así que se pide al catálogo de datos.energia.gob.ar. El sitio no responde desde afuera del país: en producción, `python -m scripts.precios_nafta` corre una vez por semana en una máquina en Argentina y copia el archivo al servidor.
