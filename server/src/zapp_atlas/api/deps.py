"""FastAPI dependencies (database sessions, etc.)."""

from collections.abc import Generator, Iterator
from contextlib import contextmanager
from typing import Annotated, TypedDict

from fastapi import Depends, Request
from sqlalchemy.orm import Session, sessionmaker

from zapp_atlas.db.image_storage import Storage, get_storage
from zapp_atlas.labels import Labels
from zapp_atlas.settings import AppSettings
from zapp_atlas.zfin import Zfin

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


class AppState(TypedDict):
    """What the app's lifespan gives every request, as `request.state`."""

    settings: AppSettings
    session_factory: sessionmaker
    write_session_factory: sessionmaker
    labels: Labels
    zfin: Zfin


@contextmanager
def open_session(request: Request, *, writes: bool = False) -> Iterator[Session]:
    """Provide a self-closing database session to code that runs outside a route.

    The session carries the app's reference data: the ZFIN registry, which
    saving a fish reads (``api.fish``), and the term labels, which saving a
    term does (``api.terms``).
    """

    state = request.state
    session: Session = (state.write_session_factory if writes else state.session_factory)()
    session.info["zfin"] = request.state.zfin
    session.info["labels"] = request.state.labels
    try:
        yield session
    finally:
        session.close()


def get_session(request: Request) -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session and ensure it is closed.

    A request that may change something gets a session that writes, so the
    write lock is taken before the caller is looked up or anything is loaded.
    Closing the session gives the lock back, whatever the request came to.
    """

    with open_session(request, writes=request.method not in SAFE_METHODS) as session:
        yield session


def get_app_settings(request: Request) -> AppSettings:
    return request.state.settings


def get_image_storage(settings: Annotated[AppSettings, Depends(get_app_settings)]) -> Storage:
    return get_storage(settings)


def get_write_session(request: Request) -> Generator[Session, None, None]:
    """A session that writes, for the rare GET that stores something."""

    with open_session(request, writes=True) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[AppSettings, Depends(get_app_settings)]
StorageDep = Annotated[Storage, Depends(get_image_storage)]
