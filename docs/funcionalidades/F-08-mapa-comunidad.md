# F-08 · Mapa de reportes de la comunidad

**Estado:** ✔️ Implementada · **Casos de uso:** UC-11

## Objetivo

Que cualquier usuario registrado vea en un mapa lo que la comunidad sabe hoy: estaciones con problemas, estado de rutas, alojamientos recomendados y tips.

## Funcionalidad

- Mapa con los **lugares, estados y tramos vigentes** del catálogo de [F-10](F-10-reportes-en-vivo.md) (cada categoría con su ícono; los tramos como líneas), y las notas/tips con ubicación (F-09).
- Filtros por categoría y por nivel de confianza.
- Al hacer clic: detalle con texto, fecha del hecho, cantidad de reportes coincidentes, alias de los autores y confianza.
- El **mapa del viaje** muestra los datos de la comunidad a menos de 5 km de la ruta, en capas que se prenden y apagan. No aparecen en el link compartido (F-13), que es público.
- La carga se hace por recuadro visible del mapa (`bbox`), para no traer todo el país.

## Reglas

- Solo usuarios registrados (no es público en internet).
- Los `fuel_log` nunca aparecen: son privados.
- Se muestra el alias del autor, nunca el email.
- Atribución de OpenStreetMap visible en el mapa.

## Criterios de aceptación

- [ ] Una observación vencida no aparece.
- [ ] Filtrar por tipo muestra solo ese tipo.
- [ ] El detalle muestra la confianza y la cantidad de reportes.

## Preguntas abiertas

- ❓ ¿Los usuarios pueden "confirmar" un reporte desde el mapa (sumar consenso sin haberlo reportado en su bitácora)?
