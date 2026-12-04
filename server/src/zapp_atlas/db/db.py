from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import sessionmaker

import zapp_atlas.auth.models
import zapp_atlas.db.revisions  # noqa: F401
from zapp_atlas.db.migrate import migrate
from zapp_atlas.schema.sqla import Base


def get_engine(db_path: Path) -> Engine:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(f"sqlite:///{db_path}", echo=False)


def get_session_factory(engine: Engine) -> sessionmaker:
    return sessionmaker(bind=engine)


def init_db(engine: Engine) -> Engine:
    Base.metadata.create_all(engine)
    # create_all only makes tables that are missing entirely. A database on a
    # persistent disk keeps the columns it was created with, so bring it up to
    # the current schema before anything queries it.
    migrate(engine)
    return engine
