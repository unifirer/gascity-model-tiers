# Gotchas — error signatures, and the build each applies to

Reference for `SKILL.md` Step 3. Load before writing `option_defaults` on a
provider you haven't verified, before declaring presets, when a config fails to
load, when `gc agent list` shows agents you didn't write, when a tier seems to
have no effect, and before trusting a green `gc doctor`.

Evidence is labelled:

- **reproduced** — observed by running `gc` on `gc version` = `dev` (build
  `2068171b4ad2-dirty`, module `github.com/gastownhall/gascity
  v0.0.0-20260911164125-2068171b4ad2+dirty`, go1.26.6) on 2026-09-16;
- **reproduced (v1.5.1)** — observed by running the release `gc` 1.5.1 binary
  (Linux, in Docker) in a December 2026 re-test;
- **reproduced (v1.5.1, 4f698fe2a7ee)** — the release tag's build, re-checked
  2026-12-08 against a scratch city in Docker (`gc version` = `1.5.1`, commit
  stamped `4f698fe2a7ee`); this pass re-confirmed
  the signatures in #1, #4–#6, #10–#13 and the open-value half of #3, and
  corrected the per-agent half of #1. A further 2026-12-08 pass on the same
  build (fake CLIs on PATH so sessions actually launch) widened #6: on
  `v1.5.1` `args_append` never reaches a **custom** provider's launch at all,
  ACP or tmux, with or without `acp_args`;
- **source** — read from the gascity source at `2068171b4ad2` and at `main`
  `3d1b92f9f555` (2026-12-01); the December re-test also read v1.5.1 and says so
  where it matters.
