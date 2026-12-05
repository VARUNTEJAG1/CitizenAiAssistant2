from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (speech, tracking, webhooks, admin, appointments, applications, auth, chat, citizen, documents, knowledge, rag, payments, records,
                            services)
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.services.errors import ServiceError

setup_logging()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Builds the LangGraph graph and creates its checkpoint tables before any request holds a DB session.
    from app.agents.graph import get_graph
    get_graph()
    if get_settings().auto_load_samples:  # development or demo only
        try:
            from app.rag.ingest_samples import ensure_samples
            ensure_samples()
        except Exception as e:  # never stop the API from starting
            print(f"Sample documents were not loaded: {e}")
    yield


app = FastAPI(title="Agentic AI Citizen Assistant", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",")],
    allow_methods=["*"], allow_headers=["*"],
)
for r in (auth, citizen, services, applications, documents, records, admin, knowledge, rag,
          appointments, payments, chat, speech, webhooks, tracking):
    app.include_router(r.router)


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok"}


@app.exception_handler(ServiceError)
async def service_error_handler(_: Request, exc: ServiceError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.message, "code": exc.code})


# One service for everything: when the web app has been built into STATIC_DIR, the API serves it too,
# so a deployment needs no CORS settings and no second host.
_static = Path(get_settings().static_dir)
if (_static / "index.html").exists():
    if (_static / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=_static / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def web_app(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        target = (_static / path).resolve()
        if path and target.is_file() and _static.resolve() in target.parents:
            return FileResponse(target)
        return FileResponse(_static / "index.html")
