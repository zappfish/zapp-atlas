"""FastAPI dependencies (database sessions, etc.)."""

from collections.abc import Generator, Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from zapp_atlas.db.image_storage import Storage, get_storage
from zapp_atlas.settings import AppSettings


@contextmanager
def open_session(request: Request) -> Iterator[Session]:
    """Provide a self-closing database session to code that runs outside a route.

    The session carries the app's reference data: the ZFIN registry, which
    saving a fish reads (``api.fish``), and the term labels, which saving a
    term does (``api.terms``).
    """

    session: Session = request.app.state.session_factory()
    session.info["zfin"] = request.app.state.zfin
    session.info["labels"] = request.app.state.labels
    try:
        yield session
    finally:
        session.close()


def get_session(request: Request) -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session and ensure it is closed."""

    with open_session(request) as session:
        yield session


def get_app_settings(request: Request) -> AppSettings:
    return request.app.state.settings


def get_image_storage(settings: Annotated[AppSettings, Depends(get_app_settings)]) -> Storage:
    return get_storage(settings)


SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[AppSettings, Depends(get_app_settings)]
StorageDep = Annotated[Storage, Depends(get_image_storage)]
