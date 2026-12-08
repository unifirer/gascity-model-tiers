# Proposing tiers when the user hasn't stated them

Reference for `SKILL.md` Step 1. Load when the user described what roles do but
not what tier they need, when the roles come from an imported pack, or when the
agents look like an orchestrator feeding a worker.

**A description of a role is not a statement of its tier.** A pack's README or
stage map says what each agent *does*, not what intelligence it needs, so don't
read tier intent into stage ordering, "core vs optional" framing or grouping
unless the source says so outright. Proposing tiers from the heuristic below is
fine. It comes from general multi-agent-pipeline practice, not from anything
Gas-City-specific, so say the categorisation is your inference and read it back
for confirmation like any tier the user stated. If they have their own read,
theirs wins.

## Heuristic

Lean **`high`** when a role:
- makes an open-ended design, architecture or judgment call rather than
  following a fixed checklist;
- is the first stage turning ambiguous human intent into the spec every
  downstream role inherits, so mistakes compound;
- is the sole or primary producer of the deliverable (the code, the document);
- runs an open-search adversarial review: "find whatever is wrong", no fixed
  criteria;
- synthesises several upstream signals into the final go/no-go gate.

Lean **`med`** when a role:
- structurally decomposes or transforms inputs that are already settled;
- runs a consequential gate that is nonetheless checklist-style;
- runs adversarial review scoped to one named category (e.g. only edge cases).

Lean **`low`** when a role:
- checks output against criteria that already exist, such as a self-check or an
  audit against a written checklist: bounded verification, no discovery;
- runs a patrol or housekeeping loop that still has to interpret what it sees
  (is this stuck? is this merge clean?) or whose silent mistake could propagate.

Lean **`trivial`** when a role:
- applies a fixed rule or template with nothing to interpret: relaying,
  reformatting, filling in a template, renaming;
- looks up or routes by exact match (a label, a keyword, an ID);
- polls or heartbeats for a literal condition and reports it unchanged;
- produces output whose errors are obvious at a glance or rejected by a
  deterministic check downstream.

These are tendencies to weigh, not a decision tree. A role can show traits from
more than one bucket; flag genuinely ambiguous roles to the user rather than
picking silently.

**The `low` / `trivial` line.** If the role must interpret anything, or a quiet
mistake could propagate, it is `low`. `trivial` is for work where there is
nothing to get subtly wrong. When unsure, go up one tier: an over-powered
routine role wastes a little money, while an under-powered one can corrupt work
unnoticed.

## Worked example: the `bmad` pack

The `bmad` pack vendors ten agents, and neither its README nor its stage map
assigns any of them a tier. Applying the heuristic:

- **high** — `bmad.architect` (owns the post-PRD architecture stage);
  `bmad.prd-writer` (first stage, produces the PRD everything inherits);
  `bmad.story-implementer` (the one agent producing production code);
  `bmad.blind-hunter-reviewer` (open "hunt for whatever is wrong", no fixed
  checklist); `bmad.bmad-review-synthesizer` (reconciles the review lanes into
  the approve/fix call before the gate passes).
- **med** — `bmad.epic-story-decomposer` (structured decomposition of an
  already-approved architecture); `bmad.readiness-reviewer` (consequential but
  checklist-style gate); `bmad.edge-case-reviewer` (adversarial review scoped to
  edge cases).
- **low** — `bmad.story-self-checker` (checks its own output against the
  story's stated criteria); `bmad.acceptance-auditor` (bounded verification
  against already-written acceptance criteria).
- **trivial** — none. Even the two checkers interpret an artifact against
  criteria, which is more than applying a fixed rule or template.

Treat this as a proposal, not a fact about the pack. Read it back as a
role → tier table.

## Common shape: orchestrator + worker (code-editing pipelines)

A common two-role split for code-editing pipelines. Recognise it when the user's
agents already decompose this way; don't propose it unprompted for setups that
don't.

```
[User prompt] → orchestrator (med) → isolates context/files → worker (high) → precise edit
```

- **Orchestrator — `med`.** Routing, triage, task breakdown, formatting and tool
  calls are schema-following, not open-ended judgment, so they don't need
  `high`. Most of such a pipeline's latency and token burn tends to come from
  planning and re-reading context rather than the final edit, so `high` here is
  usually waste, not safety margin. Drop to `trivial` only if routing is
  literally exact keyword or label matching with no interpretation (`low` if a
  little interpretation remains). Go up to `high` only if the routing decision
  itself needs complex, abstract dependency planning; then it has stopped being
  routing and become the `high` judgment call itself, so flag that to the user
  rather than tiering it `med` by default.
- **Worker — `high`.** The actual edit: algorithmic logic, structural
  refactoring. Code editing is fragile. A mistake ripples across the system
  (broken syntax, dropped imports, hallucinated code), which is exactly the
  "expensive to unwind" criterion `high` is defined by.
- **The orchestrator is also a context gatekeeper for the worker**, not just a
  router: narrow the worker's input to the exact files or snippets that need to
  change instead of the whole codebase, and push it to emit diffs or
  search/replace blocks rather than full rewrites, so the worker's reasoning goes
  on the logic of the fix rather than on regenerating boilerplate.

This names a common case; it adds no new rule. A role that isolates and hands
off narrow, precise edit work leans `high` per the heuristic above; one that
routes, breaks down or reformats settled work lands in `med` (or lower, as
above). Confirm the mapping with the user rather than assuming their roles are
named orchestrator/worker, and never let the pattern smuggle in a model name:
provider, model and effort are still asked per role (`SKILL.md`, Step 1).
