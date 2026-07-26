# The betamatter Standard

> Extracted from parkour-mcp 2026-07-07. This is the surface-agnostic core
> of the parkour frontmatter standard
> (`parkour-mcp/docs/frontmatter-standard.md`), distilled from the original
> standard, an audit of how parkour's tool modules populate frontmatter in
> practice, and an adversarial review of a second consumer's MCP surface
> design that caught the drift failure mode this document exists to prevent.
> Consumer-specific material (per-tool field tables, domain field
> vocabularies) stays in the consuming projects as declared deltas.

betamatter: *structured beta for the agent driving the tools.*

## Purpose

Every tool response has two channels:

- The **body** — the answer: the content the caller asked for.
- The **frontmatter** — a YAML sidechannel *about* the answer: an information
  panel for the driver, not a service log.

The LLM is the user. Frontmatter exists to answer the driver's next question
— *"what would I do with this result?"* — and to carry trusted signals that
must never mix with untrusted content. It is a steering FYI: information that
surfaces indirectly while fulfilling the call. It is never a transport for
the call's direct product.

## The line: handles, shape, steering

Frontmatter carries exactly three kinds of value:

1. **Handles** — values a follow-up call passes as an argument: resource
   identifiers, revision refs, content hashes, seeds, as-executed
   (post-clamp) parameters. Handles enable reproduction and drill-down; they
   are the purest form of next-action steering.
2. **Shape** — descriptors of what the body (or a ledger/artifact store) now
   contains, never the contents: counts, totals, windows, tables-of-contents
   of drillable outputs, artifact pointers.
3. **Steering** — the guidance fields (below), phrased at the driver about
   engaging instruments at the right moment.

Everything the driver would quote as *the answer* — listings, records,
summaries, reports, result rows, confirmations of what a mutation changed —
renders in the body. **Every response has a body.** A frontmatter-only
response makes the sidechannel the channel by construction, and is a defect.

**Acid test: strip the frontmatter; if the response no longer answers the
call, payload has leaked into the sidechannel.**

The drift this guards against is seductive: frontmatter is conveniently
structured, so direct results migrate into it one field at a time until the
body is an afterthought. Counts stay; the counted things do not.

## Guidance fields

Six fields carry voice; each has one job:

| Field      | Scope         | Purpose |
|------------|---------------|---------|
| `hint`     | Same tool     | Operational guidance for what to try next |
| `see_also` | Different tool| Cross-tool pointer to a complementary instrument |
| `note`     | Explanatory   | Why something is the way it is; side-effect disclosure |
| `warning`  | Advisory      | Degraded/clamped/conflicting execution — the call succeeded, with caveats |
| `alert`    | Precautionary | Retroactive invalidation of prior output (see below) |
| `tip`      | Educational   | Once-per-session lesson about when to engage an instrument |

Factual fields (identifiers, counts, provenance) carry no voice and are
exempt from phrasing rules.

### Phrasing doctrine

Every voiced field speaks to the driver about observable behavior,
parameters, and instrument fit. Implementation names earn inclusion only when
they prime correct invocation (an algorithm name that shapes a query, a
structural property that shapes expectations). Dashboard internals — cache
states, fast paths, server caps, gates, flags, subsystem names — do not
appear; the driver-facing equivalent names the parameter, the limit, and the
consequence. Not `clamped (server cap)` but
`clamped to 500 (the per-run maximum; requested 1000) — variance widens accordingly`.

### `alert` semantics

`alert:` is reserved for output that **retroactively changes the
trustworthiness of prior output in this session or calls in-flight synthesis
into question** — a retraction, an invalidating supersession. Two hard rules:

- It fires only when prior session output is actually affected; absent that,
  the same fact is a `note:` or nothing. Rarity is the field's signal value.
- Its value uses only structurally-validated components (identifiers,
  revisions, ranges, dates in fixed formats, closed enums). Free-form text
  from any external author renders in the body, never in `alert:`.

### `tip` semantics

`tip:` is pedagogical — a pattern worth knowing, useful only before the
lesson lands. Mechanics:

1. **Single-write** per response (not a multi-contributor key).
2. **Fire-once per process**, deduplicated by a stable ledger ID; the tip is
   marked spent when it *renders*, not when a tool intends it — a call that
   errors before building frontmatter does not burn the tip.
3. **Deterministic content**: tips enter by registry ID, never as literal
   strings. Templates may carry placeholders resolving to launch-time
   constants; they must not carry per-response variation (counts, dates,
   caller data). A value that needs those belongs on `hint:`.

