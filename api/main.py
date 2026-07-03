"""FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.middleware.logging import RequestLoggingMiddleware
from api.routers import admin, audit, gap, query, rules, scope, timeline
from api.routers import enterprise as enterprise_router
from api.routers import marketplace as marketplace_router
from core.config import get_settings
from core.logger import setup_logging, get_logger
from data.indexer import IndexBuilder
from data.ingest import FedrampRulesSyncEngine
from data.models import get_session_factory, init_db
from integrations.github_webhook import router as webhook_router
from integrations.slack_bot import router as slack_router

setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info("Starting FedRAMP Advisor Agent (env=%s)", settings.app_env)

    await init_db()
    factory = get_session_factory()
    async with factory() as session:
        sync_engine = FedrampRulesSyncEngine()
        try:
            version = await sync_engine.bootstrap_or_sync(session)
            if version:
                builder = IndexBuilder(session)
                await builder.rebuild(version)
                logger.info("Bootstrapped rules version %s", version.semver)
        except Exception as e:
            logger.error("Bootstrap failed: %s", e)

    yield
    logger.info("Shutting down FedRAMP Advisor Agent")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="FedRAMP Advisor Agent",
        description="Zero-hallucination FedRAMP compliance guidance",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestLoggingMiddleware)

    prefix = "/api/v1"
    app.include_router(rules.router, prefix=prefix)
    app.include_router(scope.router, prefix=prefix)
    app.include_router(timeline.router, prefix=prefix)
    app.include_router(gap.router, prefix=prefix)
    app.include_router(query.router, prefix=prefix)
    app.include_router(audit.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(enterprise_router.router, prefix=prefix)
    app.include_router(marketplace_router.router, prefix=prefix)
    app.include_router(webhook_router)
    app.include_router(slack_router)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    s = get_settings()
    uvicorn.run("api.main:app", host=s.app_host, port=s.app_port, reload=s.app_env == "development")
