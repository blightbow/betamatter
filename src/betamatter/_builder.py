"""The sole producer of YAML frontmatter ``---`` blocks."""

from __future__ import annotations

from collections.abc import Mapping

from ._tips import TipLedger, default_ledger

__all__ = ["build_frontmatter"]


def build_frontmatter(
    entries: Mapping,
    *,
    tip_ledger: TipLedger | None = None,
) -> str:
    """Build a YAML frontmatter block from *entries*.

    This function is the sole sanctioned mechanism for producing ``---``
    blocks; consumers never hand-assemble frontmatter YAML (see
    docs/standard.md "Mechanics").

    Rendering rules:

    - ``None`` values are skipped, so conditional fields pass through
      cleanly.
    - Lists render adaptively: single-item lists as scalars, multi-item
      lists as YAML sequences.
    - **Long-value policy (v0.1): every scalar renders on one line.**
      There is no folded/multi-line scalar mode — a long ``hint`` is a
      long line.  This is deliberate: consumer golden-file transcripts
      must be byte-producible by this builder, so the rendering policy
      for long values is decided here, once, for everyone.

    A ``tip`` entry is resolved through the tip ledger's registry and
    fire-once ledger (see :meth:`TipLedger.resolve`): an already-fired or
    unregistered tip renders nothing, and rendering a tip marks it spent.
    This is a deliberate side effect of the build — the fire-once
    guarantee is keyed to actual output, per docs/standard.md "tip
    semantics".

    Ledger selection: an explicit *tip_ledger* argument wins; otherwise a
    ``tip_ledger`` attribute on *entries* (set via ``FMEntries``) is
    used; otherwise the module ``default_ledger`` (empty registry — tips
    drop silently) applies.

    Args:
        entries: Key-value pairs for frontmatter (None values are skipped).
        tip_ledger: Optional explicit ledger for ``tip`` resolution.
    """
    if tip_ledger is None:
        tip_ledger = getattr(entries, "tip_ledger", None) or default_ledger
    lines = ["---"]
    for key, value in entries.items():
        if value is None:
            continue
        if key == "tip":
            rendered = tip_ledger.resolve(value)
            if rendered is not None:
                lines.append(f"tip: {rendered}")
            continue
        if isinstance(value, list):
            if len(value) == 1:
                lines.append(f"{key}: {value[0]}")
            else:
                lines.append(f"{key}:")
                for item in value:
                    lines.append(f"  - {item}")
        else:
            lines.append(f"{key}: {value}")

    lines.append("---")
    return "\n".join(lines)
