"""Generators imported by cog blocks in docs/.

Pattern lifted from scientific-python/cookie (and mirrored in parkour-mcp's
``scripts/cog_helpers.py``): keep cog blocks in prose to 1-3 lines that
import and call into here, so the introspection code stays under ruff / ty /
test scope rather than hiding inside HTML-comment markers.

Everything here reads from the installed ``betamatter`` package, never from
a transcribed copy — that is the whole point. A doc claim about the
protected-key set is regenerated from ``PROTECTED_ORDER`` itself, so the
claim cannot silently diverge from the code.
"""

from __future__ import annotations

from betamatter import PROTECTED_ORDER


def protected_keys() -> tuple[str, ...]:
    """Return the canonical-order tuple of multi-contributor keys.

    Sourced from ``betamatter.PROTECTED_ORDER``, which is both the
    presentation order documented in ``docs/standard.md`` and the default
    protected set enforced by ``FMEntries.__setitem__``.
    """
    return PROTECTED_ORDER


def protected_keys_inline() -> str:
    """Render the protected keys as inline prose: ``\\`a\\`, \\`b\\`, and \\`c\\```."""
    keys = [f"`{k}`" for k in protected_keys()]
    if len(keys) <= 1:
        return keys[0] if keys else ""
    if len(keys) == 2:
        return f"{keys[0]} and {keys[1]}"
    return ", ".join(keys[:-1]) + f", and {keys[-1]}"


_NUMBER_WORDS: dict[int, str] = {
    1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five",
    6: "Six", 7: "Seven", 8: "Eight", 9: "Nine", 10: "Ten",
}


def protected_keys_count_word() -> str:
    """Render the protected keys count as a capitalized English word."""
    return _NUMBER_WORDS.get(len(protected_keys()), str(len(protected_keys())))
