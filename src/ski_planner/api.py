"""The web API. Run it from the project folder with:

    PYTHONPATH=src uvicorn ski_planner.api:app --reload

Open http://127.0.0.1:8000/ for the page, or /docs for the automatic API page.
To open it from a phone on the same Wi-Fi, add: --host 0.0.0.0
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from ski_planner import access, service
from ski_planner.members_api import router as members_router

STATIC = Path(__file__).parent / "static"
TIME = r"^([01]\d|2[0-3]):[0-5]\d$"

app = FastAPI(title="Ski planner")
access.protect(app)
app.include_router(members_router)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest():
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/areas")
def areas():
    return {"areas": sorted(service.AREAS)}


def _http_error(error):
    if isinstance(error, service.UnknownAreaError):
        return HTTPException(status_code=404, detail=str(error))
    if isinstance(error, service.GraphNotBuiltError):
        return HTTPException(status_code=503, detail=str(error))
    return HTTPException(status_code=422, detail=str(error))


@app.get("/starts")
def starts(area: str):
    try:
        return service.starts_for(area)
    except (ValueError, RuntimeError) as error:
        raise _http_error(error)


@app.get("/map")
def area_map(area: str):
    try:
        return service.map_for(area)
    except (ValueError, RuntimeError) as error:
        raise _http_error(error)


@app.get("/plan")
def plan(
    area: str,
    level: int = Query(3, ge=1, le=5),
    discipline: str = "ski",
    days: int = Query(3, ge=1, le=14),
    minutes_per_day: int = Query(360, ge=60, le=600),
    live: bool = False,
    start_id: str | None = None,
    end_id: str | None = None,
    date: str | None = None,
    start_time: str = Query("09:00", pattern=TIME),
    end_time: str | None = Query(None, pattern=TIME),
    lunch_minutes: int = Query(0, ge=0, le=180),
    lunch_time: str = Query("12:30", pattern=TIME),
):
    try:
        return service.plan_for(
            area,
            level=level,
            discipline=discipline,
            days=days,
            minutes_per_day=minutes_per_day,
            live=live,
            start_id=start_id,
            end_id=end_id,
            date_text=date,
            start_time=start_time,
            end_time=end_time,
            lunch_minutes=lunch_minutes,
            lunch_time=lunch_time,
        )
    except (ValueError, RuntimeError) as error:
        raise _http_error(error)
