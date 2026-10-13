# F-05 · Exportación del plan

**Estado:** ⏸️ Postergada (2026-10-12, [ADR-0011](../decisiones/0011-alcance-v1-ampliado.md)) · **Casos de uso:** UC-05

> No entra en el alcance actual. Se conserva la spec para retomarla más adelante.

## Objetivo

Llevar el plan aprobado al GPS o la app de navegación, y compartirlo con el grupo.

## Formatos

| Formato | Contenido |
|---|---|
| **GPX** | Un track por etapa + waypoints para cargas de nafta y pernoctes |
| **Resumen en texto** | Etapas, km, horarios de salida, paradas, alertas y costo; listo para pegar en WhatsApp |

## Reglas

- Solo para viajes en estado *aprobado* (o *realizado*).
- La generación es determinística (sin LLM).

## Criterios de aceptación

- [ ] El GPX abre en una app estándar (ej. OsmAnd) y muestra etapas y paradas.
- [ ] Un viaje no aprobado devuelve error al exportar.

## Fuera de alcance (v1)

Envío automático por WhatsApp/email, export a Google Maps. Para compartir con quien no usa la app, ver [F-13](F-13-compartir-por-link.md).
