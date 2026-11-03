# F-11 · Replanificación durante el viaje

**Estado:** ✔️ Implementada · **Casos de uso:** UC-09 · **Requisitos TFI:** estado y memoria (3), HITL (4)

## Objetivo

Cuando algo cambia en pleno viaje ("estoy en Esquel y llueve", "se me rompió la moto, perdí un día", "no había nafta"), el agente rehace las etapas que faltan a partir de dónde está el motero y del plan aprobado.

## Flujo

1. El viaje está **en curso**. El motero escribe qué pasó y dónde está (o toma la ubicación del navegador).
2. El agente recupera el plan vigente y determina qué etapas ya se hicieron.
3. Replanifica **solo lo que falta**, con las mismas tools que F-03, considerando el cambio (clima nuevo, un día menos, una estación descartada).
4. El nuevo plan pasa por `validate_plan`.
5. **HITL:** el motero aprueba, edita o rechaza la nueva versión.
6. Si aprueba, queda como **nueva versión del plan**; la anterior se conserva.

## Inicio del viaje y progreso

**El viaje empieza cuando el motero lo indica:** botón **"Arranco el viaje"**. Ahí pasa de *aprobado* a *en curso* y se habilitan la pantalla "En viaje" (F-10), la bitácora diaria (F-06) y la replanificación. En grupo, lo indica el organizador.

Para saber **en qué etapa está**, el agente combina tres señales:

| Señal | Ejemplo | Prioridad |
|---|---|---|
| **Indicación del motero** | "Arranco el día", "terminé la etapa", o lo que diga en el chat ("ya estoy en Esquel") | 1 — manda siempre |
| **Ubicación** del celular | Etapa más cercana a la posición actual | 2 |
| **Fecha** | Etapa que corresponde al día del viaje según el plan | 3 — respaldo |

- La tool `get_trip_progress` devuelve la etapa estimada, las señales usadas y si hay contradicción entre ellas.
- Si las señales **no coinciden** (ej. la fecha dice etapa 4 y la ubicación dice etapa 3), el agente **pregunta** en vez de asumir. Esa diferencia ya es información útil: el viaje va atrasado.
- Las indicaciones del motero quedan registradas como eventos del viaje (historial y traza).

## Versiones del plan

Cada plan aprobado es una versión numerada del viaje, con el motivo del cambio. El historial (F-07) muestra todas las versiones y qué cambió entre una y otra.

## Reglas

- Las etapas ya realizadas no se modifican.
- Si la fecha de fin no alcanza, el agente lo dice y ofrece opciones (extender, recortar destino).
- Una carga en viaje (F-10) que afecta el plan puede iniciar este flujo.

## Criterios de aceptación

- [ ] Con el viaje en la etapa 3 de 6, replanificar no toca las etapas 1 y 2.
- [ ] "Perdí un día" produce un plan que respeta la fecha de fin o explica por qué no se puede.
- [ ] La versión anterior queda en el historial.
- [ ] Sin tocar "Arranco el viaje", el viaje sigue *aprobado* y no se habilitan la carga en viaje ni la replanificación.
- [ ] Si la fecha indica la etapa 4 y la ubicación la etapa 3, el agente pregunta en qué etapa está.

## Decisiones tomadas (2026-10-12)

- ✅ El viaje arranca cuando el motero lo indica explícitamente.
- ✅ La etapa actual se determina combinando indicaciones del motero, ubicación y fecha (en ese orden); ante una contradicción, el agente pregunta.
