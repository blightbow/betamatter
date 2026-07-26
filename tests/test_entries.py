"""Tests for FMEntries and append_frontmatter_entry.

Ported from parkour-mcp's test_markdown.py (TestFMEntries,
TestAppendFrontmatterEntry) plus coverage for the injectable
protected-key set.
"""

import pytest

from betamatter import FMEntries, append_frontmatter_entry, build_frontmatter


class TestFMEntries:
    """Runtime enforcement of the helper-only mutation invariant.

    FMEntries is the stdlib-based guard that makes direct writes to
    multi-contributor frontmatter keys fail at call time rather than
    silently clobber.  These tests cover every mutation path that
    UserDict exposes — subscript, update, |=, setdefault — plus
    construction semantics.
    """

    def test_init_with_protected_key_routes_through_append(self):
        fm = FMEntries({"source": "http://x", "warning": "seed"})
        assert fm["warning"] == "seed"
        assert fm["source"] == "http://x"

    def test_subscript_assign_blocked_even_for_first_write(self):
        fm = FMEntries()
        with pytest.raises(TypeError, match="Direct assignment"):
            fm["warning"] = "x"

    def test_subscript_assign_blocked_for_overwrite(self):
        fm = FMEntries({"warning": "first"})
        with pytest.raises(TypeError, match="Direct assignment"):
            fm["warning"] = "second"

    def test_non_protected_key_subscript_works(self):
        fm = FMEntries()
        fm["source"] = "http://x"
        fm["total_slices"] = 42
        assert fm["source"] == "http://x"
        assert fm["total_slices"] == 42

    def test_append_promotes_scalar_to_list(self):
        fm = FMEntries()
        fm.append("warning", "a")
        assert fm["warning"] == "a"
        fm.append("warning", "b")
        assert fm["warning"] == ["a", "b"]
        fm.append("warning", "c")
        assert fm["warning"] == ["a", "b", "c"]

    def test_append_ignores_empty_values(self):
        fm = FMEntries()
        fm.append("warning", None)
        fm.append("warning", "")
        assert "warning" not in fm

    def test_update_routes_protected_keys_through_append(self):
        """dict.update on CPython's fast path bypasses __setitem__ —
        UserDict plus our override routes protected keys through
        append() so external extra_fm merges compose cleanly."""
        fm = FMEntries({"warning": "existing"})
        fm.update({"warning": "from_extra", "type": "issue"})
        assert fm["warning"] == ["existing", "from_extra"]
        assert fm["type"] == "issue"

    def test_update_from_iterable_of_pairs(self):
        fm = FMEntries()
        fm.update([("warning", "a"), ("warning", "b"), ("source", "x")])
        assert fm["warning"] == ["a", "b"]
        assert fm["source"] == "x"

    def test_ior_routes_through_update(self):
        """``|=`` merge must go through our guard.  UserDict's default
        __ior__ calls ``self.data |= other`` which bypasses __setitem__;
        we override to route through self.update()."""
        fm = FMEntries({"warning": "a"})
        fm |= {"warning": "b"}
        assert fm["warning"] == ["a", "b"]

    def test_setdefault_blocked_for_protected_key(self):
        """setdefault first reads then writes; the write hits __setitem__."""
        fm = FMEntries()
        with pytest.raises(TypeError, match="Direct assignment"):
            fm.setdefault("warning", "x")

    def test_setdefault_works_for_non_protected_key(self):
        fm = FMEntries()
        fm.setdefault("source", "http://x")
        assert fm["source"] == "http://x"

    def test_pop_removes_safely(self):
        """pop is read+delete — no write, so it's safe for protected keys."""
        fm = FMEntries()
        fm.append("warning", "x")
        fm.pop("warning")
        assert "warning" not in fm

    def test_render_composes_when_multiple_contributors(self):
        """End-to-end: multiple contributors land as a YAML list in the
        rendered frontmatter."""
        fm = FMEntries({"warning": "fragment"})
        fm.update({"warning": "parser error"})
        rendered = build_frontmatter(fm)
        assert "  - fragment" in rendered
        assert "  - parser error" in rendered


