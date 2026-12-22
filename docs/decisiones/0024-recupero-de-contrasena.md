# ADR-0024 · Recupero y cambio de contraseña sin guardar tokens

- **Fecha:** 2026-12-22
- **Estado:** Aceptada · Complementa a [ADR-0008](0008-auth-interna.md)

## Contexto

F-01 dejaba el recupero de contraseña fuera de alcance. Con usuarios reales, quien la olvida pierde la cuenta. Además, una sesión robada tiene que cortarse al cambiar la contraseña.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| Tabla de tokens y de sesiones | Revocación individual | Más modelo de datos y limpieza de vencidos |
| **JWT con una huella de la contraseña vigente** | Sin tablas: cambiar la contraseña invalida links y sesiones | No se puede cerrar una sola sesión |

## Decisión

- `POST /auth/forgot` responde lo mismo exista o no la cuenta. Solo manda el correo a cuentas aprobadas y limita los pedidos por IP y por email.
- El link es `/restablecer#{token}`: un JWT con `aud=reset` que vence a los 60 minutos. Va en el `#` para que no quede en los logs.
- El token y la sesión llevan una huella del hash de la contraseña. Al cambiarla, el link usado y todas las sesiones dejan de valer.
- `POST /me/password` pide la contraseña actual y renueva la cookie de esa sesión.
- `PUT /me/account` cambia el alias.

## Consecuencias

- Las sesiones anteriores a este cambio se cierran una vez.
- El email no se puede cambiar: haría falta verificar la dirección nueva.
