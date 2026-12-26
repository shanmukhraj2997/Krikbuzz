"""FastAPI application entrypoint for Krikbuzz Live."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.ai.commentary_service import commentary_service
from app.api.routes import admin, ask, auth, chat, health, matches, predictions, ws
from app.core.config import settings
from app.core.redis_client import redis_manager
from app.database.base import Base
from app.database.session import AsyncSessionLocal, engine
from app.services.auth_service import seed_admin_user
from app.services.ball_service import ensure_demo_match
from app.simulator.demo_simulator import demo_simulator
from app.websocket.pubsub import event_pubsub

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure tables exist when running locally without Alembic (SQLite dev convenience).
    # Production / Docker runs `alembic upgrade head` explicitly before uvicorn.
    if not settings.is_postgres:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    await redis_manager.connect()

    async with AsyncSessionLocal() as db:
        await seed_admin_user(db)
        await ensure_demo_match(db)

    if settings.RUN_COMMENTARY_WORKER:
        commentary_service.start(AsyncSessionLocal)

    if settings.DEMO_SIMULATOR_ENABLED:
        demo_simulator.start(AsyncSessionLocal)

    logger.info("Krikbuzz Live backend ready (AI_PROVIDER=%s)", settings.AI_PROVIDER)
    try:
        yield
    finally:
        await demo_simulator.stop()
        await commentary_service.stop()
        await event_pubsub.close()
        await redis_manager.close()
        await engine.dispose()
        logger.info("Krikbuzz Live backend shutdown complete.")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Krikbuzz Live API",
        description="AI-Powered Real-Time Cricket Match Centre",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(matches.router)
    app.include_router(predictions.router)
    app.include_router(chat.router)
    app.include_router(ask.router)
    app.include_router(admin.router)
    app.include_router(ws.router)

    return app


app = create_app()
