"""Counsel MCP tool contracts.

Every counsel tool has one contract authority. Product-shaped tools project
Pydantic models to their published schema and runtime validator. Canonical
MingliGo facts project from the generated contract snapshot and use that same
schema at runtime. The schemas a client sees come from the MCP server's
`tools/list` response.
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
