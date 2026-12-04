"""The types ``schema.meta`` describes the LinkML schema in."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Presence:
    """A slot has a value, or has none."""

    slot: str
    present: bool


@dataclass(frozen=True)
class Equals:
    slot: str
    value: str


@dataclass(frozen=True)
class AllOf:
    conditions: tuple["Condition", ...]


@dataclass(frozen=True)
class AnyOf:
    conditions: tuple["Condition", ...]


type Condition = Presence | Equals | AllOf | AnyOf


@dataclass(frozen=True)
class Rule:
    """A class-level rule: where ``when`` holds (or always, if it is None), ``then`` must."""

    description: str
    when: Condition | None
    then: Condition


@dataclass(frozen=True)
class SchemaSlot:
    """A slot as a class has it, with the class's ``slot_usage`` applied."""

    name: str
    range: str
    multivalued: bool
    inlined: bool
    required: bool
    readonly: bool
    pattern: str | None
    id_prefixes: tuple[str, ...]
    examples: tuple[str, ...]


@dataclass(frozen=True)
class UniqueKey:
    name: str
    slots: tuple[str, ...]


@dataclass(frozen=True)
class SchemaClass:
    name: str
    abstract: bool
    ancestors: tuple[str, ...]
    """The class itself and every class it descends from."""
    identifier: str | None
    id_prefixes: tuple[str, ...]
    slots: tuple[SchemaSlot, ...]
    unique_keys: tuple[UniqueKey, ...]
    annotations: tuple[str, ...]
    """The tags of the class's annotations."""
    rules: tuple[Rule, ...]

    def slot(self, name: str) -> SchemaSlot:
        [found] = [slot for slot in self.slots if slot.name == name]
        return found


@dataclass(frozen=True)
class PermissibleValue:
    text: str
    meaning: str | None


@dataclass(frozen=True)
class SchemaEnum:
    name: str
    values: tuple[PermissibleValue, ...]
