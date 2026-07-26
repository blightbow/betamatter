"""betamatter — structured beta for the agent driving the tools.

YAML-frontmatter machinery for MCP tool responses: an entries container
that guards multi-contributor keys against clobbering, the sole sanctioned
``---`` block builder, a box-drawing datamark fence for untrusted content,
and a fire-once tip ledger for once-per-process educational guidance.

The conventions this library enforces are specified in ``docs/standard.md``
(the betamatter standard).  Extracted from parkour-mcp's frontmatter layer;
each consuming project keeps a deltas document with its own trust polarity,
field vocabulary, and tip registry.
"""

from ._builder import build_frontmatter
from ._entries import PROTECTED_ORDER, FMEntries, append_frontmatter_entry
from ._fence import (
    FENCE_CLOSE,
    FENCE_OPEN,
    TRUST_ADVISORY,
    fence_content,
    sanitize_label,
)
from ._tips import TipLedger, default_ledger

__all__ = [
    "FENCE_CLOSE",
    "FENCE_OPEN",
    "PROTECTED_ORDER",
    "TRUST_ADVISORY",
    "FMEntries",
    "TipLedger",
    "append_frontmatter_entry",
    "build_frontmatter",
    "default_ledger",
    "fence_content",
    "sanitize_label",
]
