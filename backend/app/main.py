"""运行 python -m uvicorn app.main:app --app-dir backend。"""
from pathlib import Path
import os

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .api.routes import router
from .core.config import settings

app = FastAPI(title=settings.app_name, version="0.2.0")


@app.exception_handler(ValueError)
@app.exception_handler(LookupError)
@app.exception_handler(RuntimeError)
async def workflow_error(request: Request, exc: Exception):
    status = 404 if isinstance(exc, LookupError) else 409 if isinstance(exc, RuntimeError) else 422
    return JSONResponse({"detail": str(exc)}, status_code=status)


@app.middleware("http")
async def no_cache(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(router, prefix="/api")
_frontend = Path(os.environ.get("JUSTIBOT_FRONTEND", Path(__file__).resolve().parents[2] / "frontend"))
app.mount("/", StaticFiles(directory=_frontend, html=True),
          name="frontend")
