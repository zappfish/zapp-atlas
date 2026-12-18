"""Pydantic model generator for the API's request and response shapes.

LinkML's own model of a class is what the API returns for it, read from ORM
rows. This generator adds two things to LinkML's output:

* A field holding the id of a row elsewhere is read from where a row keeps
  that id (``Slot.attribute``), since the row's attribute of the slot's own
  name is the other row itself.
* ``Input`` -- what the API accepts for a class: the slots the API layout
  says a body carries, with nested entities as their own Input variants.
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
from zapp_atlas.api.layout import layout


def _descendants(template: PydanticModule, sv: SchemaView, bases: set[str]) -> set[str]:
    """The concrete classes descending from any of ``bases``."""
    return {
        name
        for name in template.classes
        if not sv.get_class(name).abstract and bases & set(sv.class_ancestors(name))
    }


def _input(cls: PydanticClass, carried: set[str], entities: set[str]) -> PydanticClass:
    """A copy of ``cls`` with the slots a body carries, its nested classes swapped for theirs."""
    return PydanticClass(
        name=f"{cls.name}Input",
        bases="ConfiguredBaseModel",
        description=f"What the API accepts for {cls.name}.",
        attributes={
            name: _with_nested_variants(attr, entities, "Input")
            for name, attr in (cls.attributes or {}).items()
            if name in carried
        }
        or None,
    )


def _read_from_rows(cls: PydanticClass, kept_elsewhere: dict[str, str]) -> None:
    """Have each field a row keeps under another name read from there too."""
    for name, row_attribute in kept_elsewhere.items():
        attr = cls.attributes[name]
        annotated = f'Annotated[{attr.range}, Field(validation_alias="{row_attribute}")]'
        cls.attributes[name] = attr.model_copy(update={"range": annotated})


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
class ModelGenerator(PydanticGenerator):
    """PydanticGenerator subclass that adds the Input variants."""

    def before_render_template(self, template: PydanticModule, sv: SchemaView) -> PydanticModule:
        lay = layout()
        entities = _descendants(template, sv, {"ZappEntity"})

        # Before the classes are made readable from rows: a body names a slot
        # by its own name only.
        inputs = {
            f"{name}Input": _input(cls, {s.name for s in lay.body_slots(name)}, entities)
            for name, cls in template.classes.items()
            if name in entities
        }
        for name, cls in template.classes.items():
            _read_from_rows(
                cls, {s.name: s.attribute for s in lay.slots(name) if s.attribute != s.name}
            )

        template.python_imports += Import(module="typing", objects=[ObjectImport(name="Annotated")])
        template.classes = {**template.classes, **inputs}
        return template


@click.command()
@click.argument("yamlfile")
def cli(yamlfile: str) -> None:
    """Generate Pydantic models with the API's variants."""
    gen = ModelGenerator(schema=yamlfile)
    print(gen.serialize())


if __name__ == "__main__":
    cli()