class TestCustomProtectedKeys:
    """The protected-key set is injectable per instance or per subclass."""

    def test_constructor_param_protects_custom_key(self):
        fm = FMEntries(protected=("caveat",))
        with pytest.raises(TypeError, match="Direct assignment"):
            fm["caveat"] = "x"

    def test_constructor_param_releases_default_keys(self):
        fm = FMEntries(protected=("caveat",))
        fm["warning"] = "now writable"
        assert fm["warning"] == "now writable"

    def test_constructor_param_guard_survives_update(self):
        """Custom protected keys route through append on update/|= too."""
        fm = FMEntries({"caveat": "first"}, protected=("caveat",))
        fm.update({"caveat": "second"})
        assert fm["caveat"] == ["first", "second"]
        fm |= {"caveat": "third"}
        assert fm["caveat"] == ["first", "second", "third"]

    def test_constructor_seed_routes_custom_protected_through_append(self):
        fm = FMEntries({"caveat": "seed"}, protected=("caveat",))
        assert fm["caveat"] == "seed"

    def test_constructor_param_does_not_leak_across_instances(self):
        FMEntries(protected=("caveat",))
        fm2 = FMEntries()
        with pytest.raises(TypeError, match="Direct assignment"):
            fm2["warning"] = "still guarded"
        fm2["caveat"] = "not guarded here"
        assert fm2["caveat"] == "not guarded here"

    def test_subclass_override_recomputes_membership_view(self):
        """Subclasses only set PROTECTED_ORDER; PROTECTED follows."""
        class Custom(FMEntries):
            PROTECTED_ORDER = ("hazard", "hint")

        fm = Custom()
        with pytest.raises(TypeError, match="Direct assignment"):
            fm["hazard"] = "x"
        with pytest.raises(TypeError, match="Direct assignment"):
            fm["hint"] = "x"
        fm["warning"] = "released by override"
        assert fm["warning"] == "released by override"

    def test_subclass_update_routes_custom_keys_through_append(self):
        class Custom(FMEntries):
            PROTECTED_ORDER = ("hazard",)

        fm = Custom({"hazard": "a"})
        fm.update({"hazard": "b"})
        assert fm["hazard"] == ["a", "b"]


class TestAppendFrontmatterEntry:
    def test_first_value_lands_as_scalar(self):
        fm = {}
        append_frontmatter_entry(fm, "warning", "first")
        assert fm == {"warning": "first"}

    def test_second_value_promotes_to_list(self):
        fm = {"warning": "first"}
        append_frontmatter_entry(fm, "warning", "second")
        assert fm == {"warning": ["first", "second"]}

    def test_appending_to_existing_list(self):
        fm = {"warning": ["a", "b"]}
        append_frontmatter_entry(fm, "warning", "c")
        assert fm == {"warning": ["a", "b", "c"]}

    def test_empty_value_ignored(self):
        fm = {"warning": "existing"}
        append_frontmatter_entry(fm, "warning", None)
        append_frontmatter_entry(fm, "warning", "")
        assert fm == {"warning": "existing"}

    def test_works_against_fmentries(self):
        fm = FMEntries({"warning": "a"})
        append_frontmatter_entry(fm, "warning", "b")
        assert fm["warning"] == ["a", "b"]

    def test_round_trip_through_build_frontmatter(self):
        """Accumulated list renders as a YAML sequence when rendered."""
        fm = {}
        append_frontmatter_entry(fm, "warning", "fragment dropped")
        append_frontmatter_entry(fm, "warning", "search parser error")
        rendered = build_frontmatter(fm)
        assert "  - fragment dropped" in rendered
        assert "  - search parser error" in rendered
