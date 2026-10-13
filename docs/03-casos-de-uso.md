# 03 · Casos de uso

## Actores

| Actor | Descripción |
|---|---|
| **Motero** | Usuario registrado. Planifica viajes, los aprueba y cuenta cómo le fue |
| **Agente** | Planifica, pregunta, propone y extrae observaciones. Nunca ejecuta acciones irreversibles sin aprobación |
| **Organizador / miembro** | Roles del motero en un viaje en grupo |
| **Persona sin cuenta** | Ve un viaje compartido por link, solo lectura |
| **Comunidad** | El conjunto de moteros cuyas observaciones y tips alimentan la base común |
| **Servicios externos** | OpenRouteService, Overpass/OSM, Open-Meteo, datos.gob.ar |

## Resumen

| ID | Caso de uso | Versión | Funcionalidad |
|---|---|---|---|
| UC-01 | Registrarse e iniciar sesión | v1 | F-01 |
| UC-02 | Configurar perfil y motos | v1 | F-02 |
| UC-03 | **Planificar un viaje** (flujo principal) | v1 | F-03 |
| UC-04 | Revisar y aprobar, editar o rechazar el plan | v1 | F-04 |
| UC-05 | Exportar el plan | ⏸️ Postergado | F-05 |
| UC-06 | Cargar la bitácora del viaje | v1 | F-06 |
| UC-07 | Consultar historial de viajes | v1 | F-07 |
| UC-08 | Retomar una planificación interrumpida | v1 | F-03 / F-04 |
| UC-09 | Replanificar durante el viaje | v1 | F-11 |
| UC-10 | Cargar puntos y tramos durante el viaje | v1 | F-10 |
| UC-11 | Ver el mapa de reportes de la comunidad | v1 | F-08 |
| UC-12 | Planificar un viaje en grupo | v1 | F-12 |
| UC-13 | Compartir un viaje por link | v1 | F-13 |

---

## UC-01 · Registrarse e iniciar sesión

**Actor:** Motero · **Precondición:** ninguna
1. El motero se registra con email, alias y contraseña.
2. El sistema valida los datos, crea la cuenta e inicia sesión.
3. En próximas visitas inicia sesión con email y contraseña.

**Alternativos:** email ya registrado → mensaje genérico; demasiados intentos fallidos → bloqueo temporal.

## UC-02 · Configurar perfil y motos

**Actor:** Motero · **Precondición:** sesión iniciada
1. Carga sus preferencias: km por día cómodos, tolerancia al ripio, tipo de alojamiento, presupuesto orientativo.
2. Agrega una o más motos: modelo, capacidad del tanque, consumo declarado.
3. Marca una moto como principal.

**Nota:** el consumo real se ajusta solo con las cargas reportadas en la bitácora (UC-06).

## UC-03 · Planificar un viaje (flujo principal)

**Actor:** Motero, Agente · **Precondición:** sesión iniciada, al menos una moto cargada
1. El motero describe el viaje en el chat: origen, destino, fecha, días disponibles, moto.
2. El agente recupera su perfil y pregunta lo que falte.
3. El agente investiga: ruta y superficie, cortes de etapas, estaciones y alojamiento, reportes de la comunidad, clima por etapa y hora, costos.
4. El agente detecta problemas (hueco de nafta, viento fuerte, etapa de noche, pedido imposible) y decide cómo resolverlos o qué opciones ofrecer.
5. El plan pasa por el validador. Si no cumple, el agente lo corrige.
6. El agente presenta el plan con mapa, etapas, alertas, opciones y costo → **UC-04**.

**Alternativos:**
- Pedido imposible ("Córdoba → Ushuaia en 2 días") → el agente lo explica y propone alternativas.
- Fecha fuera del rango del pronóstico → el plan se arma igual y marca "clima sin pronóstico aún".
- Falla una API externa → el agente avisa qué no pudo verificar; no inventa datos.

## UC-04 · Revisar y aprobar, editar o rechazar el plan (HITL)

**Actor:** Motero · **Precondición:** el agente presentó un plan y quedó en pausa
1. El motero revisa el plan.
2. Elige:
   - **Aprobar** → el viaje queda en estado *aprobado*.
   - **Editar** → indica cambios (en el chat o eligiendo una opción ofrecida); el agente replanifica y vuelve al paso 1.
   - **Rechazar** → el plan se descarta; el viaje vuelve a *borrador*.

