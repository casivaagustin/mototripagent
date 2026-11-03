# F-04 · Revisión y aprobación del plan (HITL)

**Estado:** ✔️ Implementada · **Casos de uso:** UC-04, UC-08 · **Requisitos TFI:** HITL (4), estado (3)

## Objetivo

El plan no se da por bueno sin que el motero lo apruebe. Puede aprobarlo, pedir cambios o rechazarlo.

## Flujo

1. El agente llama a `propose_plan` → el grafo de LangGraph hace `interrupt`: la ejecución **se pausa** y el checkpointer guarda el estado en Postgres.
2. El stream al frontend termina con un evento `pending_decision` que trae el plan propuesto.
3. La UI muestra el plan (mapa + panel) con tres acciones:
   - **Aprobar** → el viaje pasa a *aprobado*.
   - **Editar** → el usuario escribe el cambio o elige una de las opciones de una alerta; el agente retoma desde el checkpoint y replanifica.
   - **Rechazar** → el plan se descarta; el viaje vuelve a *borrador*.
4. `POST /trips/{id}/decision` con `{action, comment?, option_id?}` retoma el grafo con esa decisión (`Command(resume=...)`).

## Estados del viaje

```
borrador → planificando → esperando_aprobacion → aprobado → en_curso → realizado
               ↑                 │                              │
               └──── editar ─────┘                              │
            rechazar → borrador                                 │
                                   replanificar (F-11) ─────────┘
                                   (nueva versión del plan, vuelve a esperando_aprobacion
                                    y al aprobar regresa a en_curso)
```

El paso de *aprobado* a *en curso* lo hace el motero con **"Arranco el viaje"** ([F-11](F-11-replanificacion.md)). Cada aprobación genera una **versión numerada del plan**; las anteriores se conservan ([F-11](F-11-replanificacion.md)). En viajes en grupo, quién aprueba se define en [F-12](F-12-viajes-en-grupo.md).

## Reglas

- Mientras está en *esperando_aprobacion*, el agente no ejecuta más tools hasta que llegue la decisión.
- La decisión queda registrada (quién, cuándo, qué acción, comentario) en el historial del viaje y en la traza.
- Cerrar el navegador no pierde nada: al volver, el viaje sigue en *esperando_aprobacion* con el mismo plan.

## Criterios de aceptación

- [ ] Un plan sin aprobar no queda como plan vigente del viaje.
- [ ] "Editar" con un comentario produce un plan nuevo que incorpora el cambio.
- [ ] Elegir una opción de una alerta aplica esa opción.
- [ ] Rechazar deja el viaje en *borrador*.
- [ ] La decisión aparece en la traza de la corrida.

## Preguntas abiertas

- ❓ ¿Aprobación del plan completo o por etapa? (propuesto: completo; los cambios por etapa se piden por chat)
