"""Tip registry and fire-once ledger.

``tip`` frontmatter carries an educational, once-per-process lesson — see
``docs/standard.md`` "tip semantics".  A :class:`TipLedger` bundles the
three pieces of state that back the field:

``registry``
    Mapping of stable tip IDs to canonical template text.  Tips are
    content-addressable by ID: callers emit an ID via
    ``FMEntries.set_tip()``, never a string, so templated or variable
    content cannot reach a ``tip`` field.

``resolver``
    Optional consumer-injected callable that maps a ``{placeholder}``
    field name in a template to its replacement text (e.g. a tool key to
    the active profile's display name).  See :meth:`TipLedger.render`.

``fired``
    The process-scoped set of ledger IDs already emitted.  A tip fires at
    most once per ledger ID; scoped tips (``base_id::<digest>``) fire once
    per scope.  The set lives on the ledger instance so consumers (and
    their test suites) own its lifetime.

**Deterministic-content contract**: registry templates may carry
placeholders, but every placeholder must resolve to a *launch-time
constant* — the rendered tip must be identical for every call in a
process.  That property is what lets the fire-once ledger dedupe by ID
alone.  Templates must not carry per-response variation (counts, dates,
caller data); a value that needs those belongs on ``hint:``.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from string import Formatter

__all__ = ["TipLedger", "default_ledger"]


class TipLedger:
    """Registry plus fire-once ledger for ``tip`` frontmatter entries.

    Args:
        registry: Mapping of base tip IDs to template text.  Held by
            reference, so a consumer that mutates its registry dict (e.g.
            in tests) is observed by the ledger.
        resolver: Maps a template placeholder name to its replacement
            text.  May raise (or return ``None``) for unknown names, in
            which case the tip is dropped rather than crashing a tool
            response.  When ``None`` (the default), templates containing
            placeholders never render — plain templates render verbatim.
    """

    def __init__(
        self,
        registry: dict[str, str] | None = None,
        resolver: Callable[[str], str | None] | None = None,
    ) -> None:
        self.registry: dict[str, str] = registry if registry is not None else {}
        self.resolver = resolver
        self.fired: set[str] = set()

    @staticmethod
    def scope_digest(key: str) -> str:
        """Return a short stable digest of *key* for per-resource tip scoping."""
        return hashlib.sha1(
            key.encode("utf-8", "replace"), usedforsecurity=False
        ).hexdigest()[:12]

    def ledger_id(self, tip_id: str, scope: str | None = None) -> str:
        """Build the ledger ID for *tip_id*, optionally scoped to *scope*.

        Unscoped tips key the ledger by their base ID (fire once per
        process).  Scoped tips append ``::<digest-of-scope>`` so the same
        lesson can fire once per distinct resource (URL, document, run).
        """
        return f"{tip_id}::{self.scope_digest(scope)}" if scope else tip_id

    def render(self, template: str) -> str | None:
        """Resolve ``{placeholder}`` fields in a tip template.

        Returns ``None`` if a placeholder cannot be resolved (unknown
        name, no resolver configured, or the resolver raised), so a
        malformed registry entry drops the tip rather than crashing a
        tool response.
        """
        try:
            fields = {fn for _, fn, _, _ in Formatter().parse(template) if fn}
            mapping: dict[str, str] = {}
            # Bind the resolver to a local before the None check.  Guarding
            # on `self.resolver` instead would leave the attribute
            # Optional-typed at the call site below (a type checker cannot
            # assume an attribute is stable across a loop), and the nesting
            # is what makes "placeholders require a resolver" structural
            # rather than a narrowing the checker has to be told to trust.
            if fields:
                resolver = self.resolver
                if resolver is None:
                    return None
                for field in fields:
                    value = resolver(field)
                    if value is None:
                        return None
                    mapping[field] = value
            # Placeholder-free templates still route through format() so
            # `{{`/`}}` escapes are unescaped exactly as they are in the
            # resolved path.
            return template.format(**mapping)
        except (AssertionError, KeyError, ValueError):
            return None

    def resolve(self, ledger_id: str) -> str | None:
        """Resolve a tip ledger-ID to its text, or None if it should not render.

        Called by ``build_frontmatter``.  Returns ``None`` when the tip
        has already fired on this ledger, when the base ID is not
        registered, or when the registered template fails placeholder
        resolution.

        Mutates :attr:`fired`: a tip is marked spent the moment it
        renders, so the fire-once guarantee is keyed to actual output
        rather than to the earlier ``set_tip`` call — a tool that errors
        out before building its frontmatter does not burn the tip.
        """
        if ledger_id in self.fired:
            return None
        base_id = ledger_id.split("::", 1)[0]
        template = self.registry.get(base_id)
        if template is None:
            return None
        text = self.render(template)
        if text is None:
            return None
        self.fired.add(ledger_id)
        return text


#: Fallback ledger used when neither the entries container nor the
#: ``build_frontmatter`` caller supplies one.  Its registry is empty, so
#: un-wired ``tip`` entries drop silently instead of erroring.
default_ledger = TipLedger()
