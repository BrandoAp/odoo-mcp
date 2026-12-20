"""Constrained types for tool parameters.

FastMCP validates the arguments of each call against them and puts the bounds in the
tool's input schema, so a negative `limit` or `days` is rejected with a clear error
instead of silently slicing the result (`rows[:-5]`) or reaching Odoo, where `limit=0`
means no limit.
"""

from typing import Annotated

from pydantic import Field

# At least 1: limits, windows in days or hours, thresholds where 0 makes no sense.
Positive = Annotated[int, Field(ge=1)]
# At least 0: thresholds where 0 is a meaningful "any age" (no current tool needs one).
NonNegative = Annotated[int, Field(ge=0)]
