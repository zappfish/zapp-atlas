"""FastAPI entrypoint for the ZAPP Atlas API.

Notes
-----
* Replaces the legacy Flask server archived under ``legacy/server/main.py``.
* The LinkML-generated models are imported from the schema package.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic_core import to_jsonable_python
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError

from zapp_atlas.api.deps import AppState
from zapp_atlas.api.errors import SchemaRuleViolation
from zapp_atlas.api.routers.cabinet import router as cabinet_router
from zapp_atlas.api.routers.chemicals import router as chemicals_router
from zapp_atlas.api.routers.experiments import VERSION_HEADER, VERSION_REQUIRED
from zapp_atlas.api.routers.experiments import router as experiments_router
from zapp_atlas.api.routers.fish_tank import router as fish_tank_router
from zapp_atlas.api.routers.images import router as images_router
from zapp_atlas.api.routers.research_groups import router as research_groups_router
from zapp_atlas.api.routers.studies import router as studies_router
from zapp_atlas.api.routers.zfin import router as zfin_router
from zapp_atlas.api.routers.zfin import zfin_unavailable_handler
from zapp_atlas.api.terms import ReferenceDataMissing
from zapp_atlas.auth.router import router as auth_router
from zapp_atlas.db import get_session_factory, init_db, is_busy
from zapp_atlas.extdata import make_extdata_router
from zapp_atlas.html.client_router import make_client_router
from zapp_atlas.html.router import router as html_router
from zapp_atlas.reference import open_reference_data
from zapp_atlas.seed import seed
from zapp_atlas.settings import AppSettings
from zapp_atlas.zfin import ZfinUnavailable

logger = logging.getLogger(__name__)

PACKAGE_DIR = Path(__file__).resolve().parent
STATIC_DIR = PACKAGE_DIR / "html" / "static"
# Built React client. Lives at the repo-root `client/` (sibling of `server/`);
# served on the routes in html/client_router.py once it has been built
# (`npm run build`).
CLIENT_DIST_DIR = PACKAGE_DIR.parents[2] / "client" / "dist"

# Assembled once, not in create_app: including a router rebuilds every route
# in it, and that is most of the cost of building an app.
api = APIRouter(prefix="/api")
for router in (
    studies_router,
    experiments_router,
    images_router,
    research_groups_router,
    cabinet_router,
    fish_tank_router,
    chemicals_router,
    zfin_router,
):
    api.include_router(router)


def create_app(settings: AppSettings, engine: Engine) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[AppState]:
        init_db(engine)
        reference = open_reference_data(settings.extdata_dir)
        write_session_factory = get_session_factory(engine, reference, writes=True)
        if not settings.skip_seed:
            with write_session_factory() as session:
                seed(session)
        # Each request is given a copy of this as `request.state`; nothing is
        # kept on the app itself.
        yield {
            "settings": settings,
            "session_factory": get_session_factory(engine, reference),
            "write_session_factory": write_session_factory,
            **reference,
        }

    app = FastAPI(
        title="ZAPP Atlas API",
        version="0.1.0",
        lifespan=lifespan,
    )

    @app.exception_handler(RequestValidationError)
    def _invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        if any(
            error["type"] == "missing" and error["loc"] == ("header", VERSION_HEADER)
            for error in exc.errors()
        ):
            return JSONResponse(
                status_code=status.HTTP_428_PRECONDITION_REQUIRED,
                content={"detail": VERSION_REQUIRED},
            )
        # As FastAPI answers, except for an infinity in what was sent. A number
        # too large to hold is read as one, and JSON cannot carry it back, so
        # it goes back as null.
        detail = to_jsonable_python(exc.errors(), inf_nan_mode="null", fallback=str)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": detail}
        )

    @app.exception_handler(SchemaRuleViolation)
    def _schema_rule_violation(request: Request, exc: SchemaRuleViolation) -> JSONResponse:
        # A rule the schema declares but the generated validators cannot check.
        # It is a bad request, not a server fault, so answer like FastAPI's own
        # validation errors rather than letting it escape as a 500.
        error = {"type": "schema_rule", "loc": ["body", *exc.loc], "msg": str(exc)}
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": [error]}
        )

    app.add_exception_handler(ZfinUnavailable, zfin_unavailable_handler)

    @app.exception_handler(ReferenceDataMissing)
    def _reference_data_missing(request: Request, exc: ReferenceDataMissing) -> JSONResponse:
        # Not the caller's mistake: the server has nothing to check a term
        # against, and will not store one unchecked.
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={"detail": str(exc)}
        )

    @app.exception_handler(OperationalError)
    def _database_busy(request: Request, exc: OperationalError) -> JSONResponse:
        # Another request held the database for longer than this one would
        # wait. Nothing of this one was stored, and it can be sent again.
        if not is_busy(exc):
            raise exc
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": {"code": "database_busy"}},
            headers={"Retry-After": "1"},
        )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(html_router)
    app.include_router(auth_router)

    app.include_router(api)

    # Static assets for the server-rendered (HTMX) viewing app.
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    # Ontology files for the client's pickers, from the extdata bundle.
    app.include_router(make_extdata_router(settings.extdata_dir))

    # The React client's compiled JS/CSS, at the URL vite.config.ts `base`
    # generates. The HTML document that loads them is rendered by the client
    # router below, so the React app sits inside the same shell as the
    # server-rendered pages.
    #
    # This mount must be registered *before* the client router, whose
    # catch-all would otherwise swallow requests for these files.
    client_assets_dir = CLIENT_DIST_DIR / "assets"
    if client_assets_dir.is_dir():
        app.mount(
            "/assets",
            StaticFiles(directory=client_assets_dir),
            name="client-assets",
        )
    else:
        logger.warning(
            "React client build not found at %s. Its pages will explain how "
            "to build it; run `npm run build` in the client/ directory, or set "
            "ZAPP_VITE_DEV_SERVER to use the Vite dev server.",
            CLIENT_DIST_DIR,
        )

    app.include_router(make_client_router(CLIENT_DIST_DIR))

    return app
