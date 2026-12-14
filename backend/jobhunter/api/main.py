from fastapi import FastAPI, Response

from jobhunter.api.offers import router as offers_router
from jobhunter.core.db import db_ok

app = FastAPI(title="JobHunter", version="0.1.0")
app.include_router(offers_router)


@app.get("/api/health")
def health(response: Response) -> dict:
    ok = db_ok()
    if not ok:
        response.status_code = 503
    return {"status": "ok" if ok else "degraded", "database": ok}
