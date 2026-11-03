# F-13 · Compartir un viaje por link

**Estado:** ✔️ Implementada · **Casos de uso:** UC-13

## Objetivo

Mostrarle el plan a alguien que no usa la app (la familia, un amigo que te espera en destino) con un link.

## Funcionalidad

- Desde un viaje aprobado, el dueño genera un **link público de solo lectura**.
- La página muestra: mapa con la ruta, etapas, fechas, lugares de pernocte. **No** muestra la conversación, los costos ni datos personales más allá del alias.
- El dueño puede **revocar** el link en cualquier momento.

## Reglas

- El link usa un token aleatorio largo, no el `id` del viaje.
- Revocar invalida el token de inmediato.
- Si el plan se replanifica (F-11), el link muestra la versión vigente.

## Criterios de aceptación

- [ ] Un link abre el plan sin sesión iniciada.
- [ ] Un link revocado devuelve 404.
- [ ] La página compartida no expone conversación, costos ni email.

## Preguntas abiertas

- ❓ ¿Vencimiento automático del link (ej. al terminar el viaje)?
