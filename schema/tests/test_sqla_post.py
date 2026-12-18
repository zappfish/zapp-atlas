"""A class's links to its own rows need both joins written out.

``gen-sqla`` declares ``Image.control_images`` with its association table
alone, which SQLAlchemy cannot map; ``sqla_post`` adds the joins. These tests
hold that in place, and hold the generated file to the schema it came from.
"""

from pathlib import Path

import pytest

from zapp_schema import SCHEMA_PATH
from zapp_schema.sqla_post import SelfLink, join_self_links, self_links

SERVER_MODELS = Path(__file__).resolve().parents[2] / "server/src/zapp_atlas/schema/_gen/sqla.py"

LINK = SelfLink("Image", "control_images", "id")

GENERATED = """\
class Image(ZappEntity):
    control_images: Mapped[list[Image]] = relationship(secondary="Image_control_images")
"""


def test_the_schemas_self_links_are_found() -> None:
    assert self_links(SCHEMA_PATH) == [LINK]


def test_a_self_link_is_joined_on_each_of_its_columns() -> None:
    joined = join_self_links(GENERATED, [LINK])

    assert 'primaryjoin="Image.id == Image_control_images.c.Image_id"' in joined
    assert 'secondaryjoin="Image.id == Image_control_images.c.control_images_id"' in joined
    assert LINK.generated not in joined


def test_a_relationship_that_cannot_be_found_is_an_error() -> None:
    with pytest.raises(ValueError, match="Image.control_images, found 0"):
        join_self_links("class Image(ZappEntity):\n    pass\n", [LINK])


def test_a_relationship_declared_twice_is_an_error() -> None:
    with pytest.raises(ValueError, match="Image.control_images, found 2"):
        join_self_links(GENERATED + GENERATED, [LINK])


def test_the_generated_models_agree_with_the_schema() -> None:
    models = SERVER_MODELS.read_text()

    for link in self_links(SCHEMA_PATH):
        assert link.joined in models
        assert link.generated not in models
