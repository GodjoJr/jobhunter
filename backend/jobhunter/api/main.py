from fastapi import FastAPI, Response

from jobhunter.api.companies import router as companies_router
from jobhunter.api.offers import groups_router
from jobhunter.api.offers import router as offers_router
from jobhunter.api.runs import router as runs_router
from jobhunter.core.db import db_ok

app = FastAPI(title="JobHunter", version="0.1.0")
app.include_router(offers_router)
app.include_router(groups_router)
app.include_router(runs_router)
app.include_router(companies_router)


@app.get("/api/health")
def health(response: Response) -> dict:
    ok = db_ok()
    if not ok:
        response.status_code = 503
    return {"status": "ok" if ok else "degraded", "database": ok}
