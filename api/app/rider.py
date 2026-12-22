"""Datos del motero que el agente completa desde el chat (ADR-0025). Validan igual que el formulario."""

from app.db import Bike, RiderProfile, SessionLocal, Trip, User


def _same(a: str, b: str) -> bool:
    a, b = a.casefold().strip(), b.casefold().strip()
    return a in b or b in a  # "Tenere 700" es la "Yamaha Tenere 700" que ya tiene


def _validate(profile: dict | None, bike: dict | None, prefs: dict, new_bike: dict) -> tuple[dict, dict | None]:
    """Combina lo que había con lo nuevo. `bike`: la moto que se corrige, o None si es una nueva."""
    from app.main import BikeIO, ProfileIO

    defaults = {"max_km_day": 500, "max_hours_day": 8, "gravel_tolerance": "tramos_cortos", "night_riding": False, "lodging_pref": "hostel"}
    p = ProfileIO(**{**defaults, **{k: v for k, v in (profile or {}).items() if k in ProfileIO.model_fields}, **prefs}).model_dump()
    if not new_bike:
        return p, None
    merged = {**(bike or {}), **new_bike}
    if merged.get("km_per_tank") and merged.get("tank_l") and not new_bike.get("declared_kml"):
        merged["declared_kml"] = round(merged["km_per_tank"] / merged["tank_l"], 1)
    if missing := [label for k, label in (("model", "modelo"), ("tank_l", "litros de tanque"), ("declared_kml", "consumo en km/L o km por tanque lleno")) if not merged.get(k)]:
        raise ValueError(f"para guardar la moto falta: {', '.join(missing)}; preguntáselo")
    return p, BikeIO(**{k: v for k, v in merged.items() if k in BikeIO.model_fields}).model_dump()


def merge(profile: dict | None, bike: dict | None, prefs: dict, new_bike: dict) -> dict:
    """Sin base de datos: solo combina."""
    known = bike if bike and _same(new_bike.get("model", bike["model"]), bike["model"]) else None
    p, b = _validate(profile, known, prefs, {**new_bike, **({"model": known["model"]} if known and new_bike else {})})
    return {"profile": {**(profile or {}), **p}, "bike": {**(known or {}), **b} if b else bike}


def save(user_id: int, trip_id: int, prefs: dict, new_bike: dict) -> dict:
    """Guarda y devuelve el perfil y la moto efectivos del viaje (en grupo, los más restrictivos)."""
    from app.main import ProfileIO
    from app.trips import agent_context

    with SessionLocal() as db:
        user, trip = db.get(User, user_id), db.get(Trip, trip_id)
        me = next(m for m in trip.members if m.user_id == user_id)
        current = next((b for b in user.bikes if b.id == me.bike_id), None) or next((b for b in user.bikes if b.is_primary), None)
        if name := new_bike.get("model"):  # nombró una moto: la suya que coincida, o una nueva
            candidates = sorted(user.bikes, key=lambda b: b is not current)
            target = next((b for b in candidates if b.model.casefold() == name.casefold().strip()), None) or next((b for b in candidates if _same(name, b.model)), None)
        else:
            target = current
        if target:
            new_bike = {**new_bike, "model": target.model}
        old = {k: getattr(target, k) for k in ("model", "tank_l", "declared_kml", "gravel_ok")} if target else None
        saved = {k: getattr(user.profile, k) for k in ProfileIO.model_fields} if user.profile else None
        p, b = _validate(saved, old, prefs, new_bike if set(new_bike) != {"model"} or not target else {})
        if prefs or not user.profile:
            user.profile = user.profile or RiderProfile(user_id=user_id)
            for k, v in p.items():
                setattr(user.profile, k, v)
        if b:
            if not target:
                target = Bike(user_id=user_id, is_primary=not any(x.is_primary for x in user.bikes))
                user.bikes.append(target)
            for k in ("model", "tank_l", "declared_kml", "gravel_ok"):
                setattr(target, k, b[k])
        if target and new_bike:
            db.flush()
            me.bike_id = target.id  # este viaje va con la moto que nombró
        db.commit()
        db.refresh(user)
        return agent_context(db, trip, user)
