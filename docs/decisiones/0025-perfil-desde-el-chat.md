# ADR-0025 · El agente completa el perfil desde el chat

- **Fecha:** 2026-12-22
- **Estado:** Aceptada

## Contexto

Un motero nuevo no tiene moto cargada. El agente se la pedía, pero no podía guardarla: había que salir del chat e ir al formulario antes de planificar (F-02 decía que el agente solo leía el perfil).

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| Formulario obligatorio al registrarse | Datos completos desde el inicio | Más pasos antes de probar la app |
| Tarjeta de confirmación (HITL) para cada dato | Control explícito | Un clic más por algo que el motero acaba de decir |
| **Tool `save_rider_data`** | El dato se dice una vez, en el chat | El LLM escribe en la base |

## Decisión

- La tool guarda solo lo que el motero dijo. No pide aprobación aparte: el dato lo dio él, y se corrige por chat o en el formulario.
- `user_id` y `trip_id` los pone el backend en la configuración de la corrida. El LLM no los ve ni los elige.
- Valida con los mismos modelos del formulario. Una moto nueva necesita modelo, tanque y consumo.
- **El agente no estima datos de la moto.** En las pruebas, el modelo propuso 14 L para una moto de 11,5 L y presentó como real un valor inventado. Si el motero no sabe el consumo, dice cuántos km hace con un tanque y el código calcula los km/L. El tanque lo tiene que saber.
- Nombrar una moto que ya tiene la corrige; una distinta se agrega. El viaje queda con la moto nombrada.
- Solo en planificación. No borra motos.

## Consecuencias

- El formulario queda para revisar y borrar.
- Guardar datos descarta el borrador del plan: se armó con los anteriores.
