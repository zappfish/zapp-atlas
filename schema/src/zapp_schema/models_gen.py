"""Pydantic models for the API.

LinkML's own model of a class is what the API returns for it, read from ORM
rows. This generator adds three things to LinkML's output:

* A number is finite. JSON has no other kind, so an infinity that was stored
  could not be returned.
* A field holding the id of a row elsewhere is read from where a row keeps
  that id (``Slot.attribute``), since the row's attribute of the slot's own
  name is the other row itself.
* ``<Class>Input``, what the API accepts for a class, wherever that differs
  from the class's own model. It has the slots the API layout says a body
  carries. A row elsewhere is named by a strict id, and a list of rows that
  keep their ids between saves is required, each row saying which it is.
"""

from dataclasses import dataclass
from functools import cache

import click
from linkml.generators.pydanticgen.pydanticgen import PydanticGenerator
from linkml.generators.pydanticgen.template import (
    Import,
    ObjectImport,
    PydanticAttribute,
    PydanticClass,
    PydanticModule,
)
from linkml_runtime.utils.schemaview import SchemaView
from zapp_atlas.api.layout import BODIES, RECONCILED, Layout, Slot, SlotKind, layout

SAVED_ROW = "The saved row this entry is. Left out, a new row is created."
KEYED_ROW = (
    "The saved row this entry is. Left out or below zero, a new row is created;"
    " below zero, it is a key the rest of the request can refer to the row by."
)


def field_type(inner: str, attr: PydanticAttribute, *, required: bool) -> str:
    """A field's type as LinkML writes it, around another inner type."""
    held = f"list[{inner}]" if attr.multivalued else inner
    return held if required else f"Optional[{held}]"


def _finite(cls: PydanticClass, lay: Layout) -> None:
    for slot in lay.slots(cls.name):
        if slot.range == "float":
            attr = cls.attributes[slot.name]
            finite = field_type("FiniteFloat", attr, required=attr.required)
            cls.attributes[slot.name] = attr.model_copy(update={"range": finite})


def _read_from_rows(cls: PydanticClass, lay: Layout) -> None:
    """Have each field a row keeps under another name read from there too."""
    for slot in lay.slots(cls.name):
        if slot.attribute != slot.name:
            attr = cls.attributes[slot.name]
            aliased = f'Annotated[{attr.range}, Field(validation_alias="{slot.attribute}")]'
            cls.attributes[slot.name] = attr.model_copy(update={"range": aliased})


def _id_type(class_name: str, lay: Layout) -> str:
    return "RowKey" if lay.is_keyed(class_name) else "RowId"


def _inputs(classes: dict[str, PydanticClass], lay: Layout) -> dict[str, PydanticClass]:
    """The Input variants of the classes in ``BODIES`` and of what their bodies reach."""
    found: dict[str, PydanticClass] = {}

    @cache
    def model(class_name: str) -> str:
        """The model a body gives for a class: its own, or its Input variant."""
        cls = classes[class_name]
        attributes = {
            slot.name: carried(slot, cls.attributes[slot.name])
            for slot in lay.body_slots(class_name)
        }
        if class_name in RECONCILED:
            entry = cls.attributes["id"].model_copy(
                update={
                    "range": f"Optional[{_id_type(class_name, lay)}]",
                    "identifier": False,
                    "required": False,
                    "description": KEYED_ROW if lay.is_keyed(class_name) else SAVED_ROW,
                }
            )
            attributes = {"id": entry, **attributes}
        if attributes == cls.attributes:
            return class_name
        found[f"{class_name}Input"] = PydanticClass(
            name=f"{class_name}Input",
            bases="ConfiguredBaseModel",
            description=f"What the API accepts for {class_name}.",
            attributes=attributes,
        )
        return f"{class_name}Input"

    def carried(slot: Slot, attr: PydanticAttribute) -> PydanticAttribute:
        """A slot's field as a body gives it."""
        required = attr.required
        match slot.kind:
            case SlotKind.OWNED | SlotKind.REFERENCE:
                inner = model(slot.range)
                required = required or lay.is_replacement_list(slot)
            case SlotKind.VALUE | SlotKind.LINK if slot.range in classes:
                inner = _id_type(slot.range, lay)
            case _:
                return attr
        return attr.model_copy(
            update={"range": field_type(inner, attr, required=required), "required": required}
        )

    for class_name in BODIES:
        model(class_name)
    return found


@dataclass
class ModelGenerator(PydanticGenerator):
    """LinkML's models, readable from ORM rows, and the Input variants."""

    def before_render_template(self, template: PydanticModule, sv: SchemaView) -> PydanticModule:
        lay = layout()
        for cls in template.classes.values():
            _finite(cls, lay)
        # Before the classes are made readable from rows: a body names a slot
        # by its own name only.
        inputs = _inputs(template.classes, lay)
        for cls in template.classes.values():
            _read_from_rows(cls, lay)
        template.classes = {**template.classes, **inputs}
        template.python_imports += Import(module="typing", objects=[ObjectImport(name="Annotated")])
        template.python_imports += Import(
            module="pydantic", objects=[ObjectImport(name="FiniteFloat")]
        )
        template.python_imports += Import(
            module="zapp_atlas.schema.ids",
            objects=[ObjectImport(name="RowId"), ObjectImport(name="RowKey")],
        )
        return template


@click.command()
@click.argument("yamlfile")
def cli(yamlfile: str) -> None:
    """Generate the API's Pydantic models."""
    gen = ModelGenerator(schema=yamlfile)
    print(gen.serialize())


if __name__ == "__main__":
    cli()
