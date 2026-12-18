"""Constraints the LinkML generator cannot yet emit.

``gen-sqla`` renders neither ``unique_keys`` nor timestamp defaults. Both are
read back out of the schema and attached to the generated tables, so the YAML
stays the single source of truth. It also emits the child tables it builds for
multivalued scalar slots without a delete cascade, which is fixed up here for
the same reason. Delete this module once the generator supports them.

A slot naming several rows elsewhere is rendered as a relationship to those
rows alone. The ids the schema says the slot holds are added here.

So is what the server keeps for itself and the schema has no slot for: the
count of an experiment's saves.

An id the database assigns is never assigned twice.
"""

from datetime import UTC, datetime

from sqlalchemy import Column, DateTime, Index, Integer, Table, inspect

from zapp_atlas.schema._gen.sqla import Base
from zapp_atlas.schema.meta import CLASSES
from zapp_atlas.schema.metamodel import SchemaClass
from zapp_atlas.schema.view import column_name, is_link, owned_slots

TIMESTAMPED = "timestamped"


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _apply_unique_keys(model: type, definition: SchemaClass) -> None:
    table = model.__table__
    existing = {index.name for index in table.indexes}
    for key in definition.unique_keys:
        name = f"uq_{definition.name}_{key.name}"
        if name in existing:
            continue
        columns = [table.c[column_name(definition.name, s)] for s in key.slots]
        Index(name, *columns, unique=True)


def _is_owned_child(parent: Table, target: Table) -> bool:
    """Is ``target`` a child table that only exists to hold ``parent``'s rows?

    ``gen-sqla`` renders a multivalued scalar slot (``synonym``, ``annotator``)
    as its own table whose primary key is the parent's foreign key plus the
    value itself. Every column is part of the key, so such a row cannot be
    detached from its parent by blanking the foreign key -- the only way to
    stop pointing at a parent is to be deleted with it.
    """
    if not all(column.primary_key for column in target.columns):
        return False
    return any(fk.column.table is parent for column in target.columns for fk in column.foreign_keys)


def _apply_child_cascades(model: type) -> None:
    """Give owned-child relationships the delete cascade the generator omits.

    Without it SQLAlchemy tries to blank out the child's foreign key when the
    parent goes away, which is a no-op on an ordinary column but raises on
    these, because the foreign key is part of the child's primary key. Deleting
    a stressor chemical that had synonyms would fail with "tried to blank-out
    primary key column", taking the whole request down with it.
    """
    for relationship in inspect(model).relationships:
        target = relationship.mapper.persist_selectable
        if not isinstance(target, Table) or not _is_owned_child(model.__table__, target):
            continue
        if "delete-orphan" in relationship.cascade:
            continue
        relationship.cascade = "all, delete-orphan"


def _apply_owned_cascades(model: type, definition: SchemaClass) -> None:
    """Make an object's inlined parts live and die with it.

    The schema says which objects are part of another by inlining them, but
    ``gen-sqla`` emits a plain relationship either way. Without a cascade,
    replacing a study's experiments or an exposure's regimen leaves the old rows
    behind with nothing pointing at them.

    This has to happen before SQLAlchemy configures the mappers: orphan
    tracking is built into each attribute at that point and cannot be switched
    on afterwards. ``get_property`` looks a relationship up without triggering
    that configuration, which ``inspect(model).relationships`` would.
    """
    mapper = inspect(model)
    for slot_name in owned_slots(definition.name):
        relationship = mapper.get_property(slot_name)
        # The foreign key sits on this side for a single-valued slot, so
        # SQLAlchemy needs telling that no other row shares the target.
        relationship.single_parent = True
        relationship.cascade = "all, delete-orphan"


def _apply_timestamps(model: type) -> None:
    if "created_at" in model.__table__.c:
        return
    # Set on the class rather than the table: declarative has already mapped
    # this model, and only attribute assignment also reaches the mapper.
    model.created_at = Column(DateTime(timezone=True), default=_utcnow)
    model.updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


def _linked_ids(slot_name: str, identifier: str) -> property:
    def ids(row: Base) -> list[int]:
        return sorted(getattr(linked, identifier) for linked in getattr(row, slot_name))

    return property(ids)


def _apply_link_ids(model: type, definition: SchemaClass) -> None:
    """Give a row the ids of the rows each of its links names, lowest first.

    They go where a slot naming a single row keeps its id (``column_name``),
    read-only. The rows must have been flushed, or they have no ids to sort.
    """
    for slot in definition.slots:
        if is_link(slot):
            ids = _linked_ids(slot.name, CLASSES[slot.range].identifier)
            setattr(model, column_name(definition.name, slot.name), ids)


def _apply_lasting_ids(model: type) -> None:
    """Keep the id of a deleted row from being given to a new one.

    SQLite reuses the highest id once its row is gone, unless the table is
    told to count on. An id can outlast its row: an upload on its way names
    the observation it is for, and an image's file is kept under its id.
    """
    table = model.__table__
    [*others, key] = table.primary_key.columns
    if not others and isinstance(key.type, Integer):
        table.dialect_options["sqlite"]["autoincrement"] = True


def _apply_edit_version(experiment: type) -> None:
    """Count the saves made to an experiment, starting from the one that created it."""
    if "edit_version" not in experiment.__table__.c:
        experiment.edit_version = Column(Integer, nullable=False, default=1)


def apply_schema_constraints() -> None:
    """Attach schema-declared unique keys, timestamps, cascades and link ids.

    Idempotent.
    """
    models = {mapper.class_.__name__: mapper.class_ for mapper in Base.registry.mappers}
    mapped = [
        (models[class_name], definition)
        for class_name, definition in CLASSES.items()
        if class_name in models
    ]
    # First, and for every model, because the steps after it configure the mappers.
    for model, definition in mapped:
        _apply_owned_cascades(model, definition)
    for model, definition in mapped:
        _apply_unique_keys(model, definition)
        _apply_child_cascades(model)
        _apply_link_ids(model, definition)
        _apply_lasting_ids(model)
        if TIMESTAMPED in definition.annotations:
            _apply_timestamps(model)
    _apply_edit_version(models["Experiment"])
