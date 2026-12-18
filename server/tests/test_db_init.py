"""A database is created from the models as they are, and reopened unchanged."""

from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from zapp_atlas.db import get_engine, init_db
from zapp_atlas.schema.meta import CLASSES
from zapp_atlas.schema.sqla import Base, ResearchGroup, Study


def _unique_indexes(engine: Engine) -> set[str]:
    inspector = inspect(engine)
    return {
        index["name"]
        for table in inspector.get_table_names()
        for index in inspector.get_indexes(table)
        if index["unique"]
    }


def _declared(engine: Engine) -> list[str]:
    """Every statement the database was built with."""
    with engine.connect() as connection:
        return list(connection.scalars(text("SELECT sql FROM sqlite_master ORDER BY name")))


def _draft(nickname: str) -> Study:
    return Study(research_group_id=1, status="draft", nickname=nickname)


def test_a_fresh_database_has_every_table(tmp_path: Path) -> None:
    engine = init_db(get_engine(tmp_path / "zapp.db"))

    assert set(inspect(engine).get_table_names()) == set(Base.metadata.tables)


def test_a_fresh_database_has_every_unique_key_the_schema_declares(tmp_path: Path) -> None:
    engine = init_db(get_engine(tmp_path / "zapp.db"))

    declared = {f"uq_{name}_{key.name}" for name, cls in CLASSES.items() for key in cls.unique_keys}
    assert declared
    assert declared <= _unique_indexes(engine)


def test_reopening_a_database_keeps_its_rows_and_its_layout(tmp_path: Path) -> None:
    path = tmp_path / "zapp.db"
    first = init_db(get_engine(path))
    with Session(first) as session:
        session.add(ResearchGroup(name="Test Lab"))
        session.commit()
    layout = _declared(first)
    first.dispose()

    reopened = init_db(create_engine(f"sqlite:///{path}"))

    assert _declared(reopened) == layout
    with Session(reopened) as session:
        assert [group.name for group in session.query(ResearchGroup)] == ["Test Lab"]


def test_a_reopened_database_still_enforces_its_unique_keys(tmp_path: Path) -> None:
    path = tmp_path / "zapp.db"
    first = init_db(get_engine(path))
    with Session(first) as session:
        session.add(_draft("BPA pilot"))
        session.commit()
    first.dispose()

    reopened = init_db(get_engine(path))

    with Session(reopened) as session:
        session.add(_draft("BPA pilot"))
        with pytest.raises(IntegrityError):
            session.commit()


def test_an_id_the_database_assigns_is_never_assigned_again(tmp_path: Path) -> None:
    engine = init_db(get_engine(tmp_path / "zapp.db"))
    created = {
        name: statement
        for name in CLASSES
        for statement in _declared(engine)
        if statement and statement.startswith(f'CREATE TABLE "{name}" ')
    }

    for name in ("Study", "Experiment", "TreatmentGroup", "ExposureEvent", "Observation", "Image"):
        assert "AUTOINCREMENT" in created[name], name
    # A term is known by its own identifier, which the database does not assign.
    assert "AUTOINCREMENT" not in created["PhenotypeTerm"]

    with Session(engine) as session:
        first = ResearchGroup(name="Test Lab")
        session.add(first)
        session.commit()
        gone = first.id
        session.delete(first)
        session.commit()
        second = ResearchGroup(name="Another Lab")
        session.add(second)
        session.commit()
        assert second.id > gone
