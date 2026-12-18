import sqlite3
from pathlib import Path

from sqlalchemy import Connection, Engine, create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

import zapp_atlas.auth.models
import zapp_atlas.db.revisions  # noqa: F401
from zapp_atlas.reference import ReferenceData
from zapp_atlas.schema.sqla import Base

# How long a connection waits for another's write to finish before it gives up.
BUSY_TIMEOUT_SECONDS = 30

# The execution option carried by the connections of a session that writes.
WRITES = "zapp_writes"


def get_engine(db_path: Path, *, busy_timeout: float = BUSY_TIMEOUT_SECONDS) -> Engine:
    """An engine whose transactions each see one state of the database.

    The driver begins a transaction of its own only before a write, which
    leaves reads outside one. Here every transaction is begun outright: with
    the database's write lock for a session that writes (see
    ``get_session_factory``), and without it for any other.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{db_path}", echo=False, connect_args={"timeout": busy_timeout}
    )
    event.listen(engine, "connect", _leave_begin_to_the_engine)
    event.listen(engine, "begin", _begin)
    event.listen(engine, "reset", _end_transaction)
    return engine


def get_session_factory(
    engine: Engine, reference: ReferenceData | None = None, *, writes: bool = False
) -> sessionmaker:
    """Sessions on a database.

    One that ``writes`` takes the write lock as its transaction begins,
    before it has read anything. What it reads cannot then change before it
    writes, and two writers take turns instead of one failing partway.

    Each session carries ``reference`` as its ``info``, where saving a fish
    (``api.fish``) or a term (``api.terms``) reads it.

    A row keeps what it held when its session commits. A request answers with
    what it stored; reading the row back would take a second transaction,
    which can be refused after the save was made.
    """
    return sessionmaker(
        bind=engine.execution_options(**{WRITES: True}) if writes else engine,
        info=dict(reference or {}),
        expire_on_commit=False,
    )


def is_busy(error: OperationalError) -> bool:
    """Whether a statement gave up waiting for another connection's lock."""
    return (
        isinstance(error.orig, sqlite3.OperationalError)
        and error.orig.sqlite_errorcode & 0xFF == sqlite3.SQLITE_BUSY
    )


def _leave_begin_to_the_engine(dbapi_connection: sqlite3.Connection, _record: object) -> None:
    dbapi_connection.isolation_level = None


def _end_transaction(dbapi_connection: sqlite3.Connection, _record: object, _state: object) -> None:
    """Leave no transaction open on a connection going back to the pool.

    SQLite keeps a transaction open when its COMMIT is refused because a
    reader is in the way. SQLAlchemy takes a commit that failed to have ended
    it, and would hand the connection, still holding the write lock, to the
    next request.
    """
    dbapi_connection.rollback()


def _begin(connection: Connection) -> None:
    writes = connection.get_execution_options().get(WRITES, False)
    connection.exec_driver_sql("BEGIN IMMEDIATE" if writes else "BEGIN")


def init_db(engine: Engine) -> Engine:
    """Create the tables the models declare, where they are missing.

    A table that already exists is left as it is, so a database made from
    earlier models will not match these. Nothing is deployed with data to
    keep; once something is, a change to the models needs a migration.
    """
    Base.metadata.create_all(engine)
    return engine
