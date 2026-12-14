from fastapi import FastAPI, Response

from jobhunter.core.db import db_ok

app = FastAPI(title="JobHunter", version="0.1.0")


@app.get("/api/health")
def health(response: Response) -> dict:
    ok = db_ok()
    if not ok:
        response.status_code = 503
    return {"status": "ok" if ok else "degraded", "database": ok}
