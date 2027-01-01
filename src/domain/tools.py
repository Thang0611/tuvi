"""The tools the public API offers by name. Each takes the decoded body and returns plain data.

A tool checks its own input and raises ToolError with a message for the visitor. It reads no
file, no clock and no database: what it needs, such as today, comes in the body.
"""

from collections.abc import Callable
from typing import Any

from src.domain import bat_tu, day_choice, luck

Tool = Callable[[dict[str, Any]], dict[str, Any]]

# Each module keeps its own dict of the same name. Add one import and one line here.
TOOLS: dict[str, Tool] = {
    **bat_tu.TOOLS,
    **day_choice.TOOLS,
    **luck.TOOLS,
}
