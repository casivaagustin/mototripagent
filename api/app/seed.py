"""Usuario de demo (F-01). Idempotente: se corre en cada arranque del contenedor."""

from sqlalchemy import select

from app.auth import hasher
from app.db import Bike, RiderProfile, SessionLocal, User

DEMO_EMAIL, DEMO_PASSWORD = "demo@mototripagent.local", "demo-moto-2026"


def run():
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == DEMO_EMAIL)):
            return
        user = User(email=DEMO_EMAIL, alias="Demo", password_hash=hasher.hash(DEMO_PASSWORD))
        user.profile = RiderProfile(max_km_day=550, max_hours_day=8, gravel_tolerance="tramos_cortos", night_riding=False, lodging_pref="hostel")
        user.bikes.append(Bike(model="Yamaha Tenere 700", tank_l=16, declared_kml=22, gravel_ok=True, is_primary=True))
        db.add(user)
        db.commit()
        print(f"seed: usuario demo {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    run()
