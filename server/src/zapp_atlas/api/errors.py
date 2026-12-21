"""Domain errors that carry an HTTP meaning.

The service layer is HTTP-agnostic -- routers are what raise
``HTTPException``. But some rules are declared in the LinkML schema and have to
be re-checked deep in a service, well below the router, because ``pydanticgen``
does not turn class-level ``rules`` into validators. Those checks raise
:class:`SchemaRuleViolation`, and ``create_app`` maps it to 422 so a submitter
gets the same "your input was rejected" response FastAPI gives for any other
validation failure, rather than a 500.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Self

# Where in a body something is: slot names, and indices into their lists.
type Loc = tuple[str | int, ...]


class SchemaRuleViolation(ValueError):
    """A schema-declared rule the generated validators cannot enforce.

    ``loc`` is where the body broke it, from the body's top: the field for a
    rule about one field, the object for a rule about several.
    """

    def __init__(self, message: str, loc: Loc = ()) -> None:
        super().__init__(message)
        self.loc = loc

    def within(self, *outer: str | int) -> Self:
        """The same violation, found beneath ``outer``."""
        return type(self)(str(self), (*outer, *self.loc))


@contextmanager
def at(*loc: str | int) -> Iterator[None]:
    """Place a violation raised inside the block beneath ``loc``."""
    try:
        yield
    except SchemaRuleViolation as violation:
        raise violation.within(*loc) from None
