"""Saving any level of the study tree, driven by the layout.

Nothing here names a slot. ``assign`` walks the slots the layout says a class's
request body carries and stores each according to its kind, so a slot added to
the schema is persisted without a matching edit here. What a body does not
carry because the server works it out (``SlotKind.DERIVED``) is set by the
class's entry in ``_DERIVE``.
"""

from collections.abc import Callable, Iterator
from functools import partial

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from zapp_atlas.api.errors import SchemaRuleViolation
from zapp_atlas.api.fish import describe_from_zfin
from zapp_atlas.api.layout import Slot, SlotKind, layout
from zapp_atlas.api.stages import check_stage_order
from zapp_atlas.api.terms import checked, term_values
from zapp_atlas.schema import sqla
from zapp_atlas.schema.meta import CLASSES
from zapp_atlas.schema.metamodel import AllOf, AnyOf, Condition, Equals, Presence
from zapp_atlas.schema.sqla import Base

# What is done to a class's row once the body has been stored on it: its
# derived slots are set, or a rule the schema cannot state is checked.
_DERIVE: dict[str, Callable[[Session, Base], None]] = {
    "Fish": describe_from_zfin,
    "ExposureEvent": check_stage_order,
}


def build(session: Session, class_name: str, body: BaseModel) -> Base:
    """A new row for ``body``, with everything it owns."""
    row = getattr(sqla, class_name)()
    assign(session, class_name, row, body)
    return row


def assign(session: Session, class_name: str, row: Base, body: BaseModel) -> None:
    """Make ``row`` say what ``body`` says.

    Everything the row owned before is replaced, and the cascades declared in
    ``schema.constraints`` delete what is left behind. The next level down is
    not part of a body and is left alone.
    """
    for slot in layout().body_slots(class_name):
        setattr(row, slot.attribute, _stored(session, slot, getattr(body, slot.name)))
    _check_rules(class_name, row)
    if class_name in _DERIVE:
        _DERIVE[class_name](session, row)


def _stored(session: Session, slot: Slot, value: object) -> object:
    convert: Callable[[object], object]
    match slot.kind:
        case SlotKind.VALUE:
            convert = partial(_value, session, slot)
        case SlotKind.OWNED:
            convert = partial(build, session, slot.range)
        case SlotKind.REFERENCE:
            convert = partial(_shared, session, slot.range)
    if slot.multivalued:
        return [convert(item) for item in value or []]
    return None if value is None else convert(value)


def _value(session: Session, slot: Slot, value: object) -> object:
    """Blank text is no text at all, and a term is one its slot may hold."""
    if not isinstance(value, str):
        return value
    text = value.strip() or None
    if text is not None and slot.prefixes:
        checked(session.info["labels"], slot.prefixes, text)
    return text


def _shared(session: Session, class_name: str, body: BaseModel) -> Base:
    """The shared row ``body`` identifies, created from it if this is the first use."""
    model = getattr(sqla, class_name)
    identifier = CLASSES[class_name].identifier
    values = term_values(session, class_name, body)
    existing = session.scalars(
        select(model).where(getattr(model, identifier) == values[identifier])
    ).first()
    if existing is not None:
        # The row says what the bundle says now, whoever first named the term.
        for name, value in values.items():
            setattr(existing, name, value)
        return existing
    row = model(**values)
    # Added straight away so a second use in the same request finds this one.
    session.add(row)
    return row


def study_of(session: Session, level_name: str, row: Base) -> sqla.Study:
    """The study a row sits in, however many levels down it is."""
    level = layout().levels[level_name]
    while level.parent is not None:
        # ``gen-sqla`` names a child's foreign key after its parent's class.
        parent_id = getattr(row, f"{level.parent.name}_id")
        row = session.get_one(getattr(sqla, level.parent.name), parent_id)
        level = level.parent
    return row


def images_within(class_name: str, row: Base) -> Iterator[Base]:
    """Every image at or beneath a row, whose stored files outlive the rows."""
    if class_name == "Image":
        yield row
    for slot in layout().slots(class_name):
        if slot.kind is SlotKind.LEVEL:
            for child in getattr(row, slot.name):
                yield from images_within(slot.range, child)


# Class-level rules. LinkML's pydanticgen does not turn a schema ``rule`` into a
# validator, so they are evaluated here, against the row as it is about to be
# stored.


def _check_rules(class_name: str, row: Base) -> None:
    for rule in CLASSES[class_name].rules:
        if (rule.when is None or _holds(rule.when, row)) and not _holds(rule.then, row):
            raise SchemaRuleViolation(f"{class_name}: {rule.description}")


def _holds(condition: Condition, row: Base) -> bool:
    match condition:
        case Presence(slot, present):
            return (getattr(row, slot) is not None) == present
        case Equals(slot, value):
            return getattr(row, slot) == value
        case AllOf(conditions):
            return all(_holds(c, row) for c in conditions)
        case AnyOf(conditions):
            return any(_holds(c, row) for c in conditions)
