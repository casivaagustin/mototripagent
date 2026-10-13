# ADR-0016 · Cargas en viaje sin señal

- **Fecha:** 2026-10-12
- **Estado:** Aceptada

## Contexto

La carga de puntos y tramos durante el viaje ([F-10](../funcionalidades/F-10-reportes-en-vivo.md)) es la fuente principal de datos de la comunidad, y se usa justamente en rutas donde hay cientos de km sin cobertura (Patagonia, Ruta 40).

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| Solo con señal | Simple | Se pierde la carga donde más importa |
| **Cola local + sincronización automática** | Se carga siempre; poco código en el frontend | Deduplicación diferida al sincronizar |
| App offline completa (mapas, planes y consulta offline) | Experiencia completa | Mucho trabajo; fuera del alcance de 4 semanas |

## Decisión

Las cargas se guardan en IndexedDB en el celular y se envían en lote a `POST /trips/{id}/captures` cuando vuelve la señal. Cada carga tiene un id (UUID) generado en el celular, así el envío es idempotente. La hora y la ubicación son las del momento de la carga. Sin mapas offline.

## Consecuencias

- La pantalla "En viaje" muestra las cargas pendientes de sincronizar.
- La consulta "¿es este punto?" solo funciona con señal; sin señal, la deduplicación se hace en el servidor al sincronizar.
- Fuera de v1: fotos, mapas offline, traza GPS.
