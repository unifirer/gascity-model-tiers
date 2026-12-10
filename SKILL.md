---
name: gascity-model-tiers
description: Assign models, reasoning effort and providers to Gas City (gastownhall/gascity, `gc`) agents by role with a high/med/low/trivial intelligence-tier convention in city config, not hardcoded model names. Use whenever the user wants to tier agents; give some agents, roles, slots or rigs a different, cheaper or stronger model or effort; asks which role should get which model (smart vs cheap, costly/slow/dumb agents, easy routine jobs); or mentions providers, upstreams, option_defaults, args_append, provider presets, agent_defaults, patches.agent, patches.rigs or rigs.overrides, including tiering an imported pack's agents. Also use to wire a CLI that isn't a built-in preset via ACP (Agent Client Protocol; supports_acp, session = "acp", [session.acp], "speaks ACP", e.g. jcode) as a custom provider, and when config fails with "not in the options schema", "not found in merged config" or "missing referenced providers". For installing or repairing Gas City itself, use gascity-install instead.
compatibility: Requires the Gas City CLI (`gc`) and a city directory (city.toml; pack.toml too on the current agents/ layout). Checking a provider's real option schema needs the gascity source for your build (`internal/worker/builtin/profiles.go`); scripts/provider_schema.py (Python 3, stdlib) reads a local copy or fetches one by commit or tag, or read it by hand. Custom ACP providers need the agent CLI on PATH. Schema facts are build-specific, so record `gc version --long` first.
---

# Gas City intelligence tiers by role

Tiering records each agent role's **intelligence requirement** — `high`, `med`,
`low` or `trivial` — and the real config that backs it. It is a convention
layered on ordinary Gas City config, not a built-in feature; say so plainly if
asked.

**Scope:** tier assignment, the config surfaces that carry a tier, and wiring in
the providers (built-in or custom/ACP) a tier is applied to. Installing,
building or repairing Gas City itself (WSL build, beads/Dolt setup, storage-mode
migration, error signatures) belongs to `gascity-install`; don't let bring-up
notes accumulate here.

## The tiers

Gas City hardcodes no roles ("mayor", "polecat", "witness" are pack names, not
platform concepts), so a tier has to be attached at the config layer, per agent.

| Tier | Typical work | What a mistake costs |
|---|---|---|
| `high` | planning, architecture, cross-context reasoning, judgment calls | expensive to unwind |
| `med` | the default: scoped, frequent, well-specified implementation work | moderate; usually caught in review |
| `low` | monitoring/patrol loops, mechanical merge and housekeeping work | low bar, but volume or silent errors add up |
| `trivial` | very easy, routine work that follows a fixed rule or template: relaying or reformatting text, exact-match routing or lookup, polling for a literal condition | cheap and obvious, or rejected by a deterministic check |

Between `low` and `trivial`, choose `low` if the role has to interpret anything
or a quiet mistake could propagate. An over-powered routine role wastes a little
money; an under-powered one can corrupt work unnoticed.

## Ground rules, and why

1. **Ask which provider(s); never default to one.** Gas City ships ~18 built-in
   worker providers (listed in `internal/worker/builtin/profiles.go`), and any
   CLI that speaks ACP can be added as a custom one. A guessed provider yields a
   config for a CLI the user doesn't run. Examples here use angle-bracket blanks
   (`<provider>`, `<HIGH_MODEL>`, `<MODEL_FLAG>`) that you replace with what the
   user gave you; `jcode` in the ACP reference is a stand-in CLI name. None of
   them are preset ids.
2. **Talk in tiers; never write a model string the user didn't give you.** Model
   ids are renamed independently of Gas City, and a wrong one fails at launch or
   is silently dropped. Keep `<HIGH_MODEL>` / `<MED_MODEL>` / `<LOW_MODEL>` /
   `<TRIVIAL_MODEL>` until they answer: *"what model do you want for each tier
   you're using on `<provider>`?"*
3. **Effort is optional and not universal.** Whether a provider can express
   effort, and which values it accepts, depends on the provider and the build.
   Confirm per provider; keep `<HIGH_EFFORT>` … `<TRIVIAL_EFFORT>` placeholders
   until then.
