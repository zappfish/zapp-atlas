"""Post-process ``gen-sqla`` output for the server.

Reads the generator's models on stdin and writes the server's copy on stdout,
given the schema they were generated from.

**A class's links to its own rows get explicit joins.** A multivalued
reference from a class to itself (``Image.control_images``) is kept in an
association table with two foreign keys to the one table. The generator
writes ``relationship(secondary=...)`` alone, and SQLAlchemy will not guess
which key is which. The linking row is in ``<Class>_<identifier>`` and the
row it links to in ``<slot>_<identifier>``, so both joins are written out.

**A list of rows that keep their ids keeps its order.** Which lists those are
is the API layout's to say. Each row in one has a ``position``, which is no
part of the schema, and the list is read back by it.
"""

import sys
from dataclasses import dataclass
from pathlib import Path

from linkml_runtime import SchemaView
from zapp_atlas.api.layout import layout
from zapp_atlas.schema.meta import CLASSES


@dataclass(frozen=True)
class SelfLink:
    """A multivalued reference from a class to its own rows."""

    class_name: str
    slot: str
    identifier: str

    @property
    def table(self) -> str:
        return f"{self.class_name}_{self.slot}"

    @property
    def generated(self) -> str:
        """The relationship as ``gen-sqla`` declares it."""
        return (
            f'{self.slot}: Mapped[list[{self.class_name}]] = relationship(secondary="{self.table}")'
        )

    @property
    def joined(self) -> str:
        own = f"{self.class_name}.{self.identifier}"
        columns = f"{self.table}.c"
        return (
            f"{self.slot}: Mapped[list[{self.class_name}]] = relationship("
            f'secondary="{self.table}", '
            f'primaryjoin="{own} == {columns}.{self.class_name}_{self.identifier}", '
            f'secondaryjoin="{own} == {columns}.{self.slot}_{self.identifier}")'
        )


def self_links(schema_path: Path) -> list[SelfLink]:
    view = SchemaView(str(schema_path))
    return [
        SelfLink(class_name, slot.name, view.get_identifier_slot(class_name).name)
        for class_name in view.all_classes()
        for slot in view.class_induced_slots(class_name)
        if slot.multivalued and not slot.inlined and slot.range == class_name
    ]


def join_self_links(source: str, links: list[SelfLink]) -> str:
    """Write out both joins of each link's relationship."""
    for link in links:
        source = _replace_once(
            source, link.generated, link.joined, f"{link.class_name}.{link.slot}"
        )
    return source


@dataclass(frozen=True)
class OrderedList:
    """A list of rows read back in the order they were given."""

    holder: str
    slot: str
    held: str

    @property
    def generated(self) -> str:
        """The relationship as ``gen-sqla`` declares it."""
        return (
            f"{self.slot}: Mapped[list[{self.held}]] = "
            f'relationship(foreign_keys="[{self.held}.{self.holder}_id]")'
        )

    @property
    def ordered(self) -> str:
        """By position, and by id among rows that were never given one."""
        return self.generated[:-1] + f', order_by="{self.held}.position, {self.held}.id")'

    @property
    def table(self) -> str:
        """Where the class of the rows begins its columns."""
        return f'    __tablename__ = "{self.held}"\n'

    @property
    def positioned(self) -> str:
        return f"{self.table}\n    position: Mapped[int] = mapped_column(Integer(), default=0)\n"


def ordered_lists() -> list[OrderedList]:
    lay = layout()
    return [
        OrderedList(class_name, slot.name, slot.range)
        for class_name, definition in CLASSES.items()
        if not definition.abstract
        for slot in lay.slots(class_name)
        if lay.is_replacement_list(slot)
    ]


def keep_order(source: str, lists: list[OrderedList]) -> str:
    """Give each list's rows a position, and read the list back by it."""
    for ordered in lists:
        source = _replace_once(
            source, ordered.generated, ordered.ordered, f"{ordered.holder}.{ordered.slot}"
        )
        source = _replace_once(source, ordered.table, ordered.positioned, ordered.held)
    return source


def _replace_once(source: str, old: str, new: str, what: str) -> str:
    """Replace what has to be declared exactly once.

    Anything else means the generator's output changed shape, and saying so
    beats leaving a mapper that cannot be configured.
    """
    found = source.count(old)
    if found != 1:
        raise ValueError(f"expected one declaration for {what}, found {found}")
    return source.replace(old, new)


def main() -> None:
    schema_path = Path(sys.argv[1])
    source = join_self_links(sys.stdin.read(), self_links(schema_path))
    sys.stdout.write(keep_order(source, ordered_lists()))


if __name__ == "__main__":
    main()
