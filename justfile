# betamatter development tasks
#
# `just --list` renders only the LAST comment line above each recipe, so the
# rationale goes first and the one-line summary goes immediately above the
# recipe name.

# Run the test suite (includes ruff lint and ty type-check items via addopts)
test *args:
    uv run pytest {{args}}

# Build sdist and wheel into dist/
build:
    uv build

# Cog --check exits 1 if regenerated content would differ; drift check exits
# 1 if any anchored symbol has drifted past its sig: in drift.lock.
#
# Check that prose-derived facts in docs/ still match source
docs-drift:
    uv run cog --check --check-fail-msg='Run `just docs-drift-fix` to regenerate.' docs/standard.md
    drift check

# Regenerates cog blocks only. Drifted drift anchors still need a manual
# `drift link --doc-is-still-accurate` (see .claude/skills/drift/SKILL.md).
#
# Regenerate cog blocks in docs/
docs-drift-fix:
    uv run cog -r docs/standard.md
    @echo "Cog regenerated. Run 'drift check' next; if anchors are stale, follow the relink workflow."

# The test suite runs first because it carries ruff and ty via addopts, so
# format/lint/type regressions that CI's `uv run pytest` would also fail on
# get caught before the tag exists. A tag that fails CI produces no PyPI
# artifact and no GitHub Release, so the gate is cheaper than the recovery.
#
# Usage: just tag v0.2.0 — gate on docs + tests, then annotate the tag (no push)
tag version:
    @echo "Checking cog blocks and drift anchors..."
    just docs-drift
    @echo "Running test suite (incl. ruff lint + ty type-check) before creating tag {{version}}..."
    uv run pytest
    git tag -a "{{version}}" -m "{{version}}"
    @echo "Tag {{version}} created locally. Push with: git push origin {{version}}"

# Shows the next version commitizen would cut and the CHANGELOG entry
# git-cliff would assemble, without writing anything.
#
# Preview the release
release-preview:
    @echo "Next version (from commits since last tag):"
    @uv run cz bump --get-next --yes
    @echo ""
    @echo "CHANGELOG.md entry that would be prepended:"
    @git cliff --tag "v$(uv run cz bump --get-next --yes 2>/dev/null)" --unreleased --strip all
