# ADR-0006 · React SPA + API FastAPI

- **Fecha:** 2026-10-12
- **Estado:** Aceptada

## Contexto

La consigna pide una interfaz usable sin tocar código. Se quiere registro de usuarios, perfil, historial y viajes: una web app real.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| Streamlit | Lo más rápido | El login y las páginas múltiples son un parche; techo bajo. *Fue la primera propuesta; descartada al sumar usuarios* |
| FastAPI + templates Jinja2 + HTMX | Un solo servicio, rápido de hacer | Menos flexible para una UI rica |
| **React SPA + API FastAPI** | Frontend moderno; API reutilizable (ej. futura app mobile); separación clara | Dos proyectos y más horas en el frontend |

## Decisión

React (Vite + TypeScript) para el frontend y una API completa en FastAPI. nginx sirve el build de React y hace de proxy de `/api`, así todo queda en el mismo origen.

## Consecuencias

- Para acelerar: cliente TypeScript generado desde el OpenAPI de FastAPI, librería de componentes (shadcn/ui, [ADR-0013](0013-shadcn-ui.md)), `react-leaflet` para el mapa.
- El mismo origen permite sesión con cookie `httpOnly` y SSE sin manejar tokens en el frontend.
- El frontend pesa 10% de la nota: si hay que recortar, se recorta acá.