4. **Tier labels are not effort values.** Gas City's effort vocabulary is
   separate (`low · medium · high · xhigh · max`, a subset per provider), so
   `med` is not `medium`, and how tiers map onto effort is the user's call.
   Separating four tiers by effort alone takes four distinct steps, and some
   providers accept fewer (three on `antigravity`), so effort may not separate
   every tier everywhere; make up the difference with the model, or with a
   provider-specific lower thinking level where the CLI has one. Where the
   provider exposes enough steps, holding the model fixed and varying effort is
   a legitimate, often more portable way to express tiers, since model ids get
   renamed independently.
5. **Confirm flag names and keys; don't write them from habit.** A wrong flag
   fails the way a wrong model id does: at launch, or by being dropped. For a
   provider whose tier travels through `args_append`, the CLI's own flags come
   from the user or from `<cli> --help` (`omp` uses `--model` and `--thinking`).
   A blank like `<MODEL_FLAG>` in an example is never a value to ship.

## Workflow

If you can't run commands in this session (plain chat), ask the user to run the
`gc` and `python` commands below and paste the output. Don't guess the results.

### Step 0 — Establish ground truth

Schema facts are **build-specific**, and so is the config layout. Three habits
prevent most past errors:

1. **Record the build, and a doctor baseline.** `gc version --long` prints the
   version, the full commit and the build date in one line
   (`1.5.1 (commit: 4f698fe2a7ee…, built: …)`), and `gc version --json` emits
   the same fields as JSON — prefer those; they need neither `go` nor network.
   The `go version -m "$(command -v gc)"` fallback below is only for a `gc`
   that prints just `dev` with no commit at all, and it needs a Go toolchain
   on PATH (many `gc` hosts have none): it gives the module commit, the 12 hex
   digits at the end of the pseudo-version (`…-20260911164125-2068171b4ad2`). A
   release build such as `1.5.1` is identified by its tag (`v1.5.1`). Then run
   `gc doctor` once and keep the output. Red lines that exist before you touch
   anything (a legacy-layout warning, say) aren't yours to fix and shouldn't be
   mistaken for damage from your edits.
2. **Read what that build's built-in providers declare.**
   `python3 <skill-dir>/scripts/provider_schema.py --commit <sha-or-tag>`
   (`py -3` on Windows; `python` only where it already points at Python 3).
   If no Python 3 is on PATH, say so and read the catalog by hand
   (below) rather than failing the step. `<skill-dir>` is the folder this SKILL.md
   was loaded from; use its absolute path. The script needs neither `gc` nor
   your city directory, so a bare `scripts/provider_schema.py` run from the city
   folder fails with "can't open file". It shows, per provider, the options it
   declares, the effort values, and which providers declare no schema at all.
   A provider whose `OptionsSchema` is written in a shape the script can't
   resolve is listed separately as "OptionsSchema not readable" — treat that as
   unknown, not as schema-less, and read its entry by hand.
   You can also pass a local `profiles.go`. Don't infer any of this from
   `strings` on the binary: a hit for `effort` proves nothing about the provider
   you're configuring. Custom ACP providers never appear in this catalog, by
   design.

   If the script is missing (a skill folder with no `scripts/` is an install
   that predates it; update when convenient), no Python 3 is on PATH, or the
   network is blocked, don't skip the step: read the catalog by hand, as described in
   `references/provider-option-schemas.md`, "Reading `profiles.go` by hand".
