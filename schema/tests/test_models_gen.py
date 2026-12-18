"""The API's Pydantic models: LinkML's own, with the Input variants beside them."""

from dataclasses import dataclass, field
from pathlib import Path

from linkml.generators.pydanticgen.pydanticgen import PydanticGenerator
from linkml.generators.pydanticgen.template import PydanticClass, PydanticModule
from linkml_runtime.utils.schemaview import SchemaView
from zapp_atlas.schema.meta import CLASSES

from zapp_schema import SCHEMA_PATH
from zapp_schema.models_gen import ModelGenerator, field_type

SERVER_MODELS = Path(__file__).resolve().parents[2] / "server/src/zapp_atlas/schema/_gen/models.py"


@dataclass
class _AsLinkmlHasThem(PydanticGenerator):
    """Keeps the classes LinkML made, before anything is added to them."""

    classes: dict[str, PydanticClass] = field(default_factory=dict)

    def before_render_template(self, template: PydanticModule, sv: SchemaView) -> PydanticModule:
        self.classes = template.classes
        return template


def test_the_servers_models_are_what_the_generator_writes(monkeypatch) -> None:
    # The models record the schema's path as it was given, which is by name.
    monkeypatch.chdir(SCHEMA_PATH.parent)
    generated = ModelGenerator(schema=SCHEMA_PATH.name).serialize()
    assert SERVER_MODELS.read_text() == f"# GENERATED FILE. DO NOT EDIT.\n{generated}\n"


def test_a_fields_type_is_written_as_linkml_writes_it() -> None:
    """An Input's field is LinkML's own with another type inside. Written
    around the type LinkML put there, it has to come out as LinkML's."""
    generator = _AsLinkmlHasThem(schema=str(SCHEMA_PATH))
    generator.serialize()
    checked = 0

    for class_name, cls in generator.classes.items():
        for name, attr in (cls.attributes or {}).items():
            slot = CLASSES[class_name].slot(name)
            if slot.range in CLASSES:
                inner = slot.range if slot.inlined else "int"
            elif slot.range == "float":
                inner = "float"
            else:
                continue
            assert field_type(inner, attr, required=bool(attr.required)) == attr.range
            checked += 1

    assert checked
