# ADR-0017 · Envío de emails

- **Fecha:** 2026-10-12
- **Estado:** Reemplazada por [ADR-0018](0018-resend-para-emails.md) (sigue vigente: SMTP configurable y Mailpit en local)

## Contexto

Las invitaciones a viajes en grupo ([F-12](../funcionalidades/F-12-viajes-en-grupo.md)) se envían por correo desde el sistema. Los docentes tienen que poder probarlo sin configurar una cuenta de email real.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| El organizador copia el link y lo comparte | Sin infraestructura de correo | Descartada: se pidió que el sistema envíe el correo |
| API de un proveedor (Resend, SendGrid, SES) | Entregabilidad | Cuenta y key obligatorias para correr el proyecto |
| **SMTP configurable + Mailpit en el compose** | En local los correos se ven en la bandeja web de Mailpit, sin cuentas; en producción se apunta a cualquier SMTP (incluidos los proveedores de arriba) cambiando el `.env` | Un servicio más en el compose |

## Decisión

Envío por **SMTP** con la configuración en variables de entorno (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`). El `docker-compose` incluye **Mailpit** y el `.env.example` apunta a él por defecto. El envío corre en segundo plano (tarea de fondo de FastAPI) con plantillas en HTML y texto plano.

## Consecuencias

- Reproducible: `docker compose up` y los correos de invitación se ven en `http://localhost:8025`.
- Si el envío falla, la invitación igual existe, queda marcada como fallida y se puede reenviar.
- Fuera de alcance: verificación de email en el registro y recupero de contraseña (la infraestructura queda lista para sumarlos).
