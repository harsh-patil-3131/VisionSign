"""VisionSign FastAPI application: REST + WebSocket API, Swagger docs at /docs."""
import logging
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.routes import admin, auth, learning, progress, tests, vocabulary
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.db.session import SessionLocal
from app.pipeline.sentence import get_sentence_model
from app.vision import get_provider
from app.ws import practice, translate

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

settings = get_settings()
if settings.environment == "production" and (settings.jwt_secret.startswith("dev-only") or len(settings.jwt_secret) < 32):
    raise RuntimeError("Set a strong JWT_SECRET (at least 32 characters) before running in production")

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "VisionSign: Real-Time ASL Translation and Learning Platform.\n\n"
        "REST endpoints use `Authorization: Bearer <access_token>`. WebSockets (`/ws/asl`, `/ws/practice`, "
        "`/ws/translate`) expect a first message `{\"type\": \"auth\", \"token\": \"<access_token>\"}`."
    ),
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


class ApiGZipMiddleware(GZipMiddleware):
    """Compress API responses, but never /media (videos need byte-range responses, images are compressed)."""

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope.get("path", "").startswith("/media/"):
            await self.app(scope, receive, send)
            return
        await super().__call__(scope, receive, send)


app.add_middleware(ApiGZipMiddleware, minimum_size=1024)
register_error_handlers(app)

for r in (
    auth.router, learning.router, progress.router, tests.router, vocabulary.router, admin.router,
    translate.router, practice.router,
):
    app.include_router(r)

# Sign media (videos / animations / images). File names contain a random id, so they can be cached long-term.
os.makedirs(settings.media_dir, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")


@app.middleware("http")
async def media_cache_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/media/") and response.status_code in (200, 206):
        response.headers["Cache-Control"] = "public, max-age=604800, immutable"
        response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/health", tags=["Health"])
async def health():
    """Status of the database and the recognition / text models (e.g. shows when Ollama is down)."""
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        database = {"status": "ok"}
    except Exception:  # noqa: BLE001
        database = {"status": "down"}
    provider = get_provider()
    try:
        vision = await provider.health_check()
    except Exception:  # noqa: BLE001
        vision = {"status": "down"}
    vision.update(provider=provider.name, description=provider.description)
    text_model = await get_sentence_model().health_check()
    statuses = [database["status"], vision["status"], text_model["status"]]
    overall = "ok" if all(x == "ok" for x in statuses) else ("down" if database["status"] == "down" else "degraded")
    return {"status": overall, "database": database, "vision": vision, "text_model": text_model}


@app.get("/", include_in_schema=False)
def root():
    return {"name": settings.app_name, "docs": "/docs", "health": "/health"}