## UC-05 · Exportar el plan _(postergado)_

**Actor:** Motero · **Precondición:** plan aprobado
1. Descarga el GPX (ruta + paradas) para su GPS o app de navegación.
2. Obtiene un resumen en texto listo para compartir con el grupo.

## UC-06 · Cargar la bitácora del viaje

**Actor:** Motero, Agente · **Precondición:** viaje *en curso* (entrada por día) o *realizado* (relato completo)
1. El motero abre la bitácora: la entrada del día o el relato completo al final. El agente pregunta en base al plan: dónde cargó, si había nafta, cómo estaba la ruta, dónde durmió.
2. El motero responde en lenguaje natural.
3. El agente convierte el relato en observaciones estructuradas (lugar, tipo, detalle, fecha) y en tips de texto libre (F-09).
4. **HITL:** el motero confirma, corrige o descarta cada observación y cada tip antes de que se guarde en la base común.
5. Con las cargas reportadas se recalcula el consumo real de la moto.

## UC-07 · Consultar historial de viajes

**Actor:** Motero
1. Ve la lista de sus viajes con su estado (borrador, aprobado, realizado).
2. Abre uno y ve el plan, el mapa, la conversación y lo que reportó.

## UC-08 · Retomar una planificación interrumpida

**Actor:** Motero · **Precondición:** un viaje en *borrador* o *esperando aprobación*
1. El motero abre el viaje.
2. El agente retoma desde el último checkpoint, con la conversación y el plan propuesto intactos.

## UC-09 · Replanificar durante el viaje

**Actor:** Motero, Agente · **Precondición:** viaje *en curso*
1. El motero cuenta qué pasó y dónde está ("estoy en Esquel y llueve", "perdí un día").
2. El agente determina qué etapas ya se hicieron y replanifica solo las que faltan.
3. **HITL:** el motero aprueba, edita o rechaza la nueva versión.
4. Si aprueba, queda como nueva versión del plan; la anterior se conserva.

**Alternativo:** no alcanza la fecha de fin → el agente lo explica y ofrece extender o recortar.

## UC-10 · Cargar puntos y tramos durante el viaje

**Actor:** Motero · **Precondición:** viaje *en curso*, motero detenido
1. En la pantalla "En viaje", toca ＋ y elige una categoría (estación, hotel, camping, parada motera, comida, radar, lomo, bache, empieza/termina ripio, nota…). Se toma la ubicación del GPS.
2. Si hay un punto igual cerca, el sistema ofrece confirmarlo o actualizar su estado en vez de duplicarlo.
3. Opcionalmente completa nombre, atributos o una nota, y guarda.
4. Sin señal, la carga queda pendiente y se sincroniza sola al recuperarla.
5. Si la carga afecta el plan en curso, el agente ofrece replanificar (→ UC-09).

**Alternativo:** tramo de ripio abierto al final del día → la bitácora pregunta dónde terminó.

## UC-11 · Ver el mapa de reportes de la comunidad

**Actor:** Motero
1. Abre el mapa y ve las observaciones y tips vigentes de la zona.
2. Filtra por tipo o confianza y abre el detalle de un reporte.

## UC-12 · Planificar un viaje en grupo

**Actor:** Motero organizador, Moteros invitados, Agente
1. El organizador crea el viaje e invita por email.
2. Si el invitado ya es usuario, acepta o rechaza desde la app; si no, se registra desde el link de invitación y queda sumado.
3. Cada miembro elige su moto.
4. El organizador planifica con el agente (UC-03); el agente aplica las restricciones más estrictas del grupo y explica cuál manda en cada caso.
5. **HITL:** solo el organizador aprueba.
6. Todos los miembros ven el plan.

## UC-13 · Compartir un viaje por link

**Actor:** Motero, Persona sin cuenta
1. El motero genera un link de solo lectura de un viaje aprobado.
2. Cualquiera con el link ve la ruta, las etapas y los lugares de pernocte, sin conversación ni costos.
3. El motero puede revocar el link.

---

## Preguntas abiertas

- ❓ UC-04: ¿la aprobación es del plan completo o etapa por etapa? (propuesto: plan completo, editando por chat)
