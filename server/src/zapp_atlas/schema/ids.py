"""The ids a request body may give for rows.

Both are strict: ``true``, ``1.0`` and ``"1"`` are refused, not read as 1.
Neither is larger than a row's id can be.
"""

from typing import Annotated

from pydantic import AfterValidator, Field

# SQLite holds an integer in 64 bits, signed.
MAX_ID = 2**63 - 1


def _not_zero(value: int) -> int:
    if value == 0:
        raise ValueError("an id is never 0")
    return value


RowId = Annotated[int, Field(strict=True, gt=0, le=MAX_ID)]
"""The id of a saved row."""

RowKey = Annotated[
    int,
    Field(strict=True, le=MAX_ID, json_schema_extra={"not": {"const": 0}}),
    AfterValidator(_not_zero),
]
"""The id of a saved row or, below zero, the key a request gives a row it is
creating, so that the same request can refer to it."""
