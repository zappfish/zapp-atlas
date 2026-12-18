"""Pydantic model generator for the API's request and response shapes.

Extends LinkML's PydanticGenerator to emit, beside each class, the variants the
API speaks in:

* ``Input`` -- what the API accepts for a class: the slots the API layout
  says a body carries, with nested entities as their own Input variants.
* ``Read`` -- what the API returns: every field, nested classes as their Read
  variants, built straight from ORM rows (``from_attributes=True``). A field
  holding the id of a row elsewhere is read from where the row keeps that id
  (``Slot.attribute``), since the row's attribute of the slot's own name is
  the other row itself.
* ``Summary`` -- a Read without the resources beneath it, for listing.
"""

import re
from dataclasses import dataclass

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
from zapp_atlas.api.layout import SlotKind, layout

READBASEMODEL_SRC = """class ReadBaseModel(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        extra="ignore",
        arbitrary_types_allowed=True,
        use_enum_values=True,
    )"""


def _descendants(template: PydanticModule, sv: SchemaView, bases: set[str]) -> set[str]:
    """The concrete classes descending from any of ``bases``."""
    return {
        name
        for name in template.classes
        if not sv.get_class(name).abstract and bases & set(sv.class_ancestors(name))
    }


def _variant(
    cls: PydanticClass,
    suffix: str,
    *,
    base: str,
    description: str,
    without: set[str],
    nested: set[str],
    nested_suffix: str,
    read_from: dict[str, str] | None = None,
) -> PydanticClass:
    """A copy of ``cls`` minus some attributes, its nested classes swapped for theirs.

    ``read_from`` names, for a variant built from ORM rows, the row attribute
    behind each field that is not kept under the field's own name.
    """
    return PydanticClass(
        name=f"{cls.name}{suffix}",
        bases=base,
        description=description,
        attributes={
            name: _read_from(
                _with_nested_variants(attr, nested, nested_suffix), (read_from or {}).get(name)
            )
            for name, attr in (cls.attributes or {}).items()
            if name not in without
        }
        or None,
    )


def _read_from(attr: PydanticAttribute, row_attribute: str | None) -> PydanticAttribute:
    if row_attribute is None:
        return attr
    annotated = f'Annotated[{attr.range}, Field(validation_alias="{row_attribute}")]'
    return attr.model_copy(update={"range": annotated})


def _with_nested_variants(
    attr: PydanticAttribute, class_names: set[str], suffix: str
) -> PydanticAttribute:
    """Point the class references in an attribute's type at their suffixed variants."""
    if not attr.range:
        return attr.model_copy()
    # One pass over whole words, so ``Control`` is not rewritten inside ``ControlImage``.
    swapped = re.sub(
        r"\b\w+\b",
        lambda word: word[0] + suffix if word[0] in class_names else word[0],
        attr.range,
    )
    return attr.model_copy(update={"range": swapped})


@dataclass
class CrudPydanticGenerator(PydanticGenerator):
    """PydanticGenerator subclass that adds the Input, Read and Summary variants."""

    def before_render_template(self, template: PydanticModule, sv: SchemaView) -> PydanticModule:
        lay = layout()
        entities = _descendants(template, sv, {"ZappEntity"})
        readable = _descendants(template, sv, {"ZappEntity", "OntologyEntity", "QuantityValue"})

        classes: dict[str, PydanticClass] = {}
        for name, cls in template.classes.items():
            classes[name] = cls
            beneath = {s.name for s in lay.slots(name) if s.kind is SlotKind.RESOURCE}
            carried = {s.name for s in lay.body_slots(name)}
            kept_elsewhere = {s.name: s.attribute for s in lay.slots(name) if s.attribute != s.name}

            if name in entities:
                classes[f"{name}Input"] = _variant(
                    cls,
                    "Input",
                    base="ConfiguredBaseModel",
                    description=f"What the API accepts for {name}.",
                    without=set(cls.attributes or {}) - carried,
                    nested=entities,
                    nested_suffix="Input",
                )
            if name in readable:
                classes[f"{name}Read"] = _variant(
                    cls,
                    "Read",
                    base="ReadBaseModel",
                    description=f"What the API returns for {name}, with everything beneath it.",
                    without=set(),
                    nested=readable,
                    nested_suffix="Read",
                    read_from=kept_elsewhere,
                )
            if beneath:
                classes[f"{name}Summary"] = _variant(
                    cls,
                    "Summary",
                    base="ReadBaseModel",
                    description=f"What the API returns for {name} alone.",
                    without=beneath,
                    nested=readable,
                    nested_suffix="Read",
                    read_from=kept_elsewhere,
                )

        template.injected_classes = [*(template.injected_classes or []), READBASEMODEL_SRC]
        template.python_imports += Import(module="typing", objects=[ObjectImport(name="Annotated")])
        template.classes = classes
        return template


@click.command()
@click.argument("yamlfile")
def cli(yamlfile: str) -> None:
    """Generate Pydantic models with the API's variants."""
    gen = CrudPydanticGenerator(schema=yamlfile)
    print(gen.serialize())


if __name__ == "__main__":
    cli()
