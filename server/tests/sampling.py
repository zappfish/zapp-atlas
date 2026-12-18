"""Request bodies built from the schema itself.

A test that writes its bodies out by hand covers the slots someone remembered.
These cover every slot the schema declares, so a slot added later is exercised
without anyone editing a test.
"""

from zapp_atlas.api.layout import Slot, SlotKind, layout
from zapp_atlas.schema.meta import CLASSES, ENUMS

_SCALARS = {
    "string": "some text",
    "integer": 1,
    "float": 1.5,
    "boolean": True,
    "uriorcurie": "EXAMPLE:1",
}


def sample(class_name: str, *, full: bool) -> dict[str, object]:
    """A body for a class: every slot it carries, or only the required ones."""
    lay = layout()
    carried = lay.slots(class_name) if lay.is_shared(class_name) else lay.body_slots(class_name)
    made: dict[str, object] = {}
    for slot in carried:
        if slot.kind is SlotKind.LINK:
            # A link names rows that have to exist before it is made.
            continue
        if full or CLASSES[class_name].slot(slot.name).required:
            value = _value(class_name, slot)
            made[slot.name] = [value] if slot.multivalued else value
        elif lay.is_replacement_list(slot):
            made[slot.name] = []
    return made


def _value(class_name: str, slot: Slot) -> object:
    # As the class has it: a slot's example may be the class's own.
    examples = CLASSES[class_name].slot(slot.name).examples
    if slot.kind is not SlotKind.VALUE:
        return sample(slot.range, full=True)
    if examples:
        return examples[0]
    if slot.range in ENUMS:
        return ENUMS[slot.range].values[0].text
    if slot.range in CLASSES:
        return 1  # the id of a row that lives elsewhere
    return _SCALARS[slot.range]
