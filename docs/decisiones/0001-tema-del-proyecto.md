# ADR-0001 · Tema: planificador de viajes en moto

- **Fecha:** 2026-10-12
- **Estado:** Aceptada

## Contexto

El TFI pide una aplicación agéntica que resuelva un caso real o realista. El tema tenía que entusiasmar (son 4 semanas de trabajo en solitario), tener un usuario no técnico y cumplir con naturalidad los 8 componentes obligatorios.

## Alternativas consideradas

En orden cronológico de la discusión:

| Alternativa | Por qué se descartó |
|---|---|
| Continuar el agente de emails del curso | Es el caso de estudio de la cursada; poco propio |
| Auditor de requerimientos: chat que valida pedidos de clientes contra el código y los tickets previos | No entusiasmó |
| Agente de dependencias vulnerables | Es básicamente Dependabot |
| Triage de CVEs por alcanzabilidad (VEX) / portero de dependencias | No convenció; muy de nicho y técnico |
| Ideas para usuarios no técnicos: control de aumentos de alquiler, presupuestador para oficios, coordinador de donaciones, corrector para docentes, recepcionista de consultorio | Ninguna entusiasmó |
| Pesca: planificador de salidas con vedas, bitácora con foto | Datos de reglamentación y altura de ríos difíciles de conseguir estructurados |
| Motos: mantenimiento y diagnóstico | Los manuales de taller tienen copyright |
| **Motos: planificador de viajes** | **Elegida** |

## Decisión

Un agente que planifica viajes en moto: etapas por día, autonomía de nafta, clima a la hora de paso, paradas, costos, y una base de conocimiento que crece con el feedback de los usuarios.

## Consecuencias

- Sale de un hobby propio (motos): motivación y criterio de dominio para armar la evaluación.
- Decisiones del agente ricas y verificables; HITL natural; APIs externas gratuitas.
- La evaluación tiene ground truth objetivo (la autonomía alcanza o no, la etapa termina de día o no).
- Riesgo: cobertura de datos de OSM en zonas remotas (ver master plan).