- **reproduced (v1.5.1, round-1 re-test 2026-12-09)** — the same binary
  (`4f698fe2a7ee`) in scratch cities under WSL: exact `gc config show` error
  prefixes, the `gc config explain` omissions (#4), and `gc doctor --check`
  name matching (#11). A later same-day pass in an **initialized** scratch city
  (not a copied one, whose bead store will not bootstrap) then completed the
  launch probes: a fake `claude` CLI received the tier flags, a bogus agent key
  failed fatally at launch (#1), a custom provider's `args_append` reached
  neither launch while declared `options_schema` flags did reach ACP (#5, #6),
  and the ACP create event carried `"transport": "acp"`.

Record your own `gc version --long` (version, full commit and build date in
one line; `gc version --json` emits the same fields as JSON) before
generalising anything here — prefer those over `go version -m`, which needs
a Go toolchain many `gc` hosts do not have and is only a fallback for a
binary that prints a bare `dev`. Builds don't change in lockstep
(`references/provider-option-schemas.md`, "Differences between builds").

## Symptom index

| You see | Go to |
|---|---|
| `provider cache build failed: ... option_defaults key "effort" is not in the options schema` | #1, #2 |
| `resolving provider launch command: unknown option: <key>` or `... invalid value for <key>: <v>` at session start, with `gc doctor` and `gc config show` both green | #1 |
| `option_defaults key "model": value "<v>" is not a valid choice` | #3 |
| `warning: unknown field "..."` in `gc config show`, or a key you set that does nothing | #4 |
| a tier has no effect | #5, #6, #9, then the launched command |
| `HTTP 400` from the model, or a provider config file that isn't where a doc says | #7 |
| `provider catalog is missing referenced providers` | #11 |
| `gc agent list` shows agents you didn't write | #12 |
| `✗ v2-agent-format`, `this command requires a city directory with pack.toml`, or `PackV1 config surfaces are no longer supported` (every `gc` command fails) | #13 |
| `applying patches: ... not found in merged config`, and every `gc` command fails | #10 |
| `unsupported pre-1.0 rig.path`, `rig patch: name is required`, `use only one of dir or rig`, `overrides[N]: agent "<x>" not found in pack` — each aborts config load (`gc doctor` reports the red line) | `references/pack-agent-tiering.md` §3 |
| `scope ownership journal path drift for "city"` (persists from the other distro even with `GC_CITY` aligned), `is locked but not cached ... run "gc import install"` (then `env: can't execute 'bash'` / a `/mnt/host/.../C:/...` git-interop clone failure), `No running sessions ... poke failed: connecting to supervisor`, `supervisor did not become ready`, supervisor binary mismatch in `gc status`, a `--city` path with `!!!` rewritten to strip it, `session alias already exists`, `unknown (partial status)` with `0 running` while `gc session list` shows the agent `active`, a delivered nudge/submit that never reaches the pane, or a provider `command`/`path_check` that doctor never flags | #14 |

---

## 1. Provider-level `option_defaults` is rejected for providers with no option schema

*Reproduced on `2068171b4ad2` and again on `v1.5.1`; messages confirmed in source at both commits.*

For a schema-less provider (`2068171b4ad2` and `v1.5.1`: `kiro`, `copilot`,
`amp`, `zcode`, `auggie`, `omp`; main: the same minus `copilot`, which now
declares `ask_user`), *any* provider-level `option_defaults` key is rejected:

```
gc config show: /path/city.toml: provider cache build failed: provider "<name>" option_defaults: option_defaults key "effort" is not in the options schema
```

(Exact prefix re-verified 2026-12-09; the `gc doctor` line for the same
failure reads `provider cache build failed: provider "omp" option_defaults: ...`.)

This is **expected, not a bug**. See `references/provider-option-schemas.md` and
carry the tier with `args_append` instead. (On `copilot` at main only
`model` / `effort` keys are rejected, since it declares `ask_user`.)

The same message is not specific to schema-less providers: a **schema-bearing**
provider rejects a key it doesn't declare, identically. Reproduced on `v1.5.1`
with `[providers.claude] option_defaults = { thinking = "high" }`:

```
provider cache build failed: provider "claude" option_defaults:
option_defaults key "thinking" is not in the options schema
```

So the check is per key, not per provider kind — a key is legal only where that
provider's schema declares it.

Two follow-ons:

- A per-**agent** `option_defaults` (or one carried by `[[patches.agent]]`) with
  the same unsupported key does **not** fail config load — but on `v1.5.1` it
  does not warn either: `gc config show` prints the key back as if it were
  valid, `gc doctor` stays green, and the failure lands at **launch**, fatally:

  ```
  gc session new: resolving provider launch command: unknown option: thinking
  ```

  *Reproduced (v1.5.1, build `4f698fe2a7ee`) with `thinking = "high"` on a
  pack-layout `agents/odd/agent.toml` and again via `[[patches.agent]]` on an
  imported pack agent: identical error, no warning anywhere before it, and no
  session created.* A **value** the schema doesn't accept fails at the same
  point, in the same shape — reproduced on a custom provider that declares
  `options_schema`:

  ```
  gc session new: resolving provider launch command: invalid value for effort: bogus
  ```

  Consequences for Step 3: a typo'd agent option key is not a silently-lost pin
  you can shrug at — it makes the agent **unlaunchable**, and nothing before the
  launch reports it. `gc config show` showing your key back is not evidence it
  is valid, and `gc doctor` will not catch it. Check the key against the
  provider's schema, and confirm in the launched command.
- **Wording caveat.** A `WARNING: agent "<a>": … is not in the "<p>" provider
  schema; flag omitted` line was *not* reproduced on `v1.5.1` build
  `4f698fe2a7ee` in either the `agent.toml` or the `[[patches.agent]]` path — the
  observed behaviour was the fatal error above, not a warning with the flag
  dropped. Treat the warning text as unverified on that build. The older build's
  source has no such warning, so there the pin is silently lost. Either way,
  confirm it in the launched command.

## 2. A derived preset inherits its parent's schema; the omp rejections were gotcha 1

*Source.*

An earlier set of four variants was rejected identically:

```text
[providers.omp]         base = "builtin:omp"   option_defaults = { effort = "<EFFORT>" }
[providers.omp-high-b]  base = "builtin:omp"   options_schema_merge = "by_key"
                                               option_defaults = { effort = "<EFFORT>" }
[providers.omp-high-c]  base = "builtin:omp"   option_defaults = { effort = "<EFFORT>" }
[providers.omp-high]    base = "builtin:omp"   option_defaults = { model = "<MODEL>" }
```

All four wrap `omp`, which declares no schema, so every key fails for the reason
in #1. That is not evidence that derived presets fail to inherit a schema: a
preset over a provider that *does* declare one inherits it (the upstream guide's
`claude-fast` example does exactly this). `options_schema_merge` (`replace` by
default, or `by_key`) only controls how a layer's own `options_schema` entries
combine with its parent's, so it could not change the outcome when the parent
has none.

Practical rule: test `option_defaults` for a provider in a **scratch city**
first. A full city config can mask schema errors behind other load failures, so
you can come away believing a key is valid when it is being rejected.

## 3. Open vs closed option values depend on the build

*Source; v1.5.1 re-checked.*

On build `2068171b4ad2`, `model` and `effort` are *closed*: a provider-level
`option_defaults` value must be a declared choice, or load fails:

```
option_defaults key "model": value "<v>" is not a valid choice
```

So a model id the catalog doesn't list can only travel by `args_append` (or a
custom `options_schema`). On `main` and on v1.5.1 they are *open*: any value is
passed to the CLI. Either way, a value the CLI itself rejects only fails at launch, so check
the launched command, not just `gc doctor`.

## 4. `gc doctor` tolerates unknown sections and keys — a green pass is not proof

*Reproduced; reproduced (v1.5.1); source.*

`gc doctor` reported `✓ expanded-config-load` for a config containing a bogus
top-level section, and for a `[profiles.*]` section carrying both an invalid
option value and a nonsense option key.

Consequences:

- A clean `gc doctor` proves the config **loads**, not that your keys were
  **consumed**.
- `gc config show` is the command that notices. On v1.5.1 it printed
  `warning: unknown field "profiles.foo" (did you mean "fix"?)` for a config
  that `gc doctor` passed; the older build also printed
  `warning: unknown field "agent.model"` for a legacy `[[agent]]` block
  (`v1.5.1` loads that layout only in a city with no root `pack.toml`, #13;
  with one it rejects the block outright). Read its warnings, and confirm
  resolved values there.
- `gc` did **not** validate `option_defaults` inside that profile section, so
  "it loaded" is not evidence a surface exists.

**There is no `[profiles.*]` config section.** `internal/worker/builtin/profiles.go`
is the built-in **worker provider catalog** (it also declares `ProfileIdentity`:
`Profile`, `ProviderFamily`, `TransportClass`, …). No config struct at either
commit has a `profiles` TOML key, so a `[profiles.*]` section in city.toml does
nothing: `gc doctor` passes it and `gc config show` warns about it.

**Non-carriers.** A top-level `model =` on an agent is not a carrier. On a
legacy `[[agent]]` block `gc config show` warns `unknown field "agent.model"`
— reachable where that layout still loads (older builds, and `v1.5.1` cities
with no root `pack.toml`, #13). In `agent.toml` the older build's test saw no
warning, and `v1.5.1` is the same — verified, a `model =` there loads silently
and is not applied. The same silence applies to `args_append` in
`agent.toml` (dropped, no warning, absent from `gc config show`), while on
`[[patches.agent]]` it at least prints `unknown field "patches.agent.args_append"`
(re-verified 2026-12-09). `gc config explain --agent <name>` is no help
here: its agent view stops at `name`/`provider` and omits the agent's `args`
and `option_defaults` too (see `SKILL.md` Step 3). `[agent_defaults] model` is parsed but not applied at
runtime (source comment, both commits); `v1.5.1` accepts it with no warning at
all, which makes it the easiest of these to believe in. Set the model with
`option_defaults.model` or a `--model` flag via `args_append` (on a
built-in-derived preset only — a custom provider needs `options_schema` or
flags baked into `args`/`acp_args`, #6).

`gc config show --provenance` is coarser than it looks: in a pack city it
attributes a pack agent to `pack.toml` even when a `[[patches.agent]]` block in
`city.toml` is what sets its provider (verified on the live skill city
2026-12-09), so provenance does not prove a patch applied.

Because unknown sections and keys pass `gc doctor`, **never use "the
config still loaded" as evidence that a config key is real**. Check
`gc config show` output (warnings included), the source, or the docs.

## 5. `args_append` is provider-level only; an agent's `args` replace the provider's

*Reproduced (provider-level use); source (the rest).*

`args_append` appends arbitrary CLI flags to a **built-in-derived** provider's
launch, and is the correct carrier there for any provider whose own CLI can
express the difference. Verified working on `v1.5.1` in a tmux pane launch
(these are `omp`'s own flags; yours come from the CLI):

```toml
[providers.omp-high]
base = "builtin:omp"
args_append = ["--model", "<HIGH_MODEL>", "--thinking", "<HIGH_EFFORT>"]
```

`gc config show` renders `args_append` back on the resolved provider, so this is
easy to verify **as config** — rendering is not proof of launch reach (#6).
Prefer `option_defaults` when the provider declares the key (it
is the documented surface) and fall back to `args_append` when it does not.

Placement: `args_append` exists on `[providers.*]` and `[[patches.providers]]`,
not on `[[agent]]`, `agent.toml`, `[[patches.agent]]` or `[[rigs.overrides]]`. An
agent's `args` **replace** the provider's args entirely, so
`args = ["--model", "…"]` on an agent also drops anything the provider needed
(an ACP provider's `acp`, say).

**The replacement also swallows `args_append`.** gc folds a provider's
`args_append` into its `Args` while resolving the chain, so an agent that sets
`args` at all — even for something unrelated — replaces the combined list and
the appended tier flags disappear with no warning. Reproduced (v1.5.1) on a
`claude` provider with `args_append = ["--appended-arg"]`: an agent with no
`args` launched as `--appended-arg --dangerously-skip-permissions --effort
max …`, the same provider's agent with `args = ["--agent-arg"]` launched as
`--agent-arg --dangerously-skip-permissions --effort max …`. (The `max` is the
claude built-in's own default effort in both launches; the appended arg is
the only difference.) If a tier carried
by `args_append` has no effect, check whether the agent sets `args` before
re-checking the flags.

## 6. `args_append` drops: always for custom providers on `v1.5.1`, and from ACP launches when `acp_args` is set

*Reproduced (v1.5.1, fake CLIs on PATH so sessions launch); source.*

**Custom providers (`base = ""`) lose `args_append` entirely on `v1.5.1`.**
Reproduced 2026-12-08 with a fake `jcode` CLI logging its argv: a custom
provider with `args_append = ["--model", "<MARKER>"]` launched as bare
`jcode acp` both over ACP (`session = "acp"`) and in a tmux pane (no marker in
the pane command), with or without `supports_acp = true`, while `gc config
show` cheerfully rendered the `args_append` back. Same city, same build: a
declared `options_schema` choice **did** reach the ACP launch
(`jcode acp --effort high`), tier flags baked into `acp_args` **did** reach it,
and a built-in-derived preset's `args_append` (#5) **did** reach its tmux pane.
So on this build the carrier split is by provider kind, not launch kind:
built-in-derived presets honour `args_append`; custom providers do not — carry
a custom CLI's tier in its `args` (tmux), its `acp_args` (ACP), or a declared
`options_schema` plus `option_defaults`. Verify on your build with the launched
command; do not trust the `gc config show` rendering.

**And when any layer sets `acp_args`, the ACP launch uses it alone** (plus
schema-managed options such as a curated model); `args` and `args_append` reach
only the non-ACP launch. **The drop is silent on `v1.5.1`** — reproduced with
`acp_args = ["--acp-mode"]` and `args_append = ["--appended-arg"]`, where the
launched ACP process received `--acp-mode` and no `--appended-arg`, and
`gc config show` printed no warning. No dropped-args warning exists in
`internal/config/provider.go` at `v1.5.1` or at `main` `3d1b92f9f555`
(`ACPCommandString` simply never reads `ArgsAppend`), so do not wait for one;
verify with the launched command line instead. Built-ins that set `acp_args`:
`kimi`, `kiro`, `opencode`, `mimocode`, `cerebras`, `groq`. For tiering these
over ACP see `references/acp-providers.md` ("Built-in providers that run over
ACP").

## 7. Provider-side model config: check the path and the mechanism

*Reproduced on one deployment.*

Do not assume a provider's model config lives where a skill or doc says.
Observed on one WSL host with a Windows-side `omp`:

- the `~/.omp/agent/models.yml` a doc pointed at **did not exist**; `~/.omp` was
  absent from the WSL filesystem;
- `omp` reported its own config path as a **Windows** path,
  `C:\Users\<user>\.omp\agent`, containing **`config.yml`** (plus `models.db`),
  not `models.yml`;
- the working mechanism was the CLI, not a hand-edited file:
  `omp config set enabledModels '<json>'` and `omp config set modelRoles '<json>'`,
  verified with the matching `omp config get`.

The portable lessons: ask the provider where its config lives, prefer its own
CLI to hand-editing, and read the value back after writing it.

Two further traps in the same area:

- **Model ids must match the serving proxy exactly, character for character.**
  One deployment's proxy exposed an id containing a space while the provider
  config listed a different, plausible-looking id. The listed id returned
  **HTTP 400**, and because it was also the `default` role, every unpinned call
  failed. Confirm the id against the proxy's `GET /v1/models` *and* a real
  one-token completion before writing it into config.
- No credentials belong in git. If you find keys in a tracked provider config
  dump, treat it as a security incident rather than a config task.

## 8. Don't infer a provider's schema or patch sections from binary strings

*Reproduced; source.*

`strings <gc-binary> | grep effort` returns hits, because `claude`, `codex`,
`grok` and `antigravity` declare effort options. A hit tells you nothing about
the provider you are actually configuring. Read
`internal/worker/builtin/profiles.go` instead, with the helper script or by hand
(`references/provider-option-schemas.md`, "Reading `profiles.go` by hand").
Advice to "probe the binary strings for the real key name" is actively
misleading for this task.

The same applies to patch sections: a list scraped from `strings` included
noise (`patches.go` is a source filename; `patches.totalgc` is a Go runtime
string). The real sections, from the `Patches` struct at both commits, are
`patches.agent`, `patches.named_session`, `patches.rigs`, `patches.providers` and
`patches.github_pr_monitor`.

## 9. Version-gated flags exist

*Source.*

A provider can declare an option whose flag is silently ignored on some launch
paths or versions. The clearest example is `antigravity`: its `effort` option is
deliberately excluded from `OptionDefaults` because older `agy` builds silently
ignore `--effort` (and `--model`) on `--prompt-interactive`. So:

- a declared option is not a promise the flag works everywhere;
- when a tier appears to have no effect, check for a version- or path-gated flag
  before re-checking your syntax;
- always record `gc version --long` alongside any claim.

## 10. Verify a patch target before committing it

*Reproduced.*

A `patches.agent` entry naming an agent that does not resolve in the merged
config does not merely drop the patch. It **aborts config load for every `gc`
subcommand**:

```
applying patches: patches.agent[0]: agent "<name>" not found in merged config
```

Add patches one at a time and re-run `gc doctor`, rather than adding a block of
ten and discovering the failure with the whole city down. See
`references/pack-agent-tiering.md`; a rig-scoped agent targeted without `rig` is
the usual cause.

## 11. A built-in must be declared before an agent can name it

*Reproduced (v1.5.1).*

An agent whose `provider` is a built-in that the city never declared is
rejected:

```
provider catalog is missing referenced providers:
- agent "<agent>": provider "<name>": add [providers.<name>] base = "builtin:<name>"
```

(Exact `gc config show` prefix re-verified 2026-12-09:
`gc config show: provider catalog is missing referenced providers:`.)

The message prints the block to add. Check `<name>` against the built-in
catalog (`references/provider-option-schemas.md`) before pasting it. A preset
names its parent in `base`, so agents that point only at presets reference
providers that are declared already; only an agent naming the bare built-in
needs the block.

Three details worth knowing, all reproduced (v1.5.1):

- **`workspace.provider` counts as a reference too.** If `[workspace]
  provider` names an undeclared preset (say `"claude-high"`), load fails with
  `- workspace.provider "claude-high": add [providers.claude-high] with
  command = ...` even when every agent points at declared providers.
  Declaring the workspace's provider is not optional just because every
  agent uses a preset.
- **The hint adapts to the name.** For a name that isn't a built-in the block
  it prints changes: `provider "claude-high": add [providers.claude-high] with
  command = ...`. A preset you forgot to declare reads like that, not like the
  `base = "builtin:..."` form.
- **There is a fix command.** The message ends with
  "Run `gc doctor --fix` to add missing builtin provider aliases." It only
  handles built-in aliases; it will not invent a preset. Check first whether
  the rc is one `gc doctor --fix` can fix: a missing import can make
  `expanded-config-load` red before the provider check runs, and the fix line
  may be the only evidence. Run the named check (`gc doctor --check
  expanded-config-load`) and `gc config show` to see the underlying error
  first; fixing the alias alone does not clear a load failure that sits in
  front of it. Snapshot the worktree before any `--fix` run: the flag also
  applies safe mechanical migrations (see `gc doctor --help`), so review
  `git status` / `git diff` afterwards in a pack city before keeping its
  rewrites. (`gc doctor --check` names use hyphens: the underscore form
  `expanded_config_load` is rejected with `--check: no registered check
  matches "expanded_config_load" (did you mean "expanded-config-load"?)` —
  re-verified 2026-12-09.)

## 12. Every provider in the catalog adds an implicit agent

*Reproduced (v1.5.1); source (`InjectImplicitAgents`).*

gc injects one agent named after each provider in the city's catalog (its
`[providers.*]` blocks), at city level and again in each rig. With three agents
and three `[providers.*]` blocks (`codex`, `omp`, `omp-trivial`), `gc agent list`
showed six: the three written agents plus an active implicit agent for each
provider. All of them are valid `gc sling` targets.

What it means for tiering:

- The `args_append` route forces one preset per tier, so a four-tier schema-less
  city gets four implicit agents (at city level and again in every rig), plus
  one for each bare built-in it declares. `option_defaults` on the agents needs no presets, so it
  adds only the declared built-in's own.
- `gc agent list` and `gc start --dry-run` therefore list more agents than you
  wrote. Check that your tiered agents are present and on the intended provider
  instead of expecting an exact count.
- Tell the user at read-back (SKILL.md, Step 3): the extras are visible and
  slingable.
- An explicit agent with the same name as a provider suppresses that provider's
  implicit one. Confirmed on `v1.5.1` with an `agents/claude/agent.toml` (and on
  the older build with the `[[agent]]` form, which `v1.5.1` rejects when a
  root `pack.toml` exists): the agent
  count did not rise, and that agent's own `option_defaults` were the ones
  resolved. That trades a phantom
  for a real agent definition you then maintain, so offer it only if the user
  wants that agent, not to tidy the list.

## 13. `[[agent]]` in city.toml is fatal on v1.5.1 only when a root `pack.toml` exists; `agents/<name>/agent.toml` needs a `pack.toml`

*Reproduced (v1.5.1); source. The `pack.toml` gate re-checked 2026-12-08.*

- **`[[agent]]` no longer loads on `v1.5.1` — in a city with a root `pack.toml`.**
  In that city it is not a layout warning that leaves the config usable — it
  aborts every `gc` subcommand:

  ```
  gc config show: PackV1 config surfaces are no longer supported:
    - /path/city.toml:9: unsupported PackV1 [[agent]] tables; move each agent to agents/<name>/agent.toml
  see https://docs.gascityhall.com/guides/shareable-packs for migration details
  ```

  `gc doctor` shows `✗ v2-agent-format — unsupported PackV1 [[agent]] tables
  found in city.toml` **and** `✗ expanded-config-load — expanded config load
  error: PackV1 config surfaces are no longer supported:`. So on this build,
  in a pack city, the tier config does *not* work: there is nothing to tier
  until the agents move to `agents/<name>/agent.toml`. The same `[[agent]]`
  city **without** a root `pack.toml` loads and tiers normally on `v1.5.1`
  (reproduced 2026-12-08: `expanded-config-load` green,
  `option_defaults` on the `[[agent]]` block consumed, only `v2-agent-format`
  red) — the `pack.toml` is the trigger, so check for one before calling a
  legacy city untierable. An earlier test on the dev build `2068171b4ad2`
  reported only the `v2-agent-format` warning with `expanded-config-load` green;
  that build was not re-checked for this revision, so treat it as the older
  build's behaviour and don't carry the expectation onto the release.
- `gc agent add --name <name>` is the supported scaffold for the current layout.
  It refuses in a city without a root `pack.toml`, and points at the migration:

  ```
  gc agent add: this command requires a city directory with pack.toml; run "gc doctor" or "gc doctor --fix" to migrate this city first
  ```

  A hand-made `agents/<name>/agent.toml` in such a city is never discovered —
  verified, `gc agent list` showed only the provider's implicit agent — so its
  keys never take effect.
- `gc agent add` writes `agents/<name>/prompt.template.md` and an
  `agents/<name>/agent.toml`. The file may stay empty or may be written with
  content depending on the flags (a `--suspended` add populates it); do not
  treat an empty or absent `agent.toml` as a scaffold failure. A folder
  with either file alone is still discovered, so an absent `agent.toml` is
  normal for hand-written agents.

## 14. Live-city bring-up traps on a Windows `gc.cmd` -> WSL host (v1.5.1)

*Reproduced (v1.5.1, build `4f698fe2a7ee`) 2026-12-10/11 on the live
`gascity-model-tiers` city through the Windows `gc.cmd` shim, across two
WSL distros (`docker-desktop` and `GasCity`). None of these are tiering
defects; each one masquerades as one until you run the ELF directly on
the host that executes `gc`. The distro is a variable: which mount
spelling is real, and which binaries exist, differs per distro (below).
The durable repairs (shims, cache refills, supervisor start) are install
state (`gascity-install`); what belongs here is recognizing the signatures
and not misreading them.*

- **Config loads, store commands drift.** Through `gc.cmd`, `gc agent
  list` / `gc config show` worked but every store-touching command failed
  with `classifying /mnt/j/audio/VAD/!!!skills/gascity-model-tiers for
  the bd shared-server opt-out: scope ownership journal path drift for
  "city"` (`gc bd show`, `gc sling ... --dry-run`, `gc session list`).
  The journal (`.gc/scope-ownership.json`) records `/mnt/host/...`.
  Recheck 2026-12-11: in `docker-desktop` both spellings resolve to the
  full city; in `GasCity` the city resolves only at `/mnt/j/...` and
  `/mnt/host/j/...` has no `city.toml`, so direct-ELF runs there with
  `GC_CITY` aligned to `/mnt/j/...` still drift. Running the ELF directly
  only helps in a distro where the journal spelling actually resolves;
  verify `city.toml` exists under that spelling in that distro first.
  See SKILL.md Step 0 item 6.
- **Locked-but-not-cached is circular until `bash` and `git` work.**
  `expanded-config-load` failed with `city import "compound-engineering":
  remote import ... is locked but not cached at
  /root/.gc/cache/repos/<hash>; run "gc import install"`, and the cache
  kept losing that entry between commands. `gc import install` itself
  then failed two ways in sequence: first the `git` on PATH inside
  `docker-desktop` was the Windows declick shim
  (`exec "C:/nvm4w/nodejs/node.exe" ...`), which resolves relative to the
  city directory and dies with
  `.../gascity-model-tiers/C:/nvm4w/nodejs/node.exe: No such file or directory: exit status 127`;
  after `git` was pointed at a real git, the clone died with
  `env: can't execute 'bash': No such file or directory` (this distro has
  busybox `sh` only). Only with both a working `git` and a `bash` on the
  `gc` host's PATH does `gc import install` refill the cache
  (`Installed 3 remote import(s) into /root/.gc/cache/repos`). The distro
  does ship real `/usr/bin/git`, `/usr/bin/jq`, `/usr/bin/tmux`; the
  breakage is PATH shadowing by Windows interop shims, so check
  `which git` / `which bd` on the `gc` host before trusting doctor's
  `git-binary` line (doctor reports the first PATH hit, working or not).
- **A stale Dolt proxy record wedges `bd` (and therefore sessions).**
  `gc session list` failed with `backend cleanup refused for unverifiable
  process pid ... recorded at .../.beads/dolt/proxy-child.pid: root
  identity mismatch ... stop the recorded process ... then quarantine the
  record manually by renaming ... to ...proxy-child.pid.stale-<unix-timestamp>`.
  The recorded pid did not exist on either side (dead proxy from a prior
  run), so quarantining the record as instructed unblocked `bd list`
  instantly. Do not kill a live pid named there without checking it first.
- **Sling routes, the supervisor wakes.** `gc sling mayor <bead>` reported
  `already routed to mayor — skipping (idempotent)` and, with `--nudge`,
  `No running sessions for "mayor"; poke failed: connecting to supervisor:
  dial unix /mnt/host/wslg/runtime-dir/gc/supervisor.sock: connect: no such
  file or directory`. Routing is not execution. `gc start` then printed
  `gc supervisor install: per-user systemd instance is not available
  (systemctl --user could not reach the user manager) ... run the supervisor
  detached` and `gc supervisor start: supervisor did not become ready`,
  keeping the registration. `gc supervisor start` detached brought it up
  (`Supervisor started (PID ...)`), a second `gc start` printed
  `City started under supervisor`, and `gc session wake <session-id>`
  moved the mayor `asleep -> active`. `gc session new mayor --no-attach`
  is not a substitute when the alias is taken:
  `session alias already exists: "mayor" conflicts with session name on
  gmt-wisp-<id>` — wake the existing session by id instead.
- **`gc status` degraded does not mean agents stopped.** `gc status`
  returned degraded/partial output (`unknown (partial status)`, snapshot
  timeouts, a mayor lookup error, `0 running`) while `gc session list`
  showed the mayor `active` with the correct tier flags in its launched
  command (`jcode.exe repl --provider-profile ember-gc-high -m ...`).
  Cross-check with `gc session list` before concluding anything stopped;
  this disagreement is tracked upstream (bead `gmt-8ps.2`).
- **Delivered input can still miss the pane.** `gc session nudge` and
  `gc session submit ... --intent interrupt_now` reported delivery
  (`Submitted to <id>`), and `gc mail send mayor ... --notify` was
  accepted, yet `gc session peek <id>` / the tmux pane capture stayed at
  the repl prompt with the text only partially echoed (`> bead`), while
  the supervisor logged `tmux state cache: process snapshot degraded ...
  fetching process snapshot: exit status 1`. Treat `peek`/pane capture as
  the delivery witness, not the submit exit code.
- **Doctor never existence-checks a custom provider command.** With
  `command = "/root/.local/bin/gc-jcode"`, `expanded-config-load` and
  `provider-catalog` passed and every agent resolved in both distros,
  yet the file was absent in `GasCity` (only a 72-byte `jcode` wrapper
  to `/mnt/c/.../jcode.exe`) while present in `docker-desktop` (856-byte
  shim); only a launch proves the shim exists. Exist-check
  `command`/`path_check` on the `gc` host (SKILL.md Step 0 item 7).
- **`!!!` stripped and supervisor binary mismatch.** A launcher that
  rewrites a `--city` argument can strip `!!!` (`.../!!!skills/...`
  becomes `.../skills/...`, `gc import status` then reports
  `not a city or pack directory` for the rewritten path), and
  `gc status` can warn that the running supervisor was started from a
  different `gc` binary than the launcher ELF (distro-local
  `1.5.1-v74fork` vs the go-bin ELF). Neither signature is a tiering
  defect; quote `!`-paths defensively and check which binary started
  the supervisor before trusting `gc status` (SKILL.md Step 0 item 6).
