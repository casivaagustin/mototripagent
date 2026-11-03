# MotoTripAgent

Agente de IA que planifica viajes en moto: arma las etapas, detecta huecos de nafta según la autonomía de la moto, anticipa el clima a la hora en que vas a pasar, estima costos y aprende de los reportes de la comunidad.

Trabajo Final Integrador de la **Certificación Profesional en AI Agent Developer (ITBA)**.

> Estado: **en desarrollo**. Este README va a ser reemplazado por el README de entrega (las 13 secciones que pide la consigna).

## Correrlo

```bash
cp .env.example .env   # completar OPENROUTER_API_KEY (el ruteo no necesita key)
docker compose up --build
```

- App: http://localhost:8090 (demo: `demo@mototripagent.local` / `demo-moto-2026`)
- API docs: http://localhost:8090/api/docs
- Mailpit: http://localhost:8026

## Documentación

Todo lo que se decide y se especifica vive en [`docs/`](docs/README.md).
