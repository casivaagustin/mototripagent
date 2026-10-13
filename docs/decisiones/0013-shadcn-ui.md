# ADR-0013 · shadcn/ui para el frontend

- **Fecha:** 2026-10-12
- **Estado:** Aceptada

## Contexto

Para acelerar el frontend React hace falta una librería de componentes (formularios, diálogos, tablas, menús) en lugar de maquetar desde cero.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| **shadcn/ui** | Los componentes se copian al repo y son propios (se modifican libremente); basado en Radix (accesible) y Tailwind; muy usado | Requiere Tailwind; los componentes se mantienen en el repo |
| Mantine | Librería completa como dependencia, incluye hooks y formularios | Menos control sobre el estilo; otra dependencia grande |

## Decisión

shadcn/ui con Tailwind.

## Consecuencias

- Componentes accesibles de base (Radix), que cubre lo básico de accesibilidad de la interfaz.
- Los componentes usados quedan en `web/src/components/ui/`.
