"""A class's links to its own rows need both joins written out.

``gen-sqla`` declares ``Image.control_images`` with its association table
alone, which SQLAlchemy cannot map; ``sqla_post`` adds the joins. These tests
hold that in place, and hold the generated file to the schema it came from.
"""

from pathlib import Path

import pytest

from zapp_schema import SCHEMA_PATH
from zapp_schema.sqla_post import (
    OrderedList,
    SelfLink,
    join_self_links,
    keep_order,
    ordered_lists,
    self_links,
)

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


GROUPS = OrderedList("Experiment", "treatment_groups", "TreatmentGroup")

GENERATED_LIST = """\
class Experiment(ZappEntity):
    __tablename__ = "Experiment"

    treatment_groups: Mapped[list[TreatmentGroup]] = relationship(foreign_keys="[TreatmentGroup.Experiment_id]")


class TreatmentGroup(ZappEntity):
    __tablename__ = "TreatmentGroup"

    id: Mapped[int] = mapped_column(Integer(), primary_key=True)
"""


def test_the_lists_that_keep_their_order_are_the_layouts() -> None:
    assert ordered_lists() == [
        GROUPS,
        OrderedList("TreatmentGroup", "exposures", "ExposureEvent"),
        OrderedList("TreatmentGroup", "observations", "Observation"),
    ]


def test_an_ordered_lists_rows_get_a_position_and_are_read_by_it() -> None:
    kept = keep_order(GENERATED_LIST, [GROUPS])

    assert 'order_by="TreatmentGroup.position, TreatmentGroup.id")' in kept
    assert kept.count("position: Mapped[int] = mapped_column(Integer(), default=0)") == 1
    # On the class of the rows, not the one that holds them.
    assert kept.index("position: Mapped[int]") > kept.index("class TreatmentGroup")


def test_a_list_or_its_class_that_cannot_be_found_is_an_error() -> None:
    with pytest.raises(ValueError, match="Experiment.treatment_groups, found 0"):
        keep_order("class Experiment(ZappEntity):\n    pass\n", [GROUPS])
    without_class = GENERATED_LIST.partition("class TreatmentGroup")[0]
    with pytest.raises(ValueError, match="TreatmentGroup, found 0"):
        keep_order(without_class, [GROUPS])


def test_the_generated_models_agree_with_the_schema() -> None:
    models = SERVER_MODELS.read_text()

    for link in self_links(SCHEMA_PATH):
        assert link.joined in models
        assert link.generated not in models
    for ordered in ordered_lists():
        assert ordered.ordered in models
        assert ordered.generated not in models
        assert ordered.positioned in models
