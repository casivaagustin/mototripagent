# Documentación del proyecto

Índice de las especificaciones. La regla: **toda decisión o cambio de alcance se escribe acá antes de codearse.**

| Documento | Qué contiene |
|---|---|
| [00 · Master plan](00-master-plan.md) | Visión, problema, usuario, alcance (v1 / postergado / fuera), cronograma y estado |
| [01 · Requisitos del TFI](01-requisitos-tfi.md) | Los 8 componentes obligatorios y cómo los cubrimos, rúbrica y checklist de entrega |
| [02 · El curso aplicado](02-curso-aplicado.md) | Qué tomamos de cada clase y cómo lo usamos en el proyecto |
| [03 · Casos de uso](03-casos-de-uso.md) | Actores y casos de uso con su flujo |
| [04 · Funcionalidades](funcionalidades/README.md) | Una spec por funcionalidad: reglas, criterios de aceptación, preguntas abiertas |
| [05 · Arquitectura](05-arquitectura.md) | Componentes, stack, modelo de datos, API, agente y tools |
| [06 · Evaluación](06-evaluacion.md) | Dataset, métricas, experimentos y trazabilidad |
| [07 · Documento ejecutivo](07-documento-ejecutivo.md) | Resumen de la propuesta para el docente: idea, arquitectura, temas del curso cubiertos, evaluación y plan |
| [Decisiones (ADRs)](decisiones/README.md) | Histórico de decisiones: contexto, alternativas, decisión y consecuencias |
| [Consigna del TFI](consigna-tfi.pdf) | El PDF original de ITBA |

## Cómo mantener esto

- **Decisión nueva** → un ADR nuevo en `decisiones/` (copiar la plantilla). Si reemplaza a otra, la vieja pasa a estado *Reemplazada por ADR-XXXX*; no se borra.
- **Cambio de alcance** → actualizar el master plan y la spec de la funcionalidad afectada.
- **Preguntas sin resolver** → quedan en la sección *Preguntas abiertas* de cada documento, marcadas con ❓.
- El histórico fino lo da git: un commit por cambio de spec, con un mensaje que diga qué se decidió.
