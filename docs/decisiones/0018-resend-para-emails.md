# ADR-0018 · Resend como servicio de envío de emails

- **Fecha:** 2026-10-12
- **Estado:** Aceptada · Reemplaza a [ADR-0017](0017-envio-de-emails.md)

## Contexto

ADR-0017 definió envío por SMTP genérico con Mailpit en local. Se decidió usar **Resend** como servicio para sacar los correos reales.

## Alternativas consideradas

| Alternativa | A favor | En contra |
|---|---|---|
| SDK / API HTTP de Resend | Acceso a todas sus funciones (estado de entrega, webhooks) | Otro camino de código distinto del local; no se necesitan esas funciones |
| **SMTP de Resend** (`smtp.resend.com`) | El mismo código SMTP sirve para Resend y para Mailpit; Resend queda como configuración | Sin estado de entrega detallado (no hace falta en v1) |

## Decisión

Los correos salen por **Resend vía su SMTP**. Configuración en el `.env`:

| Variable | Resend | Local (Mailpit) |
|---|---|---|
| `SMTP_HOST` | `smtp.resend.com` | `mailpit` |
| `SMTP_PORT` | `465` (TLS) | `1025` |
| `SMTP_USER` | `resend` | — |
| `SMTP_PASSWORD` | API key de Resend | — |
| `SMTP_FROM` | `MotoTripAgent <invitaciones@moto.casivalabs.com>` | cualquiera |

El `.env.example` trae la configuración de **Mailpit por defecto**, así quien clone el proyecto lo corre sin cuenta de Resend. La demo y el despliegue usan Resend.

## Consecuencias

- **Dominio de envío: `moto.casivalabs.com`** (definido el 2026-10-12). Hay que verificarlo en Resend agregando en el DNS de `casivalabs.com` los registros que indica el panel de Resend (SPF y DKIM; DMARC recomendado). Sin dominio verificado, Resend solo permite enviar a la dirección de la propia cuenta.
- La API key de Resend va solo en el `.env` local y en el entorno de despliegue; nunca en el repo.
- Si más adelante se necesita el estado de entrega (rebotes, aperturas), se cambia a la API HTTP de Resend detrás de la misma función de envío.
