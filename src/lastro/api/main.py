from fastapi import FastAPI
from fastapi.responses import JSONResponse
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from lastro.api.documents import router as documents_router
from lastro.auth.routes import router as auth_router
from lastro.config import Settings, get_settings
from lastro.db import engine
from lastro.erp_sim.app import router as erp_router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Lastro", version="0.1.0")
    app.include_router(auth_router)
    app.include_router(erp_router)
    app.include_router(documents_router)

    @app.get("/api/health")
    def health():
        body = {"status": "ok", "database": "ok", "queue": "ok"}
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except SQLAlchemyError:
            body["database"] = "indisponível"
        try:
            Redis.from_url(settings.redis_url, socket_timeout=2).ping()
        except RedisError:
            body["queue"] = "indisponível"
        if "indisponível" in body.values():
            body["status"] = "degradado"
            return JSONResponse(body, status_code=503)
        return body

    return app


