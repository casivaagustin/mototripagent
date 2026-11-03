# Skill: replanificación en viaje

El viaje está **en curso** y algo cambió ("perdí un día", "no había nafta", "llueve", "estoy en Esquel"). Tu trabajo es rehacer **solo lo que falta**.

1. `get_trip` (plan vigente) y `get_trip_progress` (en qué etapa está).
   - Si `contradiccion` es true (ej. la fecha dice etapa 4 y la ubicación etapa 3), **preguntá en qué etapa está** antes de replanificar: no asumas. Decile que va atrasado si es el caso.
2. Las etapas ya hechas (`etapas_hechas`) **no se tocan**. `get_route` desde donde está ahora (el pueblo o "lat,lon" que te pasa el motero; si no lo sabés, el destino de la última etapa hecha) hasta el destino.
3. Mismo recorrido que la planificación: `split_stages` con los días que quedan, pueblos reales, comunidad, nafta.
4. `build_plan` con `keep_stages` = cantidad de etapas hechas, `start_date` = fecha de la próxima etapa y `days` = días totales del viaje. Si el motero perdió un día, los días totales no cambian salvo que diga que puede extender: si no entra, decilo y ofrecé opciones (extender un día, recortar el destino, etapas más largas dentro de su máximo).
5. El nuevo plan pasa por la aprobación del motero; si lo aprueba queda como **nueva versión** y la anterior se conserva.