Trigger IDs may be process-scoped or scoped to a resource
(`lesson::<resource-digest>`); the ledger keys on the full tuple. Conditional
*triggers* with invariant *content* is the model.

## Trust

- **Provenance is judged by who wrote the bytes, never by what the bytes
  claim.** Content whose author is not the server is untrusted — regardless
  of any self-description, manifest flag, or claimed origin. Trust is
  asserted by the server (shipped with the distribution, allowlisted,
  signed), or it is absent.
- Untrusted content renders inside a **fence** (box-drawing delimiters,
  per-line provenance marking, separator lines inside both boundaries) so
  the trust signal is continuous. Labels rendered inside fences are
  sanitized (non-printables stripped) against structure injection.
- Responses that carry a fence set a `trust:` advisory in frontmatter;
  responses with no fence carry no `trust:` field.
- **No externally-authored data in frontmatter.** Frontmatter is the trusted
  metadata boundary; a third-party string placed there inherits the trust of
  tool-generated metadata and opens an injection vector. Identifiers may
  appear only after structural validation (charset-restricted slugs, regex-
  checked formats, closed enums) — structural validation is the load-bearing
  premise of "trusted by construction."
- A consumer's *default* polarity may differ (parkour: default-untrusted web
  content; a simulator: default-trusted engine output). The rules above are
  polarity-independent: fence what the server didn't author, keep it out of
  frontmatter either way.

## Mechanics

- **One builder.** The library's frontmatter builder is the sole mechanism
  producing `---` blocks; consumers never hand-assemble YAML.
- **Formatters produce body content only**; the caller prepends frontmatter.
<!-- [[[cog
import sys; sys.path.insert(0, "scripts")
from cog_helpers import protected_keys_count_word, protected_keys_inline
cog.out(f"""- **Protected multi-contributor keys** ({protected_keys_inline()}
  — {protected_keys_count_word().lower()} in total) are written via append, never
  assignment — multiple subsystems contribute to one response, and direct
  assignment silently drops prior contributors. The entries container raises on
  direct assignment to a protected key; append promotes scalar → list on the
  second write; `None`/falsy contributions are dropped silently so conditional
  callers need no preflight.
""")
]]] -->
- **Protected multi-contributor keys** (`hint`, `warning`, `note`, `see_also`, and `alert`
  — five in total) are written via append, never
  assignment — multiple subsystems contribute to one response, and direct
  assignment silently drops prior contributors. The entries container raises on
  direct assignment to a protected key; append promotes scalar → list on the
  second write; `None`/falsy contributions are dropped silently so conditional
  callers need no preflight.
<!-- [[[end]]] -->
- **`None` values are skipped** by the builder, so conditional fields pass
  through cleanly.
- **Lists render adaptively**: single-item lists as scalars, multi-item as
  YAML sequences.
- **Frontmatter dicts are not transport vehicles.** Only values destined for
  output enter the entries container; data needed by downstream code travels
  as parameters. This prevents leakage when a pop step is missed.
- **Errors**: transport/usage failures (unknown resource, malformed query,
  bad arguments) are bare self-describing strings with no frontmatter.
  Domain findings about submitted input (a validation report, a lint result)
  are the *product* of a successful call: body report plus frontmatter.
- **Pagination** splits three ways: window *facts* (totals, showing/window
  fields) in frontmatter; the position *narrative* ("N more — use offset=…")
  in the body, because pagination is content; `hint:` only when there is
  genuine guidance beyond "there are more."
- **Parameter conflicts**: when incompatible parameters combine, pick the
  strongest signal and `warning:` the ignored ones rather than erroring —
  unless there is no clear winner, which is a hard error. Never waste the
  driver's round-trip on a recoverable conflict.
- **Succeed-and-warn over silent clamping**: guard rails (caps, timeouts,
  budgets) surface as `warning:` with the observable limit and the requested
  value; a clamp never passes silently.

## Consumer contract

Each consuming project maintains a deltas document: its default trust
polarity, its factual field vocabulary, its per-tool required-fields tables,
and its tip registry. The library owns the invariants above, the canonical
protected-key order (doc-sync helpers consume it from the library, not a
copy), the builder/fence/ledger implementations, and this standard.

Golden-file transcripts in consumer test suites must be byte-producible by
the library's builder — if the builder emits one line per scalar, transcripts
contain no folded multi-line values. Rendering policy for long values is
decided here, once, for everyone.

**This standard governs the sidechannel only.** It is never a source of
truth for body payload shapes — those belong to the consumer's domain
design. Example outputs embedded in this standard or in a consumer's surface
docs are illustrations of the discipline; when they disagree with the domain
design docs, the examples are realigned to the domain docs, never the
reverse.
