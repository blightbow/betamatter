---
description: Cut a new release (stage bump, review, commit, tag). Push stays manual.
---

Walk the user through the betamatter release flow. This stages and
tags locally; the user pushes when ready (yubikey required).

## Special case: the v0.1.0 initial release

Steps 1-4 do not apply to the first release and will fail if you try
them. `main` has no tags and its only commit is a non-conventional
`Initial commit`, so `cz bump --get-next` exits 21 with
`[NO_COMMITS_TO_BUMP]` and `git cliff` produces nothing. That is
expected, not a misconfiguration.

`pyproject.toml` already reads `0.1.0` and CHANGELOG.md already carries
a hand-written `## [0.1.0]` section, so nothing needs staging. Go
straight to:

```
just tag v0.1.0
```

then hand off per step 6. CI's release-notes step falls back to the
CHANGELOG.md section when git-cliff yields nothing, which is exactly
this case. Every release after v0.1.0 uses the normal flow below.

## Step 1: Preflight

Run these in parallel and report briefly:

- `git status` (working tree must be clean)
- `git log origin/main..HEAD --oneline` (show the commits that will ship)
- `uv run cz bump --get-next --yes` (next version from commits since last tag)

Abort if working tree is dirty or no commits ahead of origin/main.
Flag to the user instead of proceeding.

Also spot-check that every `feat:` / `fix:` / `refactor:` / `perf:`
commit in the range carries a `Why:` trailer. Run
`git log origin/main..HEAD --format='%h %s%n%(trailers:key=Why,only)'`
and flag any commits that are missing one. `Why:` trailers are the
source of release-note prose; commits without them fall back to the
bare subject which produces weaker changelog entries.

CAVEAT: git's `%(trailers)` only recognizes trailers in the final
contiguous block of the message. The house style puts a blank line
between `Why:` and `Co-Authored-By:`, which splits them, so this command
reports `Why:` as missing on commits that actually have one. git-cliff
uses its own footer parser and extracts them correctly. Do not act on a
"missing" result here alone — confirm against the Step 2 git-cliff
preview (if the bullet renders as the `Why:` prose, the trailer is fine;
if it renders as the bare subject, it is genuinely absent).

## Step 2: Preview

Show the user what will land:

```
uv run cz bump --dry-run --yes
LAST_FINAL=$(git tag --list 'v*' --merged HEAD --sort=-v:refname | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | head -1)
git cliff --tag v<NEXT> "$LAST_FINAL..HEAD"
```

where `<NEXT>` is the version from step 1. Together these preview the
version bump and the assembled CHANGELOG entry without writing
anything. The range starts at `$LAST_FINAL`, the most recent final
`vX.Y.Z` tag, rather than `--unreleased`: when a release is cut after
intervening RC tags, `--unreleased` would span only the post-RC
commits, so the final's entry would omit the bulk of the work. Pause;
let the user approve or ask for commit-message edits (via
`git commit --amend` or `git rebase -i`) before you stage.

NOTE on version arithmetic: `major_version_zero = true` is set in
`pyproject.toml`, so while betamatter is pre-1.0 a `feat:` bumps the
*minor* (0.1.0 → 0.2.0) and a `BREAKING CHANGE:` also bumps the minor
rather than forcing 1.0.0. If commitizen proposes 1.0.0, that means the
setting was flipped — confirm with the user that a stable-API
commitment is actually intended before proceeding.

If the user wants a public RC (finals-only is the default), they can
ask for it explicitly. For an RC, step 3's `cz bump` becomes:

```
uv run cz bump --version-files-only --yes --prerelease rc
```

commitizen's `pep440` scheme emits a zero-based counter — the first RC
of `0.2.0` is `0.2.0rc0` (PEP 440, which `uv build` and PyPI accept). Do
NOT pass `--prerelease-offset`: it shifts only the first RC and is
silently ignored on every later bump, leaving a misleading no-op in
config. An RC also does NOT prepend to CHANGELOG.md — that file tracks
final releases only, and git-cliff folds an RC's commits into the next
final section. For an RC, skip the `git cliff ... --prepend` line in
step 3; the RC's GitHub Release notes are assembled by CI.