3. **Detect the agent layout.** The tier keys are the same in both layouts, but
   the layouts are not interchangeable. On `v1.5.1` the deciding factor for a
   legacy city is whether a root `pack.toml` exists (below): with one, only the
   pack layout loads; without one, `[[agent]]` loads and tiers normally:
   - *Pack layout (current):* `pack.toml` at the city root and an
     `agents/<name>/` folder per agent — usually holding an `agent.toml` with
     flat top-level keys such as `provider` and `option_defaults`. The folder
     name is the agent's name and discovery is **folder-based**: `gc agent add`
     writes the prompt template plus an `agent.toml` that may stay empty until
     a setting gives it content (a `--suspended` add, for one, populates it). On `v1.5.1` discovery is **folder-based** in the
     strong sense: a bare `mkdir agents/foo` with no files at all, a folder
     holding only `prompt.template.md`, and one holding only
     `agent.toml` each already show up in `gc agent list` as a slingable agent
     — so a stray folder is an agent, and an empty `agents/<name>/` left by a
     deleted agent still counts.
     Scaffold an agent with `gc agent add --name <name>`. That command refuses
     in a city with no root `pack.toml`, and an `agents/<name>/agent.toml` made
     by hand in such a city is never discovered. If you write `pack.toml` by
     hand, `name` and `schema` go under a `[pack]` table (`[pack]` with
     `name = "<city>"` and `schema = 2`); a top-level `name =` fails with
     `unknown field "name"` and omitting `schema` fails with
     `[pack] schema is required`, either of which blocks every config-reading
     command (`gc config show`, `gc agent list`, `gc start`, …). `gc doctor`
     still runs and reports the error, so a working `gc doctor` does not mean
     the city is loadable.
   - *Legacy layout:* `[[agent]]` tables in city.toml. Whether that is merely
     flagged or fatal depends on the build **and on whether a root `pack.toml`
     exists**, so check before promising anything: on release `v1.5.1` a city
     **with** a root `pack.toml` aborts every `gc` subcommand with
     `PackV1 config surfaces are no longer supported:` /
     `unsupported PackV1 [[agent]] tables; move each agent to
     agents/<name>/agent.toml`, and `gc doctor` shows `✗ expanded-config-load`
     alongside `✗ v2-agent-format`. The same city **without** a `pack.toml`
     loads and tiers normally on `v1.5.1` — `expanded-config-load` stays green,
     `option_defaults` on the `[[agent]]` block is consumed, and only
     `v2-agent-format` is red (reproduced 2026-12-08; the difference is the
     `pack.toml`, not the build). The older dev build `2068171b4ad2` was
     reported to load it with just the layout warning; that build was not
     re-checked for this revision (`references/gotchas.md` #13).

   Write tier config in the layout the city already uses. Don't migrate a legacy
   city as a side effect: mention the red line and let the user decide. But
   note the ordering problem — on `v1.5.1` a legacy city **with** a root
   `pack.toml` cannot be tiered at all until it is migrated, because `[[agent]]`
   blocks the whole config from loading; there the migration is a prerequisite,
   and the honest answer is to say so rather than write config that cannot load.
   (A legacy city with no `pack.toml` tiers in place, above.) (In plain chat, ask
   whether there is a `pack.toml` and an `agents/` folder or `[[agent]]`
   tables.)

4. **Operate the city from one OS and toolchain.** Mixed Windows/WSL `bd` and
   `gc` invocations against one store can wedge it (each side computes a
   different store identity and refuses the other's proxy), after which even
   read-only tier checks fail or time out. Run every command for a city from
   the same side you administer it from, and treat a suddenly failing store as
   an install/ops problem (`gascity-install`), not a tiering error.
5. **Check inherited city environment before trusting `cd`.** Agent panes
   inherit `GC_CITY` (and related `GC_*` scope variables) pointing at their
   home city, and `gc` resolves the city from `GC_CITY` ahead of the working
   directory, so `cd` into a scratch or target city does **not** retarget
   `gc` (reproduced 2026-12-09: scratch probes silently hit the real city,
   scaffolded stub agents there, and a blanket session kill took down the
   mayor). Print `GC_CITY` first; unset it or pass `--city` explicitly for
   any city other than the inherited one, and confirm the city path `gc`
   reports (`gc agent list`, `gc config show`) before any mutating command.
   Kill only session ids your test created, never every id `gc session list`
   shows.
6. **Pin the invocation's working directory when a launcher rewrites paths.
   The WSL distro is a variable, not a constant.** A Windows `gc.cmd` ->
   WSL launcher that `cd`s to a mapped path and execs the ELF can still
   resolve the city under a different spelling inside `bd`, which then
   fails with `scope ownership journal path drift for "city"` on every
   store-touching command (`gc bd`, `gc sling`, `gc session list`) while
   `gc agent list` and `gc config show` (config-only) stay green.
   Which spelling is real depends on the distro `gc` actually runs in,
   and the two spellings are not interchangeable across distros:
   `docker-desktop` mounts the drive at `/mnt/host/j/...` (and also
   answers `/mnt/j/...`), while `GasCity` mounts it at `/mnt/j/...` and
   `/mnt/host/j/...` there is at best an empty skeleton with no
   `city.toml`. The journal (`.gc/scope-ownership.json`) records one
   spelling (`/mnt/host/...` on the retest host); from the other distro
   that spelling may not resolve (rechecked 2026-12-11 on `v1.5.1`:
   direct ELF in `GasCity` with `GC_CITY` aligned to `/mnt/j/...` and
   cwd `/mnt/j/...` still drifted on every store-touching command).
   Diagnose from the side `gc` actually runs on: identify that distro,
   confirm `city.toml` exists under the journal's spelling **in that
   distro**, and only then run the ELF and `bd` directly there with that
   spelling as the working directory. Aligning `GC_CITY` and cwd is not
   sufficient when the journal spelling is unreachable from that distro;
   the drift is then an install/ops defect (`gascity-install`), not a
   tiering error. Two launcher signatures belong here: a launcher that
   rewrites a `--city` path by stripping `!!!` (`.../!!!skills/...`
   becomes `.../skills/...`), and `gc status` reporting a supervisor
   binary mismatch (a supervisor started from a different `gc` binary,
   e.g. a distro-local `1.5.1-v74fork`, than the launcher ELF) — neither
   is a tiering defect.
7. **Existence-check provider commands before launching.** `gc doctor`
   passing `provider-catalog` and `expanded-config-load` does not prove a
   custom provider's `command` / `path_check` path exists on the host that
   runs `gc` (reproduced 2026-12-10/11: `command =
   "/root/.local/bin/gc-jcode"` was absent in the `GasCity` distro,
   which has only a 72-byte `jcode` wrapper, while `docker-desktop` had
   the 856-byte shim; in both cases the city loaded and every agent
   resolved, and only a launch would have failed). Test the exact
   `command` and `path_check` paths from the `gc` host (Step 0 item 6:
   the distro is a variable) before calling a tier ready. A missing
   shim is an install defect; a shim that exists but wraps the wrong
   cloud is still Step 3 item 6's launched-command check.

### Step 1 — Gather what's missing

Ask for everything in one message:

1. **The role/slot list** — agent names in their config, or the roles they are
   about to create.
2. **A tier per role.** If they only described what each role does, propose
   tiers and confirm before writing config; load
   `references/tier-heuristics.md` (it also covers imported-pack roles and the
   orchestrator/worker split) and say which tiers are your inference.
3. **The provider(s)** — the CLI names under `[providers]`. If one isn't a
   built-in preset, ask whether it speaks ACP before assuming it can't be wired
   in (`references/acp-providers.md`).
4. **The model per tier per provider.** Ask; never infer.
5. **Whether effort is part of the plan, and the value per tier per provider**,
   asked separately from model. Check the provider can express it
   (`references/provider-option-schemas.md`).
6. **The CLI's flag names, for any provider whose tier travels by
   `args_append`** (no schema, or custom). Ask, or run `<cli> --help`. Step 2
   needs the real model flag and effort/thinking flag, not guesses.

Only the tiers the user actually uses need config; don't build `trivial`
presets for a city with no trivial roles.

### Step 2 — Choose the carrier, then wire it

`option_defaults` is symbolic: gc translates a value into the provider's own
flags, so a key is legal only if the provider's options schema declares it.
`args_append` appends raw CLI flags and exists only on
`[providers.*]` (and `[[patches.providers]]`), never on an agent — and on
`v1.5.1` it reaches a built-in-derived preset's tmux launch but never a custom
provider's launch (`references/gotchas.md` #5, #6). That decides the carrier:

| Provider kind | Carrier | Where it goes |
|---|---|---|
| Built-in whose schema declares the key | `option_defaults` | on the agent (or a `[[patches.agent]]` for pack agents), so one provider serves every tier; or once on a named preset when many agents share a tier |
| Built-in that doesn't declare it (`omp`, `amp`, …) | `args_append` with the CLI's real flags | one `[providers.<name>-<tier>]` preset per tier in use; agents point at it with `provider` |
| Custom provider (`base = ""`, e.g. an ACP CLI) | Declare the provider's own `options_schema` and tier with `option_defaults`, or bake tier flags into the provider's `args` (tmux launches) / `acp_args` (ACP launches) — on `v1.5.1` `args_append` never reaches a custom provider's launch, ACP or tmux (reproduced; `references/gotchas.md` #6). On other builds verify with the launched command before trusting `args_append` | same: one preset per tier in use |

**Declare before you reference.** A provider an agent names must be in the
city's provider catalog, and a built-in isn't there until the city declares it.
Otherwise gc fails with `provider catalog is missing referenced providers` and
prints the block to add (`[providers.<name>] base = "builtin:<name>"`; check the
name against the Step 0 catalog first, because a placeholder isn't a built-in).
Presets name their built-in in `base`, so on the preset route only the presets
need declaring; the bare built-in needs its own block only when an agent points
at it directly, as in the first example below. When a city already declares
the provider (most scaffolded cities declare `[providers.codex]` in
`city.toml`), edit that block in place — appending a second `[providers.<name>]`
table is a TOML duplicate-key error (`Key 'providers.<name>' has already been
defined`) that blocks every config-reading command and looks like a tiering
failure when it is only an edit mistake.

Schema-bearing provider, tier on the agent (current pack layout; each file is
one agent):

```toml
# city.toml: declare the built-in once
[providers.<provider>]
base = "builtin:<provider>"   # a provider whose schema declares these keys (Step 0)

# ---- agents/mayor/agent.toml ----
# --- Intelligence requirement: high (planning, architecture, judgment) ---
provider = "<provider>"
option_defaults = { model = "<HIGH_MODEL>", effort = "<HIGH_EFFORT>" }

# ---- agents/implementer/agent.toml ----
# --- Intelligence requirement: med (scoped implementation work) ---
provider = "<provider>"
option_defaults = { model = "<MED_MODEL>", effort = "<MED_EFFORT>" }

# ---- agents/notifier/agent.toml ----
# --- Intelligence requirement: trivial (fixed-template status relay) ---
provider = "<provider>"
option_defaults = { model = "<TRIVIAL_MODEL>", effort = "<TRIVIAL_EFFORT>" }
```

On a legacy city that still loads (older builds, and `v1.5.1` cities with no
root `pack.toml` — a `pack.toml` makes `v1.5.1` reject `[[agent]]` outright,
Step 0) the same keys go in `[[agent]]` tables in
city.toml, with `name = "mayor"` and so on.

No schema (built-in without the key, or custom), tier on a provider preset:

```toml
# city.toml: one preset per tier in use; args_append lives on providers, never on agents.
[providers.<provider>-high]
base = "builtin:<provider>"   # a built-in with no option schema (e.g. omp); base = "" for a custom CLI
args_append = ["<MODEL_FLAG>", "<HIGH_MODEL>", "<EFFORT_FLAG>", "<HIGH_EFFORT>"]

[providers.<provider>-med]
base = "builtin:<provider>"
args_append = ["<MODEL_FLAG>", "<MED_MODEL>", "<EFFORT_FLAG>", "<MED_EFFORT>"]

# ---- agents/mayor/agent.toml ----
# --- Intelligence requirement: high (planning, architecture, judgment) ---
provider = "<provider>-high"

# ---- agents/implementer/agent.toml ----
# --- Intelligence requirement: med (scoped implementation work) ---
provider = "<provider>-med"
```

`<MODEL_FLAG>` and `<EFFORT_FLAG>` are the CLI's own flags from Step 1 (for
`omp`: `--model` and `--thinking`). Add `-low` / `-trivial` presets the same way
when those tiers are in use. This preset route is for built-ins that declare no
schema; a custom CLI (above) needs its tier flags somewhere `v1.5.1` actually
launches with (`args` / `acp_args` / a declared `options_schema`).

Notes:

- **Annotate.** Gas City has no intelligence field, so put a comment above each
  tiered agent (`# --- Intelligence requirement: <tier> (<why>) ---`). It is the
  only record of why the agent got that config.
- **Precedence.** Schema default, then provider `option_defaults`, then agent
  `option_defaults`; later wins, and a patch's `option_defaults` merge into the
  agent's. An agent's `args` **replace** the provider's args (dropping, say, an
  ACP provider's `acp` argument), so add flags with provider `args_append`, not
  agent `args`. That replacement also takes the provider's `args_append` with
  it — gc folds `args_append` into the provider's `Args` at resolve time, so an
  agent that sets `args` for any reason silently loses a tier carried that way
  (verified on `v1.5.1`; `references/gotchas.md` #5). On `v1.5.1` a custom
  provider (`base = ""`) loses `args_append` even without agent `args`: it never
  reaches that provider's tmux pane or ACP launch (`references/gotchas.md` #6).
  `args_append` is not an
  agent field at all: in `agent.toml` it is dropped with **no** warning (and
  `gc config show` will not mention it), while on a `[[patches.agent]]` it at
  least prints `unknown field "patches.agent.args_append"`.
- **Unset isn't low.** A built-in may default to its *highest* effort (the
  `claude` built-in ships `effort = max`), so a lower tier that sets only a
  model still runs hot. Set effort explicitly for every tier you use; defaults
  are listed in `references/provider-option-schemas.md`.
- **Presets add agents.** gc injects an implicit agent for every provider in the
  city's catalog (its `[providers.*]` blocks), at city level and again in each
  rig, and each one is an active `gc sling` target. Three agents plus three
  provider blocks showed six in `gc agent list`. So the `args_append` route,
  which forces a preset per tier, leaves visible extras: say so at read-back,
  and prefer `option_defaults` on the agent where the provider declares the key.
  An explicit agent named like a provider replaces its implicit one, but that
  trades a phantom for a real agent definition, so offer it only if the user
  wants it (`references/gotchas.md` #12).
- **No metadata-only presets.** Don't create `x-high` / `x-med` / `x-low` /
  `x-trivial` providers just to label a tier when per-agent `option_defaults`
  would carry it. A preset per tier is legitimate where the carrier forces it
  (`args_append`), or where many agents share a tier and one preset beats
  repeating the same `option_defaults` on each. A custom CLI that only ever runs
  one tier needs no suffixed block (`references/acp-providers.md`).
- **Not carriers.** `[agent_defaults]` sets the default provider and upstream
  city-wide, but its `model` is parsed and not applied at runtime — `v1.5.1`
  accepts it with no warning at all, which makes it the easiest one to believe
  in. A top-level `model =` on an agent isn't a carrier either: on a legacy
  `[[agent]]` block `gc config show` warns `unknown field "agent.model"` (only
  reachable where that layout still loads: older builds, and `v1.5.1` cities
  with no root `pack.toml`), and in `agent.toml` neither build warns. `gc doctor` stays green either way. Model
  and effort go in `option_defaults` (or, for built-in-derived providers, as
  flags via provider `args_append`).
- **Upstream** (`upstream = "<name>"` plus `[upstreams.<name>]`) selects who
  serves the model: base URL and credentials, not model or effort. Use it as a
  tier carrier only if the user's tiers differ by serving endpoint.
- **Transport** (`session = "acp"`) is orthogonal to tiering. It controls how gc
  talks to the agent, not what runs. Set it once per agent.
- **Imported-pack agents:** scope decides which patch form works, and whether
  the agent is in the merged config at all; a target that doesn't resolve
  breaks every `gc` command. Load `references/pack-agent-tiering.md` before
  writing any `patches.*` or `rigs.overrides` block.
- Every tier annotation must be a string the user gave you, or a placeholder.
  Never invent a model, effort or flag value.

### Step 3 — Read back and verify

1. Read the mapping back as a table and get it confirmed, especially tiers you
   proposed. Flag any role you couldn't tier confidently instead of guessing.
   If you declared presets, say that each adds an extra agent (Step 2, "Presets
   add agents").

   | Role | Tier | Provider / preset | Model | Effort | Carrier | Tier: stated or proposed |
   |---|---|---|---|---|---|---|

2. `gc doctor`: compare with the Step 0 baseline and read every line, not just
   `expanded-config-load`. That one proves the config **loads**, not that your
   keys were **consumed**: gc tolerates unknown sections and keys. Prefer
   targeted runs (`gc doctor --check expanded-config-load --check
   provider-catalog`) on a large live city: a full sweep can take minutes and
   time out on advisory checks (`mcp-config`, `order-firing-current`) that
   say nothing about tiers. (`gc doctor
   --check` names use hyphens — `expanded-config-load`; the underscore form is
   rejected with a did-you-mean, gotchas #11.) A red
   `v2-agent-format` means legacy `[[agent]]` tables: on an older build that is
   a layout matter only, but on `v1.5.1` it comes with a red
   `expanded-config-load` too and nothing loads at all
   (`references/gotchas.md` #13).
3. `gc config show` is the check that tells you whether keys were consumed. It
   renders resolved providers (including a provider's `args_append` text) and
   prints `warning: unknown field "<path>"` for sections and keys gc doesn't
   recognise (seen for a bogus `[profiles.*]` section on `v1.5.1`, and for an
   agent's `model` on the older build), which `gc doctor` tolerates — but
   rendering `args_append` back is not proof it reaches a launch
   (`references/gotchas.md` #5, #6), and a key it drops silently (`agent.toml`
   `args_append`, top-level `model =`) never appears at all. Where the build
   has it, `gc config explain --provider
   <name>` shows one provider (provider level only; read an agent's own
   `option_defaults` from its file). `--agent` matches the agent's **local**
   name: `dog`, `ce-work` and `mayor` resolve, while the qualified forms
   `bd.dog`, `compound-engineering.ce-work` and `tiers/compound-engineering.ce-work`
   fail with `no agents match filters` (verified on `v1.5.1`), so filter by the
   name `gc config show` prints, not the name `gc agent list` prints. Bare
   `gc config explain` lists agents but, on `v1.5.1`, omits a pack-layout
   agent's `option_defaults` (built-in and custom-schema providers alike) even
   when they are loaded; `--agent <name>` does not restore them, its agent view
   stops at `name`/`provider` and omits the agent's `args` too, and
   patch-applied `option_defaults` likewise show under `gc config show` but not
   under `explain`. The provider view does render chain-contributed
   `option_defaults.*` keys, but it renders `args` as a bare count
   (`args = [1]`), so it proves presence, not content. So `gc config show` stays
   the reliable view for tier keys. `gc config show --provenance` names the
   source file per element, but it is coarser than it looks: in a pack city it
   attributes a pack agent to `pack.toml` even when a `[[patches.agent]]` block
   in `city.toml` sets its provider (verified live 2026-12-09), so use it to
   locate top-level elements, not to prove a patch applied. (re-verified 2026-12-09)
   One limit worth knowing: `gc config show` does **not** check an agent's
   `option_defaults` keys against the provider's schema. An unsupported key is
   printed back verbatim, `gc doctor` stays green, and the agent then fails to
   launch at all (`references/gotchas.md` #1) — so a clean read-back here is not
   proof the tier is valid.
4. `gc agent list` shows which agents exist. `gc start --dry-run` previews
   what would start, but treat it as a capacity hint, not a tier check: it
   only previews agents that would actually start (named `min_active_sessions`
   sessions, plus any already running) — a tiered agent with the default
   `min_active_sessions = 0` and no running session does not appear at all,
   however valid its config is. Its output is further gated, in order, by the
   hard dependency probe (`tmux`, `jq`, `git`, `dolt`, `bd`, `flock`,
   `timeout/gtimeout/python3`, `pgrep`, `lsof` — the exact list is build- and
   host-specific; with an empty PATH the run aborts with `gc start: missing
   required dependencies:` then `gc-fatal: gc start failed`, before any
   preview) and by bead-store startup (this gate is intermittent: a 2026-12-09
   live-city dry run aborted in the provider-owned bead store on a host schema
   skew, `bd` v74 refusing shared database v66, before listing anything, while
   `gc agent list` and `gc config show` worked normally, and the same command
   later that day completed with exit 0 once the store was healthy). Either gate can mask the
   preview, so check `gc agent list` (which works without either) first.
   Expect extras (one implicit agent per provider, plus per rig), so confirm
   that your tiered agents are present and on the intended provider rather
   than expecting an exact count. A city
   that doesn't import the `core` / `bd` packs also prints
   `warning: this city does not import required builtin pack(s)` first; the
   imports and the runtime belong to `gascity-install`.
5. For agents on a custom ACP provider, confirm the transport itself came up
   healthy. Do **not** use `gc session attach` to verify an ACP session: on
   `v1.5.1` attaching to one is refused (`agent "<a>" uses ACP transport (no
   terminal to attach to)`) — that refusal is the transport working, not a
   failure. Confirm instead that the session was created over ACP: the
   session's create event in `.gc/events.jsonl` carries `"transport": "acp"`
   together with the tier's provider name, and the session bead records the
   launched `command` — so the tier flags are visible there as well as in the
   process itself (item 6) — and `gc session new <agent> --no-attach`
   reports the new session without error. The refusal only happens once the
   lookup resolves to a real session: pass the **session id** (from `gc session
   list`), not the template name, to `gc session peek` / `gc session attach` —
   a template name fails earlier with `session not found: "<template>"` and
   never reaches the ACP check.
   (`references/acp-providers.md`, step 5.)
   For a tmux (repl) session the mirror check is positive, not a refusal:
   confirm the session reaches `active`, then read its launched process
   (item 6) and its pane (`gc session peek <session-id>`). Exist-check the
   provider `command`/`path_check` first (Step 0 item 7) so a missing shim
   is not misread as a transport failure, and re-check `gc status` against
   `gc session list`: on `v1.5.1` a degraded `gc status` (`unknown (partial
   status)`, snapshot timeouts, a named-session lookup error, `0 running`)
   coexists with a healthy `gc session list` showing the agent active, so
   treat the disagreement as degraded status, not as stopped agents
   (`references/gotchas.md` #14) — and if `gc status` reports a
   supervisor binary mismatch, the supervisor was started from a
   different `gc` binary than the one you invoked, which is an
   install/ops split (Step 0 item 6), not a tiering result. To actually
   start work: `gc sling <target>
   <bead>` only routes (`gc.routed_to`); with no running session its poke
   fails (`connecting to supervisor: ... no such file or directory`).
   `gc start` registers the city and needs a live supervisor — on a host
   with no per-user systemd it reports `gc supervisor install: per-user
   systemd instance is not available ... run the supervisor detached` and
   can still fail `supervisor did not become ready`; bring the supervisor
   up detached (`gc supervisor start`) and re-run `gc start` until it
   prints `City started under supervisor`. Then `gc session wake <id>`
   (a guessed template name may collide with an existing session alias —
   wake by session id), and only then deliver input: `gc session nudge` /
   `gc session submit` can report delivery while the pane stays at its
   prompt (pre-existing input, process snapshot degraded), so confirm by
   `gc session peek <session-id>` / the pane capture that the text arrived
   before assuming the agent is working (`references/gotchas.md` #14).
6. Nothing above launches a session, so the only proof that a tier flag reaches
   the CLI is the launched process itself. Look at its arguments once (for
   example `ps -eo args | grep <cli>`) before calling a tier done. If a tier
   seems to have no effect, check that command line first, then read
   `references/gotchas.md`; version- and path-gated flags are common.

## References

Load on demand:

1. `references/provider-option-schemas.md` — which built-in providers declare
   `model` / `effort` / `permission_mode`, accepted values, emitted flags,
   defaults, how three builds differ, and how to read `profiles.go` by hand when
   the script isn't available. **Load in Step 0, and again in Step 2 whenever a
   tier touches effort or a built-in provider you haven't verified.**
2. `references/tier-heuristics.md` — proposing tiers when the user hasn't stated
   them: the heuristic for all four tiers, the worked `bmad` example, and the
   orchestrator + worker split. **Load in Step 1 when proposing tiers.**
3. `references/pack-agent-tiering.md` — tiering imported-pack agents: the
   rig-vs-city scope trap, the patch forms that work, and import-before-patch.
   **Load before writing any `patches.*` or `rigs.overrides` block.**
4. `references/acp-providers.md` — wiring in a CLI that isn't a built-in preset
   over ACP (worked with `jcode`), and tiering agents that run over ACP.
   **Load whenever the CLI isn't in the built-in catalog, or the user mentions
   ACP, `supports_acp`, `session = "acp"` or `acp_args`.**
5. `references/gotchas.md` — empirical and source-verified traps, each with its
   error signature and the build it applies to, with a symptom index at the top.
   **Load before writing `option_defaults` on a provider you haven't verified,
   when a config fails to load, when `gc agent list` shows agents you didn't
   write, and when a tier seems to have no effect.**
