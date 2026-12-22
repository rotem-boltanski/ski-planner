"""The web API. Run it from the project folder with:

    PYTHONPATH=src uvicorn ski_planner.api:app --reload

Then open http://127.0.0.1:8000/docs for an automatic page where you can try it.
"""

from fastapi import FastAPI, HTTPException, Query

from ski_planner import service

app = FastAPI(title="Ski planner")


@app.get("/areas")
def areas():
    return {"areas": sorted(service.AREAS)}


@app.get("/plan")
def plan(
    area: str,
    level: int = Query(3, ge=1, le=5),
    discipline: str = "ski",
    days: int = Query(3, ge=1, le=14),
    minutes_per_day: int = Query(360, ge=60, le=600),
    live: bool = False,
):
    try:
        return service.plan_for(area, level, discipline, days, minutes_per_day, live)
    except service.UnknownAreaError as error:  # must come before ValueError (it is one)
        raise HTTPException(status_code=404, detail=str(error))
    except service.GraphNotBuiltError as error:
        raise HTTPException(status_code=503, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
