# F-12 · Viajes en grupo

**Estado:** ✔️ Implementada · **Casos de uso:** UC-12

## Objetivo

Planificar un viaje para varios moteros, cada uno con su moto, respetando las restricciones de todos.

## Funcionalidad

- El **organizador** crea el viaje e invita por **email**. **El sistema envía el correo** con Resend ([ADR-0018](../decisiones/0018-resend-para-emails.md)):
  - **Si el email ya es un usuario:** el correo le avisa que lo invitaron; la invitación le aparece en la app y **tiene que aceptarla** para sumarse (puede rechazarla).
  - **Si no es usuario:** el correo trae un **link de invitación**. Quien lo abre se registra (o inicia sesión) y queda sumado al viaje: abrir el link y registrarse cuenta como aceptación.
- El organizador ve el estado de cada invitación (enviada, aceptada, rechazada, vencida) y puede **reenviar** el correo.
- Al sumarse, cada **miembro** elige con qué moto va.
- El agente planifica con las restricciones **más estrictas del grupo**:

| Restricción | Regla de grupo |
|---|---|
| Autonomía | La menor de las motos |
| Km y horas por día | El menor de los perfiles |
| Ripio | La menor tolerancia; si una moto no es apta, se evita |
| Rodar de noche | Si alguno no quiere, no se rueda de noche |
| Alojamiento | Preferencia del organizador; el agente avisa si choca con la de otros |

- El agente explica qué restricción manda: "las etapas se cortan a 400 km por el perfil de Juan; la autonomía la define la moto de Ana (220 km)".
- Todos los miembros ven el viaje, el plan y el chat.

## Reglas

- El link de invitación usa un token aleatorio, es de **un solo uso** y vence a los 7 días.
- La respuesta al organizador es **la misma** sea o no usuario el email ("invitación enviada"): así la app no revela qué emails están registrados.
- El envío es en segundo plano: si el correo falla, la invitación existe igual, queda marcada "envío fallido" y se puede reenviar.

- **Solo el organizador** conversa con el agente y aprueba el plan (HITL). Los miembros **ven** el chat y el plan, pero no escriben al agente.
- Cada miembro sí carga sus propios puntos y tramos durante el viaje ([F-10](F-10-reportes-en-vivo.md)) y su propia bitácora ([F-06](F-06-comunidad-debrief.md)).
- Un miembro solo ve los viajes de los que es parte.
- Si un miembro cambia de moto, el plan aprobado se marca como "a revisar".
- Los costos se muestran totales y por persona.

## Criterios de aceptación

- [ ] Un grupo con una moto de 12 L y otra de 20 L planifica las cargas según la de 12 L.
- [ ] Un usuario no invitado no puede ver el viaje.
- [ ] Invitar el email de un usuario existente lo deja *pendiente* hasta que acepta; si rechaza, no se suma.
- [ ] Invitar un email no registrado genera un link; quien se registra desde el link queda en el viaje.
- [ ] Un link de invitación vencido o ya usado no suma a nadie.
- [ ] Al invitar, llega un correo al invitado (verificable en Mailpit en el entorno local).
- [ ] La respuesta al organizador no permite distinguir si el email estaba registrado.
- [ ] Si el envío falla, la invitación queda "envío fallido" y se puede reenviar.
- [ ] El plan explica qué restricción de qué miembro define cada límite.

## Preguntas abiertas


## Decisiones tomadas (2026-10-12)

- ✅ Invitación por **email**: si es usuario, se suma con su aceptación; si no, por **link de invitación** (registro + alta en el viaje).
- ✅ **El sistema envía el correo** de invitación en los dos casos.

- ✅ Aprueba **solo el organizador**.
- ✅ Los miembros **solo ven** el chat; no conversan con el agente.
