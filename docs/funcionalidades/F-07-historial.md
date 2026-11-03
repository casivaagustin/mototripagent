# F-07 · Historial de viajes

**Estado:** ✔️ Implementada · **Casos de uso:** UC-07, UC-08

## Objetivo

Que el motero vea y retome sus viajes.

## Funcionalidad

- Lista de viajes propios con estado, fechas, origen/destino y km.
- Incluye los viajes en grupo de los que el usuario es miembro ([F-12](F-12-viajes-en-grupo.md)).
- Detalle: plan, mapa, conversación completa, decisiones HITL, **versiones del plan** ([F-11](F-11-replanificacion.md)) y observaciones reportadas.
- Abrir un viaje en *borrador* o *esperando_aprobacion* retoma la conversación (UC-08).

## Criterios de aceptación

- [ ] El usuario solo ve sus viajes y aquellos de los que es miembro.
- [ ] Un viaje interrumpido se retoma con la conversación intacta.
- [ ] Un viaje replanificado muestra todas sus versiones.

## Fuera de alcance

Búsqueda y filtros avanzados, duplicar un viaje.
