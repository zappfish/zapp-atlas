"""Post-process ``gen-sqla`` output for the server.

Reads the generator's models on stdin and writes the server's copy on stdout,
given the schema they were generated from.

**A class's links to its own rows get explicit joins.** A multivalued
reference from a class to itself (``Image.control_images``) is kept in an
association table with two foreign keys to the one table. The generator
writes ``relationship(secondary=...)`` alone, and SQLAlchemy will not guess
which key is which. The linking row is in ``<Class>_<identifier>`` and the
row it links to in ``<slot>_<identifier>``, so both joins are written out.
"""

import sys
from dataclasses import dataclass
from pathlib import Path

from linkml_runtime import SchemaView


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
    """Write out both joins of each link's relationship.

    Each has to be declared exactly once. Anything else means the generator's
    output changed shape, and saying so beats leaving a mapper that cannot be
    configured.
    """
    for link in links:
        found = source.count(link.generated)
        if found != 1:
            raise ValueError(
                f"expected one relationship for {link.class_name}.{link.slot}, found {found}"
            )
        source = source.replace(link.generated, link.joined)
    return source


def main() -> None:
    schema_path = Path(sys.argv[1])
    sys.stdout.write(join_self_links(sys.stdin.read(), self_links(schema_path)))


if __name__ == "__main__":
    main()
