"""The ids a request body may give for rows.

Both are strict: ``true``, ``1.0`` and ``"1"`` are refused, not read as 1.
"""

from typing import Annotated

from pydantic import AfterValidator, Field


def _not_zero(value: int) -> int:
    if value == 0:
        raise ValueError("an id is never 0")
    return value


RowId = Annotated[int, Field(strict=True, gt=0)]
"""The id of a saved row."""

RowKey = Annotated[
    int, Field(strict=True, json_schema_extra={"not": {"const": 0}}), AfterValidator(_not_zero)
]
"""The id of a saved row or, below zero, the key a request gives a row it is
creating, so that the same request can refer to it."""
