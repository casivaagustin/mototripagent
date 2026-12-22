# F-01 · Registro y login internos

**Estado:** ✔️ Implementada · **Casos de uso:** UC-01 · **Decisión:** [ADR-0008](../decisiones/0008-auth-interna.md)

## Objetivo

Que cada motero tenga su cuenta, y que sus datos (perfil, motos, viajes, conversaciones) sean privados.

## Reglas

- Registro con **email, alias y contraseña**. El alias es lo que se muestra en los reportes de la comunidad; el email nunca se expone.
- Contraseña: mínimo 10 caracteres. Hash con **argon2** (`pwdlib`).
- La sesión es un JWT firmado (`SECRET_KEY` del `.env`) guardado en una **cookie `httpOnly`, `SameSite=Lax`**, `Secure` en producción. Vence a los 7 días.
- React no maneja tokens: si `GET /me` devuelve 401, muestra el login.
- Login con **límite de intentos** por IP/email y **mensajes genéricos** ("credenciales inválidas").
- Todo endpoint salvo `/auth/register`, `/auth/login`, `/auth/approve/{token}`, `/auth/forgot` y `/auth/reset` requiere sesión.
- **El agente nunca recibe el `user_id` del LLM:** el backend lo inyecta en las tools desde la sesión.
- **Las cuentas nuevas las aprueba el administrador** desde un link de un solo uso que le llega por correo; al aprobar, se le avisa al usuario ([ADR-0023](../decisiones/0023-aprobacion-de-cuentas.md)). Sin aprobación no se puede entrar.
- Registro con límite de pedidos por IP.
- **Recupero de contraseña** con un link por correo de un solo uso que vence en 60 minutos. Cambiar la contraseña cierra las demás sesiones ([ADR-0024](../decisiones/0024-recupero-de-contrasena.md)).
- El usuario puede cambiar su alias y su contraseña desde **Perfil y motos**.

## Endpoints

`POST /auth/register` · `POST /auth/approve/{token}` · `POST /auth/login` · `POST /auth/logout` · `POST /auth/forgot` · `POST /auth/reset` · `GET /me` · `PUT /me/account` · `POST /me/password`

## Criterios de aceptación

- [ ] Un usuario se registra y no puede entrar hasta que el administrador lo aprueba; el link no sirve dos veces.
- [ ] Un usuario aprobado entra, cierra sesión y vuelve a entrar.
- [ ] Registrar un email existente devuelve error genérico.
- [ ] La contraseña no se guarda en texto plano (test sobre la base).
- [ ] Sin cookie, cualquier endpoint protegido devuelve 401.
- [ ] El usuario A no puede leer ni modificar viajes del usuario B (test explícito).
- [ ] El link de recupero cambia la contraseña una sola vez y cierra las sesiones abiertas.
- [ ] Pedir el recupero de un email inexistente responde igual que con uno real.
- [ ] Tras N intentos fallidos el login se bloquea temporalmente.

## Fuera de alcance (v1)

Verificación y cambio de email, SSO / login social, pantalla de administración de usuarios.

## Preguntas abiertas

- ❓ ¿Hace falta un rol de moderador para la base de la comunidad? (propuesto: no en v1; el consenso y el vencimiento cumplen esa función)
