"""Tests for the `tip` machinery: registry, fire-once ledger, scoping, injection.

Ported from parkour-mcp's test_tips.py, adapted from monkeypatched module
globals to injected TipLedger instances, plus coverage for the
injectability that the extraction introduced.
"""

import pytest

from betamatter import FMEntries, TipLedger, build_frontmatter, default_ledger


@pytest.fixture
def ledger(make_ledger):
    """An isolated ledger seeded with two demo tips."""
    return make_ledger()


def fm_with(ledger, seed=None):
    return FMEntries(seed or {}, tip_ledger=ledger)


class TestTipRendering:
    def test_registered_tip_renders(self, ledger):
        fm = fm_with(ledger, {"source": "https://example.com"})
        fm.set_tip("demo_tip")
        out = build_frontmatter(fm)
        assert "tip: Demo tip text." in out
        assert "source: https://example.com" in out

    def test_tip_fires_once_per_ledger(self, ledger):
        fm1 = fm_with(ledger, {"source": "https://a.example"})
        fm1.set_tip("demo_tip")
        assert "tip: Demo tip text." in build_frontmatter(fm1)

        # Second build, different FMEntries — the ledger suppresses the re-fire.
        fm2 = fm_with(ledger, {"source": "https://b.example"})
        fm2.set_tip("demo_tip")
        assert "tip:" not in build_frontmatter(fm2)

    def test_scoped_tip_fires_once_per_scope(self, ledger):
        url_a = "https://a.example/page"
        url_b = "https://b.example/page"

        fm_a1 = fm_with(ledger)
        fm_a1.set_tip("demo_tip", scope=url_a)
        assert "tip: Demo tip text." in build_frontmatter(fm_a1)

        # Same base tip, different scope — still fires.
        fm_b = fm_with(ledger)
        fm_b.set_tip("demo_tip", scope=url_b)
        assert "tip: Demo tip text." in build_frontmatter(fm_b)

        # Same scope again — suppressed.
        fm_a2 = fm_with(ledger)
        fm_a2.set_tip("demo_tip", scope=url_a)
        assert "tip:" not in build_frontmatter(fm_a2)

    def test_scoped_and_process_scoped_are_independent(self, ledger):
        # A process-scoped fire does not consume the scoped ledger entry.
        fm_session = fm_with(ledger)
        fm_session.set_tip("demo_tip")
        assert "tip: Demo tip text." in build_frontmatter(fm_session)

        fm_scoped = fm_with(ledger)
        fm_scoped.set_tip("demo_tip", scope="https://example.com")
        assert "tip: Demo tip text." in build_frontmatter(fm_scoped)

    def test_unknown_tip_id_renders_nothing(self, ledger):
        # A plain-dict caller smuggling an unregistered id — silently dropped,
        # the rest of the frontmatter still builds.
        out = build_frontmatter(
            {"source": "https://example.com", "tip": "ghost_tip"},
            tip_ledger=ledger,
        )
        assert "tip:" not in out
        assert "source: https://example.com" in out

    def test_fire_once_keyed_to_render_not_intent(self, ledger):
        """A set_tip whose build never happens does not burn the tip.

        Models a tool that records tip intent, then errors out before
        building its frontmatter: the next successful build still fires.
        """
        fm_abandoned = fm_with(ledger)
        fm_abandoned.set_tip("demo_tip")
        # No build_frontmatter call — the response errored out.
        assert not ledger.fired

        fm_next = fm_with(ledger)
        fm_next.set_tip("demo_tip")
        assert "tip: Demo tip text." in build_frontmatter(fm_next)


class TestSetTipValidation:
    def test_set_tip_unknown_id_raises(self, ledger):
        fm = fm_with(ledger)
        with pytest.raises(ValueError, match="not registered"):
            fm.set_tip("no_such_tip")

    def test_set_tip_rejects_scope_suffix_in_id(self, ledger):
        fm = fm_with(ledger)
        with pytest.raises(ValueError, match="without a '::'"):
            fm.set_tip("demo_tip::abc123")

    def test_set_tip_is_single_write(self, ledger):
        fm = fm_with(ledger)
        fm.set_tip("demo_tip")
        with pytest.raises(TypeError, match="single-write"):
            fm.set_tip("other_tip")

    def test_direct_tip_assignment_rejected(self, ledger):
        fm = fm_with(ledger)
        with pytest.raises(TypeError, match="set_tip"):
            fm["tip"] = "some text"

    def test_tip_via_update_rejected(self, ledger):
        fm = fm_with(ledger)
        with pytest.raises(TypeError, match="set_tip"):
            fm.update({"tip": "demo_tip"})


