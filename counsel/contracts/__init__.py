"""Counsel MCP tool contracts.

Every counsel tool's published schema, argument validation, result validation and
serialization derive from the Pydantic v2 models in this package: the models are
the single source of truth, and no JSON manifest is read or written at runtime.
The schemas a client sees come from the MCP server's `tools/list` response.
"""

from counsel.contracts.divination import DIVINATION_TOOLS
from counsel.contracts.facts import FACT_TOOLS
from counsel.contracts.input_helpers import INPUT_HELPER_TOOLS
from counsel.contracts.naming import NAMING_TOOLS
from counsel.contracts.natal import NATAL_FACT_TOOLS, NATAL_TOOLS

COUNSEL_TOOLS = [
    *INPUT_HELPER_TOOLS,
    *NATAL_TOOLS,
    *NATAL_FACT_TOOLS,
    *NAMING_TOOLS,
    *DIVINATION_TOOLS,
    *FACT_TOOLS,
]

#: Counsel tool groups share their name with the skill package that documents them.
TOOL_GROUPS = {
    "natal": [*NATAL_TOOLS, *NATAL_FACT_TOOLS],
    "naming": NAMING_TOOLS,
    "divination": DIVINATION_TOOLS,
    "facts": FACT_TOOLS,
}


__all__ = [
    "COUNSEL_TOOLS",
    "DIVINATION_TOOLS",
    "FACT_TOOLS",
    "INPUT_HELPER_TOOLS",
    "NAMING_TOOLS",
    "NATAL_FACT_TOOLS",
    "NATAL_TOOLS",
    "TOOL_GROUPS",
    "VERSION",
]
