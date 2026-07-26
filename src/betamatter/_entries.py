"""Frontmatter entries container with the append-not-assign guard."""

from __future__ import annotations

from collections import UserDict
from collections.abc import Iterable
from typing import Any

from ._tips import TipLedger, default_ledger

__all__ = ["PROTECTED_ORDER", "FMEntries", "append_frontmatter_entry"]


#: Canonical presentation order of the multi-contributor guidance keys
#: (highest- to lowest-frequency of contributor traffic).  Consumer
#: doc-sync helpers should read this constant rather than keeping a copy;
#: it is also the default protected set for :class:`FMEntries`.
PROTECTED_ORDER: tuple[str, ...] = ("hint", "warning", "note", "see_also", "alert")


class FMEntries(UserDict):
    """Frontmatter-entries dict that routes multi-contributor keys
    through ``append`` so concurrent advisories compose instead of
    clobbering.

    Multi-contributor keys — by default ``hint``, ``warning``, ``note``,
    ``see_also``, ``alert`` — can receive contributions from multiple
    subsystems in a single request.  Direct ``d[key] = value`` silently
    drops any prior contributor; use ``d.append(key, value)`` or the free
    helper ``append_frontmatter_entry``.

    Subclassing ``UserDict`` (not ``dict``) is deliberate.  A plain
    ``dict`` subclass can't enforce a ``__setitem__`` override across
    every mutation path: CPython's ``PyDict_Merge`` bypasses Python-
    level ``__setitem__`` for ``dict.update`` / ``|=``, so a naive
    override would only catch subscript assignment.  ``UserDict``'s
    pure-Python methods all funnel through ``__setitem__``, so one
    override guards the complete surface.

    Injection points:

    - ``protected=`` (constructor) or a ``PROTECTED_ORDER`` class-attribute
      override (subclass) swaps the protected-key set.  Subclasses only
      need to set ``PROTECTED_ORDER``; the ``PROTECTED`` membership view
      is recomputed automatically.
    - ``tip_ledger=`` (constructor) or a ``tip_ledger`` class attribute
      binds ``set_tip`` validation and ``build_frontmatter`` tip
      resolution to a specific :class:`TipLedger`.  Unset, the module
      ``default_ledger`` applies.
    """

    # PROTECTED_ORDER is the canonical presentation sequence documented in
    # docs/standard.md.  PROTECTED is the O(1) membership view that
    # __setitem__ checks.  Both are class attributes overridable per
    # subclass (set PROTECTED_ORDER; PROTECTED follows) or per instance
    # (the ``protected=`` constructor parameter sets both).
    PROTECTED_ORDER: tuple[str, ...] = PROTECTED_ORDER
    PROTECTED: frozenset[str] = frozenset(PROTECTED_ORDER)

    #: Ledger consulted by ``set_tip`` and, via ``build_frontmatter``'s
    #: fallback chain, by tip resolution.  ``None`` means "use the module
    #: default_ledger".
    tip_ledger: TipLedger | None = None

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        # Keep the O(1) membership view in sync when a subclass overrides
        # the canonical order tuple.
        cls.PROTECTED = frozenset(cls.PROTECTED_ORDER)

    def __init__(
        self,
        data: Any = None,
        /,
        *,
        protected: Iterable[str] | None = None,
        tip_ledger: TipLedger | None = None,
        **kwargs: Any,
    ) -> None:
        # Instance-level overrides must land before UserDict.__init__,
        # which routes the seed mapping through update()/__setitem__.
        if protected is not None:
            self.PROTECTED_ORDER = tuple(protected)
            self.PROTECTED = frozenset(self.PROTECTED_ORDER)
        if tip_ledger is not None:
            self.tip_ledger = tip_ledger
        if data is not None:
            super().__init__(data, **kwargs)
        else:
            super().__init__(**kwargs)

    def _ledger(self) -> TipLedger:
        return self.tip_ledger if self.tip_ledger is not None else default_ledger

    # Liskov-violating narrowing is deliberate: the parent contract allows
    # any write, we restrict protected keys to .append().  Static checkers
    # correctly flag this; restriction is the entire purpose of the class.
    def __setitem__(self, key: Any, value: Any) -> None:  # ty: ignore[invalid-method-override]
        if key in self.PROTECTED:
            raise TypeError(
                f"Direct assignment to FMEntries[{key!r}] is forbidden "
                f"because {key!r} can receive contributions from multiple "
                f"subsystems; a direct write would silently drop prior "
                f"advisories. Use `.append({key!r}, value)` or "
                f"`append_frontmatter_entry(fm, {key!r}, value)`."
            )
        if key == "tip":
            raise TypeError(
                "Direct assignment to FMEntries['tip'] is forbidden; use "
                "`.set_tip(tip_id, scope=...)` so the value is validated "
                "against the tip registry and scoped correctly."
            )
        super().__setitem__(key, value)

    def set_tip(self, tip_id: str, *, scope: str | None = None) -> None:
        """Emit a single educational tip on this frontmatter build.

        Unlike the protected keys (which append), ``tip`` is single-write
        per build: a second ``set_tip`` call raises.  *tip_id* must be a
        base ID registered in this container's tip ledger.

        When *scope* is given the tip is scoped per-resource — it fires
        once for each distinct scope value rather than once per process —
        by suffixing the ledger ID with a digest of the scope key.  The
        fire-once dedup itself happens at render time in
        ``build_frontmatter``; ``set_tip`` only records intent.
        """
        if "::" in tip_id:
            raise ValueError(
                f"tip_id {tip_id!r} must be a base ID without a '::' scope "
                f"suffix; pass scope= to scope a tip per-resource."
            )
        ledger = self._ledger()
        if tip_id not in ledger.registry:
            raise ValueError(
                f"tip_id {tip_id!r} is not registered in the tip ledger; "
                f"add it to the registry before emitting it."
            )
        if "tip" in self.data:
            raise TypeError(
                f"FMEntries already carries a tip ({self.data['tip']!r}); "
                f"`tip` is single-write per build."
            )
        self.data["tip"] = ledger.ledger_id(tip_id, scope)

    def append(self, key: str, value: Any) -> None:
        """Append a value to *key*, promoting scalar→list on second write.

        ``None`` and falsy values are ignored so conditional callers can
        hand in values without a preflight check.  First write lands as
        a scalar; subsequent writes promote the field to a list.
        """
        if not value:
            return
        existing = self.data.get(key)
        if existing is None:
            self.data[key] = value
        elif isinstance(existing, list):
            self.data[key] = [*existing, value]
        else:
            self.data[key] = [existing, value]

    def update(self, other: Any = None, /, **kwargs: Any) -> None:
        """Merge ``other`` into self, routing protected keys through ``append``.

        Default ``UserDict.update`` calls ``__setitem__`` per key, so a
        protected key in *other* would raise.  That would be correct
        but unusable — callers routinely ``.update`` from helper return
        values (e.g. ``extra_fm`` dicts) that may legitimately contain
        a ``hint`` or ``warning``.  Route protected keys through
        ``.append`` so those contributions compose rather than
        clobbering, and let unprotected keys flow through the normal
        ``__setitem__`` path.
        """
        def _merge(iterable: Iterable[tuple[Any, Any]]) -> None:
            for k, v in iterable:
                if k in self.PROTECTED:
                    self.append(k, v)
                else:
                    self[k] = v

        if other is not None:
            if hasattr(other, "items"):
                _merge(other.items())
            else:
                _merge(other)
        _merge(kwargs.items())

    def __ior__(self, other: Any) -> "FMEntries":
        """Route ``|=`` through ``update`` so protected keys compose.

        ``UserDict.__ior__`` in stdlib delegates to ``self.data |=
        other``, which bypasses our ``__setitem__`` guard and our
        ``update`` override.  Override here to force the in-place merge
        through the sanctioned path.
        """
        self.update(other)
        return self


def append_frontmatter_entry(fm_entries: Any, key: str, value: Any) -> None:
    """Append a value to an ``fm_entries`` field, promoting scalar→list as needed.

    Empty (``None`` / falsy) values are ignored.  The first value lands
    as a scalar; each subsequent call promotes the field to a YAML
    sequence.  ``build_frontmatter`` renders single-item lists as
    scalars and multi-item lists as YAML sequences (see docs/standard.md
    "List Values"), so callers can append without worrying about the
    resulting shape.

    Use this (or ``FMEntries.append``) instead of inline
    ``fm_entries[key] = ...`` whenever more than one subsystem can
    contribute to the same key.  Works against both ``FMEntries`` and
    plain ``dict`` so it stays usable in tests and transitional code.
    """
    if not value:
        return
    if isinstance(fm_entries, FMEntries):
        fm_entries.append(key, value)
        return
    existing = fm_entries.get(key)
    if existing is None:
        fm_entries[key] = value
    elif isinstance(existing, list):
        fm_entries[key] = [*existing, value]
    else:
        fm_entries[key] = [existing, value]
