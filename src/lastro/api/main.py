from fastapi import FastAPI
from fastapi.responses import JSONResponse
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from lastro.config import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Lastro", version="0.1.0")

    @app.get("/api/health")
    def health():
        body = {"status": "ok", "database": "ok", "queue": "ok"}
        try:
            engine = create_engine(settings.database_url, pool_pre_ping=True)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            engine.dispose()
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


