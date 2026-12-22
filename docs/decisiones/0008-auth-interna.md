# ADR-0008 · Registro y auth internos

- **Fecha:** 2026-10-12
- **Estado:** Aceptada

## Contexto

Cada usuario necesita su cuenta. Los docentes tienen que poder correr el proyecto sin crear cuentas en servicios externos, y los tiempos son ajustados.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| SSO con proveedor externo (Auth0, Clerk, Google) | No se manejan contraseñas | Cada docente necesita credenciales; rompe la reproducibilidad |
| SSO con Keycloak en el docker-compose | OIDC estándar y reproducible. *Fue la propuesta intermedia* | Configuración lenta (realm, CORS, OIDC); un servicio pesado más |
| `fastapi-users` | Resuelto | En modo mantenimiento; trae más de lo necesario |
| **Auth propia mínima** (`pwdlib` + `PyJWT`) | ~100 líneas entendibles y defendibles; sin servicios extra | Hay que hacerla bien (ver consecuencias) |

## Decisión

Registro e inicio de sesión internos: contraseñas con argon2, JWT firmado en cookie `httpOnly` / `SameSite=Lax` / `Secure` en producción, límite de intentos de login, mensajes genéricos. Usuarios de demo por seed (eliminados en [ADR-0023](0023-aprobacion-de-cuentas.md)).

## Consecuencias

- Sin servicio de identidad en el compose; se libera tiempo de la semana 1.
- Fuera de v1: verificación de email, recupero de contraseña, SSO. Como los usuarios se identifican por `id` interno, sumar SSO después no rompe nada.
