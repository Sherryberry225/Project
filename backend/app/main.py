from pathlib import Path
from time import perf_counter

from fastapi import FastAPI
from fastapi import Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.core.logging import configure_logging, get_logger, new_request_id, request_id_ctx

app = FastAPI(title="WJHA API", version="0.1.0")
app.include_router(api_router, prefix="/api")
configure_logging()
logger = get_logger("wjha.api")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DASHBOARD_DIR = PROJECT_ROOT / "frontend"
if DASHBOARD_DIR.exists():
    app.mount("/assets", StaticFiles(directory=DASHBOARD_DIR), name="assets")


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    rid = request.headers.get("X-Request-ID") or new_request_id()
    token = request_id_ctx.set(rid)
    started = perf_counter()
    try:
        response = await call_next(request)
        duration_ms = int((perf_counter() - started) * 1000)
        response.headers["X-Request-ID"] = rid
        logger.info(
            "request_completed",
            extra={
                "extra_data": {
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                }
            },
        )
        return response
    except Exception:
        duration_ms = int((perf_counter() - started) * 1000)
        logger.exception(
            "request_failed",
            extra={
                "extra_data": {
                    "method": request.method,
                    "path": request.url.path,
                    "duration_ms": duration_ms,
                }
            },
        )
        raise
    finally:
        request_id_ctx.reset(token)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
def dashboard() -> FileResponse:
    return FileResponse(DASHBOARD_DIR / "index.html")
