from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm.exc import StaleDataError

from lastro.api.documents import router as documents_router
from lastro.auth.routes import router as auth_router
from lastro.config import Settings, get_settings
from lastro.db import engine
from lastro.erp_sim.app import router as erp_router

WEB_DIST = Path(__file__).resolve().parents[3] / "web" / "dist"


def create_app(settings: Settings | None = None, *, serve_web: bool = True) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Lastro", version="0.1.0")
    @app.exception_handler(StaleDataError)
    def _stale(request, exc):
        return JSONResponse({"detail": "O documento mudou enquanto você agia. Recarregue a página e tente de novo."},
                            status_code=409)

    app.include_router(auth_router)
    app.include_router(erp_router)
    app.include_router(documents_router)

    @app.get("/api/empresa")
    def empresa():
        return {"nome": settings.company_name, "cnpj": settings.company_cnpj, "versao": app.version}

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

    dist = (settings.web_dist or WEB_DIST).resolve()
    if serve_web and (dist / "index.html").is_file():
        if (dist / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            if path.startswith(("api/", "erp/")):
                raise HTTPException(404, "Rota não encontrada.")
            candidate = (dist / path).resolve()
            if path and candidate.is_file() and dist in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(dist / "index.html")

    return app


