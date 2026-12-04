"""The docs' diagram layout has to account for every class in the schema."""

from pathlib import Path

import pytest
from linkml_runtime import SchemaView

from zapp_schema import SCHEMA_PATH
from zapp_schema.diagram_gen import LayoutError, parse_layout, render, validate

LAYOUT = Path(__file__).resolve().parents[1] / "docs" / "diagram-layout.yaml"


def test_the_layout_describes_the_schema() -> None:
    page = render(SchemaView(str(SCHEMA_PATH)), LAYOUT)

    assert '<div class="zapp-diagram">' in page
    assert "## Study {: .zapp-concept }" in page


def test_a_class_left_out_of_the_layout_is_an_error() -> None:
    view = SchemaView(str(SCHEMA_PATH))
    nodes = parse_layout([{"class": "Study"}], view)

    with pytest.raises(LayoutError, match="Experiment"):
        validate(nodes, [], view)


def test_a_class_the_schema_does_not_have_is_an_error() -> None:
    view = SchemaView(str(SCHEMA_PATH))

    with pytest.raises(LayoutError, match="ExposureRoute"):
        validate(parse_layout([{"class": "ExposureRoute"}], view), [], view)
