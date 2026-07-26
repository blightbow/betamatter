# Changelog

All notable changes to betamatter will be documented in this file.

Format: https://keepachangelog.com/en/1.1.0/
Versioning: https://semver.org/spec/v2.0.0.html

## [0.1.0] 2026-07-26

### Added

- First release. betamatter is the YAML-frontmatter layer for MCP tool responses whose user is the LLM, extracted from [parkour-mcp](https://github.com/blightbow/parkour-mcp) so a second consumer can adopt the same discipline without vendoring it. Four pieces ship: `FMEntries`, a `UserDict` subclass that refuses direct assignment to the multi-contributor guidance keys (`hint`, `warning`, `note`, `see_also`, `alert`) so two subsystems depositing on the same key in one response compose instead of the second silently dropping the first; `build_frontmatter`, the sole sanctioned producer of `---` blocks, which skips `None` values, renders single-item lists as scalars and multi-item lists as YAML sequences, and commits to one line per scalar so consumer golden-file transcripts stay byte-producible; `fence_content`, the box-drawing datamark fence that marks untrusted content per-line so the trust signal survives truncation and context compression, with label sanitization against structure injection; and `TipLedger`, a fire-once ledger for educational `tip` entries that marks a tip spent when it *renders* rather than when a tool intends it, so a call that errors before building frontmatter does not burn the tip.
- The conventions themselves — the handles/shape/steering line, the six guidance fields and their phrasing doctrine, `alert` and `tip` semantics, the trust rules, and the consumer contract — are specified in [docs/standard.md](docs/standard.md). Consuming projects declare their own trust polarity, field vocabulary, and tip registry as deltas against it; the library owns the invariants and the canonical protected-key order.
