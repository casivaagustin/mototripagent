# F-02 · Perfil del motero y sus motos

**Estado:** ✔️ Implementada · **Casos de uso:** UC-02 · **Requisito TFI:** memoria (3)

## Objetivo

Que el agente conozca al motero y su moto sin preguntarle lo mismo en cada viaje. Es la **memoria personal** del agente.

## Datos

**Preferencias del motero**

| Campo | Ejemplo | Uso en el agente |
|---|---|---|
| Km por día cómodos | 500 | Corte de etapas |
| Horas máximas de manejo por día | 8 | Corte de etapas |
| Tolerancia al ripio | ninguna / tramos cortos / sin problema | Rutas y alertas |
| Rodar de noche | no / solo si es necesario | Validador |
| Alojamiento preferido | camping / hostel / hotel | Búsqueda de paradas y costos |
| Presupuesto diario orientativo | $ | Alertas de costo |

**Motos** (una o más, una principal)

| Campo | Ejemplo | Uso |
|---|---|---|
| Marca y modelo | Yamaha Tenere 700 | Contexto para el agente |
| Capacidad del tanque (L) | 16 | Autonomía |
| Consumo declarado (km/L) | 22 | Autonomía y costo |
| **Consumo real (km/L)** | 20,5 | Calculado con las cargas reportadas en la bitácora; si existe, reemplaza al declarado |
| Apta para ripio | sí / no | Rutas |

**Autonomía** = tanque × consumo (real si existe). El agente planifica con un **margen de seguridad** (propuesto: 20%), así que la autonomía útil es el 80%.

## Reglas

- El consumo real necesita al menos 3 cargas reportadas para reemplazar al declarado.
- El agente lee el perfil con `get_rider_profile` y **lo completa desde el chat** con `save_rider_data`: si falta la moto, la pregunta ahí mismo ([ADR-0025](../decisiones/0025-perfil-desde-el-chat.md)). El formulario sigue disponible.

## Criterios de aceptación

- [ ] El usuario crea, edita y borra motos; puede marcar una como principal.
- [ ] Un usuario nuevo planifica su primer viaje sin pasar por el formulario, y sus datos quedan guardados.
- [ ] Al planificar sin indicar moto, el agente usa la principal.
- [ ] Con 3 o más cargas reportadas, la autonomía usa el consumo real.

## Preguntas abiertas

- ❓ ¿El margen de seguridad es fijo (20%) o configurable por el usuario?
- ❓ ¿Precargamos un catálogo de modelos con tanque y consumo típicos para autocompletar?
