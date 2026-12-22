# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

MotoTripAgent is an ITBA "AI Agent Developer" final project (TFI): an AI agent that plans multi-day motorcycle trips in Argentina (stages, fuel-range gaps, weather at time of passing, costs) and learns from community reports. Final delivery: **2026-11-08 23:59**, tagged `v1.0-tfi`. Specs and ADRs live in `docs/` (Spanish); code comments and UI text are Spanish too.

## Commands

Full stack (`db` Postgres+PostGIS+pgvector on host port 5442, `api`, `web` nginx on 8090, `mailpit` on 8026; dev API cache in `.cache/`):

- `docker compose up -d --build` — app at http://localhost:8090, no demo user: register and approve the account from the link in Mailpit (ADR-0023)

API (`cd api`, uses uv; tests need the compose `db` running — they create a `moto_test` database):

- `uv run pytest -q` — all tests; `uv run pytest tests/test_calc.py::test_fuel_gaps_detects_ruta_40_hole` — single test
- `uv run uvicorn app.main:app --reload` — dev server on :8000 (defaults to the compose db at localhost:5442)
- `uv run alembic revision --autogenerate -m "..."` / `uv run alembic upgrade head` — migrations (models in `app/db.py`)
- `uv run python -m scripts.plan "Córdoba a El Chaltén, salgo el 5/12, 6 días"` — plan from the terminal (no DB/web)
- `uv run python ../evals/run.py --model openai/gpt-4.1-mini [--cases a,b] [--sin-comunidad]` — evaluation against the real LLM (needs `OPENROUTER_API_KEY` in `.env`). It uses its own `moto_eval` database, the frozen `evals/cache`, `EVAL_TODAY=2026-11-03`, and Overpass disabled. `--rag` runs the tip-retrieval experiment only. Results go to `evals/results/`

Web (`cd web`): `npm run dev` (Vite proxies `/api` → :8000, stripping the prefix), `npm run build`. Node comes from nvm; in non-interactive shells the zsh `node`/`npm` wrapper functions break — call `~/.nvm/versions/node/v24.13.0/bin/npm` directly.

## Architecture

- **LLM decides, code calculates** (ADR-0004, ADR-0019). Pure deterministic functions in `app/tools/calc.py` (`split_stages`, `check_fuel_gaps`, `validate_plan`, `estimate_costs`). LLM-facing tools in `app/agent/tools.py` store working data (route geometry, POIs, plan draft) **in LangGraph state** and return only summaries. The LLM picks cut points (`to_km`, from `split_stages`' `pueblos_con_nafta`), departure times and alerts. `build_plan` computes every number, including fuel stops (`calc.plan_fuel_stops`, a greedy pass, unless the LLM passes its own). It also estimates costs and runs `validate_plan`. `propose_plan` takes no args. It refuses drafts with violations (until 3 attempts), except gravel violations that have a `ripio` alert: those are accepted when the user approves. It then calls `interrupt()` for HITL.
- **Modes**: one graph per mode, built in `main.lifespan` as `app.state.graphs`:
  - `planning`: `PLANNING_TOOLS`.
  - `on_trip` (F-11): `ON_TRIP_TOOLS` in `agent/on_trip.py`. `build_plan(keep_stages=N)` keeps the stages already ridden.
  - `logbook` (F-06): `LOGBOOK_TOOLS` in `agent/logbook.py`. Drafts are stored in the `entries` state key and saved only after `propose_entries`/HITL.
  - The thread id is `"{trip_id}:{mode}"`.
  - State keys written by parallel tool calls (`pois`, `entries`) use reducers. A new key written that way needs one too, or LangGraph raises `InvalidUpdateError`.
- **Graph** (`app/agent/graph.py`): agent ⇄ ToolNode loop. When the LLM stops with a valid unproposed draft (or pending logbook entries and no question), the `propose` node interrupts on its own, so HITL doesn't depend on the model calling `propose_plan`. The system prompt is `app/skills/planificacion_moto.md` plus a JSON context (today, profile, bike). There's a per-turn tool-call budget (`MAX_TOOL_CALLS`). The backend injects `profile`/`bike` into state from the DB, so the LLM never chooses user ids.
- **Accounts** (ADR-0023, ADR-0024: session and reset JWTs carry a fingerprint of the password hash, so changing the password revokes them): registering leaves `users.approved_at` empty and emails every `users.is_admin` (fallback: `ADMIN_EMAIL`) a one-time approval link; `python -m scripts.admin <email> <alias>` creates an admin or resets its password; `python -m scripts.pendientes [email]` lists or resends.
- **API** (`app/main.py` auth/profile/bikes, `app/trips.py` trips/agent). The checkpointer is `AsyncPostgresSaver` with `thread_id = "{trip_id}:planning"`. `POST /trips/{id}/messages` and `/decision` stream SSE events (`token`, `tool_call`, `tool_result`, `pending_decision`, `error`, `done`). After each run, `stream_agent` persists an approved plan as a new `PlanVersion`, updates the trip status and writes a `Trace`. Trip access is via `TripMember`, and non-members get 404.
- **External clients** (`app/clients/`): `routing.py` (Nominatim geocode, OSRM route, Valhalla `trace_attributes` for unpaved stretches; ADR-0020; ORS is out), `energia.py` (official national fuel-station CSV with prices; the base fuel source, filtered locally via `geo.near_route`), Overpass (bbox queries in ~150 km chunks, fails fast; it complements fuel and is the only lodging source; ADR-0021), Open-Meteo (16-day horizon). All of them go through `cache.fetch`, a disk cache keyed by request hash. It also handles the User-Agent, per-URL throttling and retries, and it doesn't cache error bodies. `CACHE_MODE` is `live|cached|offline`, and tests run offline.
- **Community** (`app/community.py`, ADR-0015):
  - The catalog of categories and their lifetimes is config at the top of the file.
  - `process_capture` is idempotent per capture id and dedupes within 150 m (a duplicate becomes a confirmation; users can't confirm their own).
  - `along_route` feeds the agent: community stations close fuel gaps, and a station with a negative state at confidence ≥ 0.6 is excluded.
  - Tips (F-09): `app/tips.py` plus fastembed embeddings (`app/embeddings.py`). Tests patch `embeddings.embed` with a fake.
- **Groups** (`app/groups.py`, F-12):
  - `calc.group_constraints` takes the strictest limit of each kind and records which member sets it.
  - Only the owner chats with the agent and approves (`load_trip(..., owner_only=True)` returns 403). Non-members get 404.
- Positions along a route are always **km from origin**; geometry is `(lon, lat)` internally and `[lat, lon]` in the draft's `geometry` (Leaflet).
- Tests use `tests/fakes.py`: `ScriptedModel` (scripted tool calls, no network) plus a synthetic straight-line route. The API tests inject the graph via `app.state.graph`, which makes the lifespan skip Postgres checkpointer setup.
- Shortcuts are marked `ponytail:` in code (fixed lodging prices via env, even stage split, in-memory login rate limit).

## Spec workflow (from `docs/README.md`)

- Decisions and scope changes are written in `docs/` before or alongside the code: a new ADR in `docs/decisiones/` (copy `plantilla.md`, add a row to its README). ADRs are never deleted. A superseded one gets *Reemplazada por ADR-XXXX*.
- Scope change → update `docs/00-master-plan.md` and the affected `docs/funcionalidades/F-XX-*.md`. Open questions are marked ❓.
- `docs/05-arquitectura.md` is the architecture source of truth. Keep its tools table and data model in sync with the code.
