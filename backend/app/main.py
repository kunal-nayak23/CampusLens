import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.db.session import init_db
from app.routers import gemini, health, history, stats, submissions, uploads

settings = get_settings()
logging.basicConfig(level=logging.DEBUG if settings.debug else logging.INFO)
logger = logging.getLogger("campuslens")
# Keep third-party HTTP/SDK loggers quiet so request details are never printed.
for noisy in ("httpx", "httpcore", "google_genai", "google.genai"):
    logging.getLogger(noisy).setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    init_db()
    logger.info("CampusLens API started (env=%s, gemini_configured=%s)",
                settings.app_env, settings.gemini_configured)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="CampusLens - Visual Q&A, Instant Campus Digest and Campus Dot-Connector.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

register_exception_handlers(app)

for r in (health.router, stats.router, submissions.router, history.router, uploads.router, gemini.router):
    app.include_router(r, prefix="/api")


@app.get("/", include_in_schema=False)
def root():
    return {"name": settings.app_name, "docs": "/docs", "health": "/api/health"}
