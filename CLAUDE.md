# CLAUDE.md

Ski day planner (Avoriaz first, Bansko second). Python, FastAPI, SQLite, one static web page. See README.md for what it does.

## Run and test

```
python -m venv .venv && source .venv/bin/activate
pip install fastapi uvicorn httpx pytest
pytest                                               # ~240 tests, a few seconds, same as CI
PYTHONPATH=src uvicorn ski_planner.api:app --reload  # http://127.0.0.1:8000/
python scripts/build_static.py                       # regenerates src/ski_planner/static/ (the page is generated, edit the script)
```

- The resort graphs and shapes (`data/*_graph.json`, `*_runs.geojson`, `*_lifts.geojson`) are not in git. Rebuild them with `scripts/extract_area.py` and `scripts/build_area_graph.py`; tests must not depend on them (use `data/toy_resort.json`).
- After a failing run, re-run only the failed tests while fixing.

## Layout

- `src/ski_planner/`: the app. `graph.py` (graph), `routing.py` (Dijkstra), `plan.py` / `schedule.py` (day plans), `hours.py` (lift hours), `status.py`, `weather.py`, `service.py` (glue), `api.py` (FastAPI), `store.py` (SQLite).
- `tests/`: pytest. `scripts/`: one-off tools. `data/*_hours.json`: official lift hours.

## Rules for the code

- An unknown lift or run status is never shown as safe. Planning for a future day assumes "open", and the user is told so (`status.PLANNING_NOTE`).
- Never plan a ride after a lift's last departure, including the way back to the start. Hours come from `data/*_hours.json`.
- AI proposes, deterministic code decides: the model only reads notes or requests, and its output is validated in code and confirmed by the user.
- The Anthropic API key and the group password live only in server environment variables (`ANTHROPIC_API_KEY`, `SKI_PASSWORD`). Never put them in code, tests, logs or git.
- OpenSkiData: do not request `tiles.openskimap.org`; use the download files. Key features by OSM/Wikidata ID, not by the daily-changing feature ID.
- Code, comments, README and docs in English.

## Way of working

- One feature per PR, small enough to review. One branch per task, from the latest `main`.
- Say in the PR what was not tested. Check your own diff for bugs before asking Rotem to review.
- Rotem is learning by building: explain what you did, name one central file per PR and explain it briefly.

## Ask Rotem first (suggested defaults, change as you like)

- Merging any PR, or pushing to `main`.
- Deleting or rewriting data files, the database, or git history.
- Adding a dependency, a paid service or a new hosting setup, and deploying.
- Changing safety rules above (status, lift hours) or anything that makes a plan look safer.
- Pushing from the work Mac is blocked by company policy; do not work around it.
