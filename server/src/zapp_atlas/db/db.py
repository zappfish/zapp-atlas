from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import sessionmaker

import zapp_atlas.auth.models
import zapp_atlas.db.revisions  # noqa: F401
from zapp_atlas.schema.sqla import Base


def get_engine(db_path: Path) -> Engine:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(f"sqlite:///{db_path}", echo=False)


def get_session_factory(engine: Engine) -> sessionmaker:
    return sessionmaker(bind=engine)


def init_db(engine: Engine) -> Engine:
    """Create the tables the models declare, where they are missing.

    A table that already exists is left as it is, so a database made from
    earlier models will not match these. Nothing is deployed with data to
    keep; once something is, a change to the models needs a migration.
    """
    Base.metadata.create_all(engine)
    return engine
