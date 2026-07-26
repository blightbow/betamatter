"""Tests for build_frontmatter rendering rules.

Ported from parkour-mcp's TestBuildFrontmatter, minus the
``sections_not_found`` cases (a parkour-specific wrapper concern), plus
the v0.1 long-value policy.
"""

from betamatter import build_frontmatter


class TestBuildFrontmatter:
    def test_basic_entries(self):
        fm = build_frontmatter({"title": "Test", "source": "http://example.com"})
        assert fm.startswith("---")
        assert fm.endswith("---")
        assert "title: Test" in fm
        assert "source: http://example.com" in fm

    def test_skips_none_values(self):
        fm = build_frontmatter({"title": "Test", "truncated": None})
        assert "truncated" not in fm

    def test_list_value_single_item(self):
        """Single-item list should render as a scalar."""
        fm = build_frontmatter({"title": "T", "warning": ["one warning"]})
        assert "warning: one warning" in fm
        assert "  -" not in fm  # no list markers

    def test_list_value_multiple_items(self):
        """Multi-item list should render as a YAML list."""
        fm = build_frontmatter({"title": "T", "warning": ["first", "second"]})
        assert "warning:" in fm
        assert "  - first" in fm
        assert "  - second" in fm

    def test_preserves_entry_order(self):
        fm = build_frontmatter({"b": 1, "a": 2, "c": 3})
        assert fm.splitlines() == ["---", "b: 1", "a: 2", "c: 3", "---"]

    def test_empty_entries_render_bare_delimiters(self):
        assert build_frontmatter({}) == "---\n---"

    def test_falsy_non_none_values_render(self):
        """Only None is skipped; 0 / False / '' are legitimate values."""
        fm = build_frontmatter({"total_results": 0})
        assert "total_results: 0" in fm

    def test_long_scalar_renders_on_one_line(self):
        """v0.1 long-value policy: one line per scalar, no folded mode.

        Golden-file transcripts in consumer test suites must be
        byte-producible by this builder, so a long hint is a long line.
        """
        long_hint = "word " * 60
        fm = build_frontmatter({"note": long_hint.strip()})
        lines = fm.splitlines()
        assert lines == ["---", f"note: {long_hint.strip()}", "---"]
