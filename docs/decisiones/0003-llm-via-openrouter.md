# ADR-0003 · LLM vía OpenRouter

- **Fecha:** 2026-10-12
- **Estado:** Aceptada

## Contexto

El agente necesita un modelo con buen function calling. En el curso se usó Gemini y también modelos locales con Ollama.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| **OpenRouter** | Un solo API key para muchos modelos; API compatible con OpenAI; permite comparar modelos en la evaluación | Un intermediario más |
| Proveedor único (Gemini, Claude, OpenAI) | Directo | Atado a un proveedor; comparar modelos cuesta más |
| Modelo local (Ollama) | Sin costo por token, privacidad | Function calling menos confiable; los docentes necesitarían hardware |

## Decisión

Modelos estándar vía OpenRouter, usando el SDK de `openai` con `base_url` de OpenRouter. El modelo se elige por variable de entorno (`LLM_MODEL`).

## Consecuencias

El modelo final se elige con datos (experimento de comparación en la evaluación). Se registran tokens y costo por corrida.