class TestResolverInjection:
    def test_injected_resolver_fills_placeholders(self, make_ledger):
        names = {"web_fetch_sections": "WebFetchSections"}
        ledger = make_ledger(
            registry={"templated_tip": "Try {web_fetch_sections} first."},
            resolver=names.__getitem__,
        )
        fm = fm_with(ledger)
        fm.set_tip("templated_tip")
        assert "tip: Try WebFetchSections first." in build_frontmatter(fm)

    def test_unknown_placeholder_drops_tip(self, make_ledger):
        """An unresolvable placeholder drops the tip rather than crashing."""
        ledger = make_ledger(
            registry={"bad_tip": "Use {not_a_real_tool} now."},
            resolver={}.__getitem__,  # raises KeyError for everything
        )
        fm = fm_with(ledger)
        fm.set_tip("bad_tip")
        assert "tip:" not in build_frontmatter(fm)

    def test_resolver_returning_none_drops_tip(self, make_ledger):
        ledger = make_ledger(
            registry={"bad_tip": "Use {tool} now."},
            resolver=lambda _key: None,
        )
        fm = fm_with(ledger)
        fm.set_tip("bad_tip")
        assert "tip:" not in build_frontmatter(fm)

    def test_dropped_tip_does_not_burn_ledger_entry(self, make_ledger):
        """A tip dropped by placeholder failure is not marked spent."""
        ledger = make_ledger(
            registry={"bad_tip": "Use {tool} now."},
            resolver={}.__getitem__,
        )
        fm = fm_with(ledger)
        fm.set_tip("bad_tip")
        build_frontmatter(fm)
        assert not ledger.fired

    def test_default_resolver_plain_template_renders(self, make_ledger):
        """With no resolver, placeholder-free templates render verbatim."""
        ledger = make_ledger(registry={"plain": "No placeholders here."})
        fm = fm_with(ledger)
        fm.set_tip("plain")
        assert "tip: No placeholders here." in build_frontmatter(fm)

    def test_default_resolver_rejects_placeholders(self, make_ledger):
        """With no resolver, any placeholder drops the tip."""
        ledger = make_ledger(registry={"templated": "Try {anything} first."})
        fm = fm_with(ledger)
        fm.set_tip("templated")
        assert "tip:" not in build_frontmatter(fm)


class TestLedgerSelection:
    def test_explicit_ledger_param_wins(self, make_ledger):
        attached = make_ledger()
        explicit = make_ledger()
        fm = fm_with(attached)
        fm.set_tip("demo_tip")
        assert "tip: Demo tip text." in build_frontmatter(fm, tip_ledger=explicit)
        # The render was booked on the explicit ledger, not the attached one.
        assert explicit.fired == {"demo_tip"}
        assert not attached.fired

    def test_entries_attached_ledger_used_without_param(self, ledger):
        fm = fm_with(ledger)
        fm.set_tip("demo_tip")
        build_frontmatter(fm)
        assert ledger.fired == {"demo_tip"}
        assert not default_ledger.fired

    def test_subclass_class_attribute_binds_ledger(self, make_ledger):
        """A consumer can bind its ledger for all instances via subclass."""
        bound = make_ledger()

        class ConsumerEntries(FMEntries):
            tip_ledger = bound

        fm = ConsumerEntries()
        fm.set_tip("demo_tip")
        assert "tip: Demo tip text." in build_frontmatter(fm)
        assert bound.fired == {"demo_tip"}

    def test_module_default_ledger_is_fallback(self, monkeypatch):
        monkeypatch.setitem(default_ledger.registry, "demo_tip", "Demo tip text.")
        fm = FMEntries()
        fm.set_tip("demo_tip")
        assert "tip: Demo tip text." in build_frontmatter(fm)
        assert "demo_tip" in default_ledger.fired

    def test_separate_ledgers_have_separate_fired_state(self, make_ledger):
        ledger_a = make_ledger()
        ledger_b = make_ledger()
        fm_a = fm_with(ledger_a)
        fm_a.set_tip("demo_tip")
        assert "tip:" in build_frontmatter(fm_a)

        fm_b = fm_with(ledger_b)
        fm_b.set_tip("demo_tip")
        assert "tip:" in build_frontmatter(fm_b)


class TestLedgerPrimitives:
    def test_scope_digest_is_stable_and_short(self):
        d1 = TipLedger.scope_digest("https://example.com/page")
        d2 = TipLedger.scope_digest("https://example.com/page")
        assert d1 == d2
        assert len(d1) == 12

    def test_ledger_id_scoped_and_unscoped(self, ledger):
        assert ledger.ledger_id("demo_tip") == "demo_tip"
        scoped = ledger.ledger_id("demo_tip", "https://example.com")
        base, _, digest = scoped.partition("::")
        assert base == "demo_tip"
        assert digest == TipLedger.scope_digest("https://example.com")

    def test_registry_held_by_reference(self, ledger):
        """Consumer registry mutations are observed by the ledger."""
        ledger.registry["late_tip"] = "Registered after construction."
        fm = fm_with(ledger)
        fm.set_tip("late_tip")
        assert "tip: Registered after construction." in build_frontmatter(fm)
