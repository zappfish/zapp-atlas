"""Write the schema docs' diagram page: the classes nested as ``docs/diagram-layout.yaml`` draws them.

The layout chooses which classes appear and how they nest; every name and
description on the page is the schema's. Each concrete class has to be drawn or
excluded in the layout, so a class added to the schema stops the build until
it is placed.

The page's markup is ``docs/page.md.jinja`` and its styles ``docs/diagram.css``,
beside the layout.

    python -m zapp_schema.diagram_gen SCHEMA.yaml LAYOUT.yaml > schema_diagram.md
"""

import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader
from linkml_runtime import SchemaView

TEMPLATE = "page.md.jinja"
STYLESHEET = "diagram.css"

# One tint per level: Study > Experiment > Treatment Group > what is recorded of it.
MAX_TINTED_DEPTH = 4


class LayoutError(Exception):
    """The layout and the schema disagree."""


def slugify(text: str) -> str:
    """The heading anchor mkdocs makes of ``text``."""
    slug = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    return re.sub(r"[\s_]+", "-", slug)


def describe(view: SchemaView, class_name: str) -> str:
    definition = view.get_class(class_name)
    return " ".join((definition.description or "").split()) if definition else ""


@dataclass(frozen=True)
class Node:
    """One box in the diagram, what ``page.md.jinja`` renders."""

    class_name: str
    label: str
    description: str
    depth: int
    children: tuple["Node", ...]

    @property
    def anchor(self) -> str:
        return slugify(self.label)

    @property
    def tint(self) -> int:
        return min(self.depth, MAX_TINTED_DEPTH - 1)

    @property
    def cards(self) -> list["Node"]:
        """Children with nothing nested inside them."""
        return [child for child in self.children if not child.children]

    @property
    def levels(self) -> list["Node"]:
        """Children that contain classes of their own."""
        return [child for child in self.children if child.children]


def parse_layout(entries: list[dict[str, Any]], view: SchemaView, depth: int = 0) -> list[Node]:
    """The ``diagram:`` tree of the layout, as nodes."""
    nodes = []
    for entry in entries:
        if "class" not in entry:
            raise LayoutError(f"layout entry needs a `class`: {entry!r}")
        name = entry["class"]
        definition = view.get_class(name)
        # The layout's label, then the schema's title, then the class name.
        label = entry.get("label") or (definition.title if definition else None) or name
        nodes.append(
            Node(
                class_name=name,
                label=label,
                description=describe(view, name),
                depth=depth,
                children=tuple(parse_layout(entry.get("contains", []), view, depth + 1)),
            )
        )
    return nodes


def walk(nodes: list[Node] | tuple[Node, ...]) -> Iterator[Node]:
    for node in nodes:
        yield node
        yield from walk(node.children)


def _listing(names: list[str]) -> str:
    return "\n".join(f"  - {name}" for name in names)


def validate(nodes: list[Node], excluded: list[str], view: SchemaView) -> None:
    """Raise ``LayoutError`` if the layout no longer describes the schema."""
    schema_classes = view.all_classes(imports=False)
    concrete = {name for name, c in schema_classes.items() if not c.abstract}
    placed = [node.class_name for node in walk(nodes)]
    placed_set = set(placed)
    excluded_set = set(excluded)
    known = set(schema_classes)

    problems = []
    if duplicates := sorted({name for name in placed if placed.count(name) > 1}):
        problems.append(
            f"These classes appear more than once in `diagram:`:\n{_listing(duplicates)}"
        )
    if unknown := sorted((placed_set | excluded_set) - known):
        problems.append(
            "These classes are in the layout but not in the schema (renamed or removed?):\n"
            + _listing(unknown)
        )
    if both := sorted(placed_set & excluded_set):
        problems.append(f"These classes are both drawn and excluded. Pick one:\n{_listing(both)}")
    if unaccounted := sorted(concrete - placed_set - excluded_set):
        problems.append(
            "These classes are in the schema but not in the layout. Add each to `diagram:`\n"
            "to draw it, or to `excluded:` to leave it out:\n"
            + "\n".join(f"  - {name}: {describe(view, name)[:90]}" for name in unaccounted)
        )
    # The page shows descriptions verbatim, so a missing one leaves a hole.
    if undescribed := sorted(
        name for name in (placed_set | excluded_set) & known if not describe(view, name)
    ):
        problems.append(
            f"These classes have no `description:` in the schema:\n{_listing(undescribed)}"
        )
    if problems:
        raise LayoutError("\n\n".join(problems))


def render(view: SchemaView, layout_path: Path) -> str:
    layout = yaml.safe_load(layout_path.read_text())
    nodes = parse_layout(layout["diagram"], view)
    excluded = layout.get("excluded", [])
    validate(nodes, excluded, view)

    assets = layout_path.parent
    env = Environment(loader=FileSystemLoader(assets), trim_blocks=True, lstrip_blocks=True)
    page = env.get_template(TEMPLATE).render(
        intro=layout.get("intro", "").strip(),
        css=(assets / STYLESHEET).read_text().strip(),
        nodes=nodes,
        # Every level in the diagram becomes a section, in the order it is drawn.
        levels=[node for node in walk(nodes) if node.children],
        excluded=[{"name": name, "description": describe(view, name)} for name in sorted(excluded)],
    )
    return page.rstrip() + "\n"


def main() -> None:
    schema_path, layout_path = sys.argv[1:]
    try:
        page = render(SchemaView(schema_path), Path(layout_path))
    except LayoutError as error:
        sys.exit(f"{layout_path} is out of step with the schema:\n\n{error}")
    print(page, end="")


if __name__ == "__main__":
    main()