## Step 3: Stage the bump

```
uv run cz bump --version-files-only --yes
```

commitizen bumps `project.version` in `pyproject.toml` only. It does
NOT commit or tag. `--yes` is safe here because the user saw the
preview in step 2 and approved.

`pyproject.toml:project.version` is the single source of truth and the
only version file in this repo — unlike parkour-mcp there is no
`manifest.json` or `server.json` to mirror into, so there is no sync
script to run. The CI workflow re-checks the tag against pyproject
before it publishes anything.

Then assemble the changelog entry (finals only):

```
NEXT=$(uv run python3 -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])")
LAST_FINAL=$(git tag --list 'v*' --merged HEAD --sort=-v:refname | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | head -1)
git cliff --tag "v$NEXT" "$LAST_FINAL..HEAD" --prepend CHANGELOG.md   # finals only — skip this line for an RC
```

`git cliff --prepend` parses Conventional Commits from that range,
extracts `Why:` trailers as user-facing narrative, and prepends an
assembled `## [$NEXT] <date>` section to `CHANGELOG.md`. The range is
anchored to the last final `vX.Y.Z` tag (not `--unreleased`) so a final
cut after RC tags still spans the whole body of work. **For an RC, skip
this line entirely** — CHANGELOG.md tracks final releases only.

## Step 4: Review

- Show `git status` to confirm the changed set (pyproject, uv.lock,
  CHANGELOG).
- Show `git diff` for the new CHANGELOG.md entry specifically.
- git-cliff renders the `Why:` trailer as the bullet text. If any
  trailer was written loosely at commit time, this is the last chance
  to tighten it. Options: amend the commit's trailer and re-run
  `git cliff --tag "v$NEXT" "$LAST_FINAL..HEAD" --prepend CHANGELOG.md`
  (after reverting the previous CHANGELOG edit), or hand-edit
  CHANGELOG.md directly. The latter is simpler for small wording tweaks.
- Sanity: every `feat:` / `fix:` / `refactor:` / `perf:` commit in
  the range should produce a bullet in the matching section. Flag any
  that are missing (probably means the commit's type didn't match any
  `commit_parsers` rule in `pyproject.toml`).
- The CHANGELOG entry is not cosmetic for this repo: the release
  workflow falls back to lifting the `## [$NEXT]` section out of
  CHANGELOG.md whenever git-cliff produces empty notes, and errors out
  if both are empty. A final release with no CHANGELOG section will
  fail CI at the release-notes step.

## Step 5: Commit, then tag

Order matters: commit before tag so the tag points at the release
commit, not its parent.

```
git add pyproject.toml uv.lock CHANGELOG.md   # drop CHANGELOG.md for an RC
git commit -m "release: v<NEXT>"
just tag v<NEXT>
```

Stage the release files explicitly. Do NOT `git add -A`: an untracked
directory in the tree would otherwise be swept into the release commit.
The release touches `pyproject.toml`, `uv.lock` (cz rebuilds it), and —
finals only — `CHANGELOG.md`. An RC does not modify `CHANGELOG.md`, so
omit it. Confirm the staged set with `git status` before committing.

`just tag` runs the doc-sync gate (`cog --check` + `drift check`) and
the test suite (which carries ruff and ty via addopts) before creating
the annotated tag.

## Step 6: Hand off

Remind the user (substitute the current branch — releases need not be
cut from `main`):

> Tag created locally. Push the current branch and the tag with:
>
>     git push origin <branch> --follow-tags
>
> The release workflow fires on the tag push and handles: tag/pyproject
> verification, the test suite, `uv build`, PyPI OIDC publish, and
> GitHub Release creation (notes assembled by git-cliff over the range
> since the last final tag, falling back to the CHANGELOG.md section).
> Watch the run at: https://github.com/blightbow/betamatter/actions

The trigger is the tag, not the branch: the workflow keys on
`refs/tags/v*` and runs regardless of which branch the tag is pushed
from.

Do not push. Do not trigger the workflow. The user pushes.
