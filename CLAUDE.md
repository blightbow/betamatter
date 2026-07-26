# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

**betamatter** — *structured beta for the agent driving the tools.* The
YAML-frontmatter layer for MCP tool responses whose user is the LLM. Every tool
response has two channels: the **body** (the answer) and the **frontmatter** (a
trusted sidechannel *about* the answer). This library owns the mechanics that
keep that line honest.

Extracted from [parkour-mcp](https://github.com/blightbow/parkour-mcp), which
remains the reference consumer. The library owns the invariants, the canonical
protected-key order, the builder/fence/ledger implementations, and the standard
itself; consuming projects declare their own trust polarity, field vocabulary,
and tip registry as deltas.

Zero runtime dependencies. Python >= 3.12, `src/` layout, `uv_build` backend.

## Commands

```bash
# Run the test suite (also runs ruff lint + ty type-check via addopts)
uv run pytest

# Run a single test file or specific test
uv run pytest tests/test_entries.py
uv run pytest tests/test_entries.py::test_function_name

# Check that prose-derived facts in docs/ still match source
just docs-drift

# Regenerate cog blocks after changing PROTECTED_ORDER
just docs-drift-fix

# Build sdist and wheel
just build

# Preview next release (version + CHANGELOG entry), no writes
just release-preview
```

## Architecture

### Module layout (`src/betamatter/`)

- **`__init__.py`** — the public surface. Re-exports everything in `__all__`;
  the underscore-prefixed modules are implementation detail and consumers
  import from the package root.
- **`_entries.py`** — `FMEntries` and the protected-key guard. `FMEntries`
  subclasses `UserDict`, *not* `dict`: CPython's `PyDict_Merge` bypasses
  Python-level `__setitem__` for `dict.update` / `|=`, so a `dict` subclass
  could not enforce the guard across every mutation path. `UserDict`'s
  pure-Python methods all funnel through `__setitem__`, so one override covers
  the complete surface. `update` and `__ior__` are overridden to route
  protected keys through `append` rather than raising, because callers
  routinely merge helper-returned dicts that may legitimately carry a `hint`.
  Two injection points: `protected=` (or a `PROTECTED_ORDER` subclass
  override) swaps the protected set; `tip_ledger=` binds tip validation to a
  specific ledger.
- **`_builder.py`** — `build_frontmatter`, the sole sanctioned producer of
  `---` blocks. Skips `None`, renders single-item lists as scalars and
  multi-item lists as YAML sequences, resolves `tip` through the ledger.
- **`_fence.py`** — `fence_content`, the box-drawing datamark fence, plus
  `sanitize_label`. Empty `│` separator lines immediately inside both
  boundaries stop content containing fence-marker strings from visually
  connecting to the real delimiters.
- **`_tips.py`** — `TipLedger` (registry + resolver + fire-once `fired` set)
  and the module-level `default_ledger`.

### Key concepts

**Frontmatter is a sidechannel, not a payload channel.** Acid test: strip the
frontmatter; if the response no longer answers the call, payload has leaked
into the sidechannel. Frontmatter carries exactly three kinds of value —
handles, shape, and steering.

**Protected multi-contributor keys** (`hint`, `warning`, `note`, `see_also`,
`alert`) are appended, never assigned. Multiple subsystems contribute to one
response; direct assignment silently drops prior contributors. `FMEntries`
raises `TypeError` on direct subscript assignment to these keys.

**`tip` is single-write and fire-once.** A tip is marked spent when it
*renders*, not when a tool intends it, so a call that errors before building
frontmatter does not burn the tip. Tips enter by registry ID, never as literal
strings.

**Long-value policy (v0.1): every scalar renders on one line.** There is no
folded/multi-line scalar mode. This is deliberate — consumer golden-file
transcripts must be byte-producible by this builder, so the rendering policy
for long values is decided here, once, for everyone. Changing it is a
cross-consumer breaking change, not a formatting tweak.

**No externally-authored data in frontmatter.** Frontmatter is the trusted
metadata boundary. Identifiers may appear only after structural validation
(charset-restricted slugs, regex-checked formats, closed enums).

The full conventions live in `docs/standard.md` — that document is the
specification, and this file is the working guide to the code that implements
it. When they disagree, the standard wins and the code is the bug.

## Testing

- Tests use `pytest` with `--strict-markers`; no async, no HTTP mocking, no
  fixtures beyond `tests/conftest.py`.
- `conftest.py` provides an autouse fixture that clears `default_ledger`'s
  fire-once state around each test — the ledger is process-lifetime by design,
  which under pytest means session-lifetime, so fired state would otherwise
  leak between tests.
- `testpaths = ["src", "tests", "scripts"]` is opt-in collection: pytest-ruff
  and pytest-ty hook `pytest_collect_file` and emit a lint / type item per
  `.py` file walked, so listing `src/` and `scripts/` keeps the library and the
  cog helpers under both tools' watch. `uv run pytest` is therefore the
  complete quality gate, and it is exactly what CI runs on tag push.
- Each test module maps to its source module (`test_entries.py` → `_entries.py`).

## Doc sync (cog + drift)

Two mechanisms keep `docs/standard.md` honest, and they cover different things:

- **cog** regenerates prose *values* from the code. The protected-key bullet in
  the *Mechanics* section is generated from `PROTECTED_ORDER` via
  `scripts/cog_helpers.py`, so reordering or extending the tuple updates the
  doc rather than silently contradicting it. Run `just docs-drift-fix` after
  touching `PROTECTED_ORDER`.
- **drift** binds the doc to code *symbols* and fails when a bound symbol's AST
  fingerprint changes without a documented review. Bindings live in
  `drift.lock`. Note that `PROTECTED_ORDER` is not drift-bound — drift
  fingerprints functions and classes, not bare module constants — which is
  precisely why the cog block above exists to cover it.

`just docs-drift` runs both. CI runs both on PRs touching `docs/`, `src/`,
`README.md`, `CLAUDE.md`, `scripts/cog_helpers.py`, or `drift.lock`.

See `.claude/skills/drift/SKILL.md` for the relink workflow when `drift check`
reports a stale anchor. Do not blindly relink: `drift link` refuses to restamp
without `--doc-is-still-accurate`, and that flag is an assertion you reviewed
both sides.

## Release process

Releases use **git-cliff** for CHANGELOG assembly and **commitizen** for
version bumping from Conventional Commits. Local flow is driven by the
`/release` slash command in `.claude/commands/release.md`; CI
(`.github/workflows/release.yml`) handles build + publish on tag push.

Install git-cliff locally via `brew install git-cliff`. CI installs it via
`taiki-e/install-action@git-cliff` (it's a Rust binary, not pip-installable).

`pyproject.toml:project.version` is the single source of truth (PEP 440) and
the only version file in the repo. There is no sync script — unlike parkour-mcp
there is no `manifest.json` or `server.json` to mirror into.

`major_version_zero = true` while the API settles: a `feat:` bumps the minor
(0.1.0 → 0.2.0), and a breaking change bumps the minor rather than forcing
1.0.0. Flip it to `false` when committing to a stable surface.

### Why: commit trailers

Every `feat:`, `fix:`, `refactor:`, and `perf:` commit MUST include a `Why:`
trailer stating user-visible impact in a single flowing sentence. **The trailer
is the source of the corresponding CHANGELOG.md bullet.** git-cliff extracts
`Why:` trailers as the user-facing prose for each entry. Commits without a
`Why:` trailer fall back to the bare subject, which produces weaker release
notes. Example:

```
fix(entries): route |= through the append path

UserDict.__ior__ delegates to `self.data |= other`, bypassing both the
__setitem__ guard and the update() override, so an in-place merge could
clobber a protected key that direct assignment would have rejected.

Why: merging a helper's frontmatter dict with `|=` now composes hint/warning contributions instead of silently dropping the earlier one.
```

Write `Why:` as a single logical line (wrap in your editor, but no hard
newlines in the value). git-cliff preserves multi-line trailers verbatim and
the Tera template flattens them, but single-line is the path of least
resistance.

`chore:`, `docs:`, `test:`, `style:`, `build:`, `ci:`, `revert:`, `release:` do
not need `Why:`. `docs:` and `test:` still appear in the changelog (under
Documentation / Miscellaneous) using their commit subject as the bullet text.

### Commit type to CHANGELOG section mapping

| Commit prefix | Section |
|---|---|
| `feat:` | Added |
| `refactor:` / `perf:` | Changed |
| `fix:` | Fixed |
| any type with `(security)` scope | Security |
| `docs:` | Documentation |
| `test:` | Miscellaneous |
| `chore:`, `build:`, `ci:`, `style:`, `release:` | (skipped) |

**Security scope convention**: Conventional Commits has no `security` type, so
security-relevant changes piggyback on existing types via a `(security)` scope.
Examples: `fix(security): harden the fence separator`, `test(security): cover
label injection`. Any commit with `(security)` in its scope routes to the
Security section regardless of type.

### Pre-releases

Public RCs are supported end-to-end. commitizen's `version_scheme = "pep440"`
emits a zero-based RC counter, so the first RC of `0.2.0` is `0.2.0rc0` — a
form `uv build` and PyPI accept. To cut an RC, the `/release` slash command
accepts an explicit opt-in and passes `--prerelease rc` to `cz bump`.
CHANGELOG.md tracks final releases only: an RC gets no section of its own, and
git-cliff folds an RC's commits into the next final. Both the local CHANGELOG
prepend and the CI release-note step anchor their commit range to the last
final `vX.Y.Z` tag, so a final cut after one or more intervening RC tags still
spans the whole range since the previous final.

### CHANGELOG.md is load-bearing for CI

The release workflow's notes step falls back to lifting the `## [X.Y.Z]`
section out of CHANGELOG.md whenever git-cliff produces empty output, and
**errors out** if both are empty. This exists because `main`'s history starts
with a single squashed `Initial commit` that matches no `commit_parsers` rule,
so v0.1.0's notes could only come from the hand-written CHANGELOG entry. A
final release with neither parseable commits nor a CHANGELOG section fails the
release run rather than publishing a blank GitHub Release.

## Conventions

- Public API is re-exported from `__init__.py`; consumers import from the
  package root, never from `_entries` / `_builder` / `_fence` / `_tips`.
- `FMEntries.__setitem__` narrows the `UserDict` contract (Liskov violation).
  This is deliberate and carries a `# ty: ignore[invalid-method-override]` —
  restriction is the entire purpose of the class.
- Guard-raise messages are long on purpose: they teach the caller the
  sanctioned write path. `TRY003` is ignored for this reason.
- Type-checker narrowing is achieved structurally (bind an attribute to a local
  before the `None` check) rather than by suppression, so the invariant reads
  the same to a human and to `ty`.

## Code references

Cite code by `path#Symbol` (Drift-style anchor), not `path:line`. Symbol
anchors survive renames, line shifts, and refactors; line numbers drift the
moment the file changes and end up pointing at the wrong code in the next
session. Examples:

- `src/betamatter/_entries.py#FMEntries` (class)
- `src/betamatter/_entries.py#FMEntries.append` (method-level scope)
- `src/betamatter/_builder.py#build_frontmatter` (function)
- `docs/standard.md#trust` (markdown heading slug)

`path:line` is correct only when the target has no symbol name (a comment,
blank line) or when emitting a permalink to a pinned SHA where the line is
frozen by the URL.
