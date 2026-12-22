# ADR-0023 · Las cuentas nuevas las aprueba el administrador

- **Fecha:** 2026-12-22
- **Estado:** Aceptada · Complementa a [ADR-0008](0008-auth-interna.md)

## Contexto

La app quedó publicada en internet. Con registro abierto y un usuario demo con contraseña conocida, cualquiera puede gastar el crédito del LLM.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| Rol de administrador y pantalla de usuarios | Gestión completa | Mucho para un solo administrador |
| **Marca `is_admin` y aprobar desde el correo con un link de un solo uso** | Sin pantallas nuevas | Depende de que el correo salga |

## Decisión

- `POST /auth/register` deja la cuenta pendiente (`users.approved_at` vacío), no abre sesión y le manda un correo a cada administrador (`users.is_admin`). Si no hay ninguno, a `ADMIN_EMAIL`.
- Los administradores se crean solo por consola: `python -m scripts.admin <email> <alias>`. También sirve para cambiarles la contraseña.
- El correo trae un link a `/aprobar/{token}`. Es un JWT con `aud=approve` que vence a los 30 días. No sirve como sesión.
- Sirve una sola vez: el `UPDATE` solo afecta cuentas pendientes. No se guarda el token.
- La página aprueba con un `POST` al abrirse. Un `GET` no aprueba, así que un antivirus de correo que solo descarga el link no activa cuentas.
- Al aprobar, se le avisa al usuario por correo.
- Se elimina el usuario demo del seed y del login.

## Consecuencias

- Rechazar es ignorar el correo: la cuenta queda pendiente.
- Si el correo falla, `python -m scripts.pendientes` lista las cuentas y `python -m scripts.pendientes <email>` reenvía el pedido.
- Quien se registra desde una invitación a un viaje también espera la aprobación; después abre de nuevo el link (vence a los 7 días).
- En local, el pedido se aprueba desde Mailpit.
