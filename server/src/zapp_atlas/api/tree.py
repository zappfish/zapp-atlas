"""Saving any resource of the study tree, driven by the layout.

Nothing here names a slot. ``assign`` walks the slots the layout says a class's
request body carries and stores each according to its kind, so a slot added to
the schema is persisted without a matching edit here. What a body does not
carry because the server works it out (``SlotKind.DERIVED``) is set by the
class's entry in ``_DERIVE``. A link to rows that exist in their own right
(``SlotKind.LINK``) is made by an entry in ``_LINK``, once the rows it is
between are there.

What a row owns is replaced when the row is saved again, with one exception:
the rows of a list the layout says is given in full keep their ids. An entry
of such a list names the saved row it is, and that row is changed in place,
so what hangs from it by another route (an observation's images) stays.
"""

from collections.abc import Callable, Iterator
from functools import partial

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from zapp_atlas.api.controls import link_controls, no_control_images_yet
from zapp_atlas.api.errors import SchemaRuleViolation, at
from zapp_atlas.api.fish import describe_from_zfin
from zapp_atlas.api.layout import Slot, SlotKind, layout
from zapp_atlas.api.stages import check_order
from zapp_atlas.api.terms import checked, term_values
from zapp_atlas.schema import sqla
from zapp_atlas.schema.meta import CLASSES
from zapp_atlas.schema.metamodel import AllOf, AnyOf, Condition, Equals, Presence
from zapp_atlas.schema.sqla import Base

# What is done to a class's row once the body has been stored on it: its
# derived slots are set, or a rule the schema cannot state is checked.
_DERIVE: dict[str, Callable[[Session, Base], None]] = {
    "Fish": describe_from_zfin,
    "ExposureEvent": check_order,
}

# What makes the links named in a class's body, or in the bodies of what it
# owns, once the body has been stored on its row.
_LINK: dict[str, Callable[[Session, Base, BaseModel], None]] = {
    "Experiment": link_controls,
    "Image": no_control_images_yet,
}


def build(session: Session, class_name: str, body: BaseModel) -> Base:
    """A new row for ``body``, with everything it owns."""
    row = getattr(sqla, class_name)()
    assign(session, class_name, row, body)
    return row


def assign(session: Session, class_name: str, row: Base, body: BaseModel) -> None:
    """Make ``row`` say what ``body`` says.

    What the row owned before and the body does not keep is replaced, and the
    cascades declared in ``schema.constraints`` delete what is left behind. A
    resource beneath this one is not part of a body and is left alone.
    """
    for slot in layout().stored_slots(class_name):
        sent = getattr(body, slot.name)
        with at(slot.name):
            if layout().is_replacement_list(slot):
                stored = _reconciled(session, slot, getattr(row, slot.attribute), sent)
            else:
                stored = _stored(session, slot, sent)
            setattr(row, slot.attribute, stored)
    _check_rules(class_name, row)
    if class_name in _DERIVE:
        _DERIVE[class_name](session, row)
    if class_name in _LINK:
        _LINK[class_name](session, row, body)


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
        stored = []
        for index, item in enumerate(value or []):
            with at(index):
                stored.append(convert(item))
        return stored
    return None if value is None else convert(value)


def _reconciled(
    session: Session, slot: Slot, held: list[Base], entries: list[BaseModel]
) -> list[Base]:
    """The rows of a list given in full, in the order given.

    An entry with the id of a row the list holds is that row, changed to say
    what the entry says. An entry with no id, or a key below zero, is a new
    row. An id is good only for the list it was saved in: one from anywhere
    else is refused in the same words as one that was never assigned.
    """
    saved = {row.id: row for row in held}
    rows: list[Base] = []
    for position, entry in enumerate(entries):
        with at(position):
            if entry.id is None or entry.id < 0:
                row = build(session, slot.range, entry)
            elif entry.id not in saved:
                raise SchemaRuleViolation(
                    f"{slot.range}: nothing saved here has the id {entry.id}.", ("id",)
                )
            elif saved[entry.id] in rows:
                raise SchemaRuleViolation(
                    f"{slot.range}: the id {entry.id} is given twice.", ("id",)
                )
            else:
                row = saved[entry.id]
                assign(session, slot.range, row, entry)
            # The list is given in full, so where a row stands in it is its place.
            row.position = position
            rows.append(row)
    return rows


def omitted(class_name: str, row: Base, body: BaseModel) -> Iterator[tuple[str, Base]]:
    """The saved rows ``body`` leaves out of the lists it gives in full, with
    the class of each. Saving the body deletes them and all they hold."""
    for slot in layout().stored_slots(class_name):
        if not layout().is_replacement_list(slot):
            continue
        kept = {entry.id: entry for entry in getattr(body, slot.name)}
        for held in getattr(row, slot.attribute):
            if held.id in kept:
                yield from omitted(slot.range, held, kept[held.id])
            else:
                yield slot.range, held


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


def study_of(session: Session, class_name: str, row: Base) -> sqla.Study:
    """The study a row of the tree sits in, however far down it is."""
    while (container := layout().container(class_name)) is not None:
        # ``gen-sqla`` names a child's foreign key after the class that holds it.
        holder_id = getattr(row, f"{container.class_name}_id")
        row = session.get_one(getattr(sqla, container.class_name), holder_id)
        class_name = container.class_name
    return row


def images_within(class_name: str, row: Base) -> Iterator[sqla.Image]:
    """Every image at or beneath a row, whose stored files outlive the rows."""
    if class_name == "Image":
        yield row
    for slot in layout().leading_to(class_name, "Image"):
        for held in getattr(row, slot.name):
            yield from images_within(slot.range, held)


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
