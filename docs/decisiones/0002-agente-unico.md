# ADR-0002 · Agente único

- **Fecha:** 2026-10-12
- **Estado:** Aceptada

## Contexto

La consigna admite agente único robusto (A) o multiagente (B), y aclara que no se valora agregar agentes solo por complejidad.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| **Agente único con modos (planificación / bitácora / en viaje)** | Un loop, una traza, fácil de depurar y evaluar | Prompt de sistema más cargado (se mitiga con skills por modo) |
| Multiagente (rutas, clima, logística, supervisor) | Especialización | Coordinación, más tokens, más latencia, más puntos de falla; ninguna subtarea lo necesita |

## Decisión

Agente único con modos (planificación, bitácora, en viaje), que cambian la skill y las tools habilitadas.

## Consecuencias

El diseño agéntico se demuestra con decisiones reales dentro de un loop, no con cantidad de agentes. Si en el futuro una subtarea lo justifica (por ejemplo, viajes en grupo), se revisa.
