# ADR-0015 · Modelo de datos de la comunidad: lugares, estados y tramos

- **Fecha:** 2026-10-12
- **Estado:** Aceptada · Refina [ADR-0005](0005-base-de-conocimiento-comunitaria.md)

## Contexto

Se definió que durante el viaje el motero cargue puntos de interés, estaciones, alojamientos, paradas moteras, radares, lomos, baches, tramos de ripio, lugares para comer, puntos turísticos y notas ([F-10](../funcionalidades/F-10-reportes-en-vivo.md)), y que esa data alimente las decisiones del agente. El modelo de "observaciones" genérico de ADR-0005 no distingue cosas que se comportan muy distinto: una estación existe por años, que "no tiene nafta" dura días, un control policial dura horas y un tramo de ripio tiene inicio y fin.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| Una sola tabla de observaciones genérica | Simple | Mezcla entidades que persisten con estados que vencen; duplica estaciones; los tramos no entran en un punto |
| **Lugares + reportes sobre lugares + peligros + tramos** | Cada clase con su ciclo de vida; un lugar acumula confirmaciones en vez de duplicarse; los tramos son líneas | Más tablas |

## Decisión

| Clase | Tabla | Ejemplos | Ciclo de vida |
|---|---|---|---|
| **Lugar** | `places` + `place_reports` | Estación, hotel, camping, parada motera, comida, gomería, punto turístico, radar fijo, lomo de burro | El lugar persiste; cada reporte (alta, confirmación, estado, baja) tiene fecha y vencimiento. La confianza sale de los reportes |
| **Estado / peligro puntual** | `hazards` (+ estados en `place_reports`) | Sin nafta, cerrado, bache, control policial, animales sueltos | Vence en horas o días |
| **Tramo** | `segments` (línea PostGIS) | Ripio (con estado), obra/desvío, tramo peligroso | Se abre y se cierra en viaje; el estado vence |
| **Nota** | `tips` (pgvector) | Texto libre con ubicación | Ver [ADR-0012](0012-embeddings-para-tips.md) |

Reglas comunes de ADR-0005 que se mantienen: no se pisa información (se acumulan reportes), consenso entre autores distintos, recencia, vencimiento por categoría, conflictos con OSM/ORS informados explícitamente, texto de usuarios tratado como dato no confiable.

Antes de crear un lugar se busca uno de la misma categoría a menos de ~150 m: si existe, la carga se convierte en confirmación o actualización de estado.

## Consecuencias

- La base de la comunidad es la fuente principal de datos frescos para el agente, no un complemento.
- `get_community_knowledge` devuelve las tres clases filtradas por cercanía a la ruta y vigencia.
- Las cargas en viaje son idempotentes (id generado en el celular) para soportar la sincronización sin señal.
- El catálogo de categorías y vidas útiles vive en F-10 y es configuración, no código disperso.
