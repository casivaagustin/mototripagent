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
- Todo endpoint salvo `/auth/register` y `/auth/login` requiere sesión.
- **El agente nunca recibe el `user_id` del LLM:** el backend lo inyecta en las tools desde la sesión.
- Usuarios de demo creados por seed (ej. `demo@mototripagent.local`) con moto, viajes y reportes cargados.

## Endpoints

`POST /auth/register` · `POST /auth/login` · `POST /auth/logout` · `GET /me`

## Criterios de aceptación

- [ ] Un usuario se registra, cierra sesión y vuelve a entrar.
- [ ] Registrar un email existente devuelve error genérico.
- [ ] La contraseña no se guarda en texto plano (test sobre la base).
- [ ] Sin cookie, cualquier endpoint protegido devuelve 401.
- [ ] El usuario A no puede leer ni modificar viajes del usuario B (test explícito).
- [ ] Tras N intentos fallidos el login se bloquea temporalmente.

## Fuera de alcance (v1)

Verificación de email, recupero de contraseña, SSO / login social, roles de administrador.

## Preguntas abiertas

- ❓ ¿Hace falta un rol de moderador para la base de la comunidad? (propuesto: no en v1; el consenso y el vencimiento cumplen esa función)
