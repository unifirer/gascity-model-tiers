# Tiering agents that come from an imported pack

Reference for `SKILL.md` Step 2. Load before writing any `patches.*` or
`rigs.overrides` block for pack agents, and whenever a patch fails with "not
found in merged config". For *which* tier each role should get, see
`references/tier-heuristics.md`.

## 1. First: where does the agent live?

Pack agents are not all city-scoped. Most are **rig-scoped** (`scope = "rig"` in
the agent's `agent.toml`), and a rig-scoped agent exists in the merged config
only when a **rig imports the pack**:

- A pack imported at city level (`[imports.<binding>]`) loads only its
  city-scoped and unscoped definitions.
- A pack imported by a rig (`[rigs.imports.<binding>]` under a `[[rigs]]` entry,
  or for every rig through `[defaults.rig.imports.<binding>]` in city.toml)
  loads its rig-scoped and unscoped definitions, stamped with that rig's name.

The corollary catches people out: a pack imported **only** through a rig leaves
no city-level copy of its unscoped agents. Reproduced on `v1.5.1` with one
unscoped `dog` and one rig-scoped `polecat` in a local pack imported by a single
rig — `gc agent list` showed `demo/mini.dog` and `demo/mini.polecat` and no bare
`mini.dog`, so `[[patches.agent]] name = "mini.dog"` with no `rig` failed with
"not found in merged config", and adding `rig = "demo"` resolved it. So the
question is not only "what scope is this agent?" but "which import brought it
in, and is it city-level or stamped into a rig?".

This is from the pack spec (`docs/reference/specs/pack-spec.md`), identical at
both commits checked. In the reference packs observed (`gascity-packs` at
`44b9db7168f6`), every `bmad` agent (10), all 28 `compound-engineering` agents
and all 14 `gascity/roles` agents declare `scope = "rig"`. `gc agent list` at city level showed only city-scoped agents
(`bd.dog`, `core.control-dispatcher`, `mayor` and the pool workers), none of the
pack's rig-scoped ones, which fits a city that imports those packs at city level.

**Check before patching:** does `gc agent list` (or `gc config show`) show the
agent, and under what name? A patch can only hit what is in the merged config.

## 2. Pick the patch form that matches the scope

Verified in the gascity source at both commits; the first three rows also appear
in the upstream docs. The first row was also reproduced on `v1.5.1`: a city that
imports the `bd` pack was patched with `name = "bd.dog"` and the resolved agent
came back carrying `[agent.option_defaults] effort = "low"`.

**Two names for the same agent, and the two views disagree** (reproduced on
`v1.5.1`). `gc config show` prints the **local** name — the agent renders as
`name = "dog"` (rig-scoped ones add `dir = "<rig>"`, still `name = "polecat"`).
`gc agent list` prints the **qualified** name — `bd.dog` for a city-scoped agent,
`<rig>/<binding>.<agent>` for a rig-scoped one (`demo2/gastown.polecat`). So a
patch addresses `bd.dog` while `gc config show` shows you `dog`; neither view is
wrong, and grepping one for the other's name finds nothing.

**Use the qualified form.** It is canonical and unambiguous. Note the one
measured exception so you don't misdiagnose: on `v1.5.1` a city-scoped pack agent
also accepted its bare local name — `[[patches.agent]] name = "dog"` resolved and
applied `option_defaults` exactly like `name = "mini.dog"` did (reproduced, both
forms). A local name is therefore not automatically the cause of a "not found in
merged config" error. It is, however, ambiguous whenever more than one pack (or
the `bd` pack's own `dog`) ships an agent with that local name: the bare form
matches the first agent with that name in merged order, which may not be the
pack you meant — the patch then applies to the wrong agent with no error.
Reach for the qualified name first and read the error rather than
assuming the name form is at fault.

| Target | Form | Name to use |
|---|---|---|
| City-scoped pack agent | `[[patches.agent]]` | `name = "<import binding>.<agent>"` |
| Rig-scoped pack agent, one rig | `[[patches.agent]]` with `rig = "<rig>"` (legacy key: `dir`; never both) | same |
| Rig-scoped pack agent, every rig | `[[patches.agent]]` with `rig = "*"` | same |
| Rig-scoped pack agent, kept with the rig | `[[rigs.overrides]]` under a declared `[[rigs]]` (both builds also accept `[[rigs.patches]]`, which wins when both are set) | `agent = "<local agent name>"` |
| A provider the pack defines | `[[patches.providers]]` | `name = "<provider>"` |

Fields on an agent patch or rig override that can carry a tier: `provider` (a
preset), `option_defaults` (merges into the agent's own), `upstream`, `session`,
and `args` (which **replaces** the provider's args; see `references/gotchas.md`
#5). There is no `args_append` on agents. A provider patch can change `args`,
`acp_args`, `args_append` and `env`, but not `option_defaults`.

```toml
# City-scoped pack agent, provider that declares the keys (tier on the agent)
[[patches.agent]]
name = "<binding>.<agent>"
option_defaults = { model = "<HIGH_MODEL>", effort = "<HIGH_EFFORT>" }   # high

# Rig-scoped pack agent in every rig, tier carried by a preset (args_append route)
[[patches.agent]]
name = "<binding>.<agent>"
rig = "*"
provider = "<provider>-high"        # high; a preset declared in city.toml (SKILL.md, Step 2)

# The same agent, kept with one rig: add this under the rig's existing [[rigs]] entry
[[rigs]]
name = "<rig>"
# Do not put `path =` here: on v1.5.1 rig.path in city.toml is a hard error.
# The path lives in .gc/site.toml ([[rig]] with name/path), written by `gc rig add`.

  [[rigs.overrides]]
  agent = "<agent>"        # the pack agent's local name
  provider = "<provider>-high"
```

A preset named by a patch or override has to exist already: declare it in
city.toml first (SKILL.md, Step 2). Like any provider it also adds an implicit
agent at city level and in every rig, so mention that when you read the mapping
back (`references/gotchas.md` #12).

`[[patches.rigs]]` is **not** an agent surface. It patches the rig itself
(`path`, `prefix`, `default_branch`, `suspended_on_start`, `formula_vars`, …),
and a nested `[[patches.rigs.agent]]` is not a field. The field set varies by
build: `default_merge_strategy`, for one, exists on `main` `3d1b92f9f555` but
not on v1.5.1, so check the build's `RigPatch` struct (in `patch.go`) before
using a rig-patch field you haven't seen load. Tier rig-scoped agents with the
forms above.

The patch sections that exist, from the `Patches` struct at both commits:
`patches.agent`, `patches.named_session`, `patches.rigs`, `patches.providers`,
`patches.github_pr_monitor`. There is no `patches.agent_override`.

## 3. Failure signatures

**A patch target that doesn't resolve is the dangerous one**, because it breaks
everything, not just the tier:

```
applying patches: patches.agent[0]: agent "bmad.architect" not found in merged config
```

That error **aborts config load for every `gc` subcommand** — `gc config show`,
`gc agent list`, `gc rig list` and the rest all exit non-zero until the patch is
removed, and `gc doctor` runs but reports it as `✗ expanded-config-load` with the
same message. Always verify a patch target resolves before committing it, and add
patches one at a time.
Usual causes: an agent that lives in a rig — whether rig-scoped, or unscoped but
stamped there because only a rig imports its pack — targeted without `rig`
(reproduced both ways: a rig-scoped `mini.polecat` patched without `rig` gave
exactly this error and applied with `rig = "*"`; an unscoped `mini.dog` needed
`rig = "demo"` for the same reason); no rig imports the pack (section 1); the
pack isn't imported or installed (section 5); a name that matches no agent at
all. The *name form* is not a likely cause on its own — a city-scoped agent
resolves under either its qualified or its local name (section 2).

Other signatures:

- `applying patches: patches.rigs[0]: rig "<rig>" not found in merged config` —
  `patches.rigs` matches rigs **declared in the merged config**. A city whose
  single rig is registered at runtime (the HQ rig) had no `[[rigs]]` block, so
  this failed **even though `gc rig list` reported that exact rig name**.
- `rig patch: name is required` — `name` was omitted from `[[patches.rigs]]`.
  The section is being read correctly; only the identifier is missing.
- `use only one of dir or rig` — an agent patch set both targeting keys.
- `unsupported pre-1.0 rig.path for rig "<rig>"; move it to .gc/site.toml` —
  `path =` inside `[[rigs]]` is a hard error on `v1.5.1`, so every `gc` command
  fails. The binding lives in `.gc/site.toml` (`[[rig]]` with `name` plus
  `path`); `gc rig add` writes it.
- `overrides[N]: agent "<x>" not found in pack` — a `[[rigs.overrides]]` entry
  whose `agent` isn't a local agent name in that rig's packs.
- `applying patches: patches.providers[0]: provider "<name>" not found in
  merged config` — a `[[patches.providers]]` entry naming a provider that isn't
  in the merged config. Same abort-everything shape as the agent case above
  (reproduced on `v1.5.1`): declare the provider first, then patch it. A
  provider patch also cannot carry `option_defaults` — writing it there
  warns `unknown field "patches.providers.option_defaults"` in
  `gc config show` and is ignored; use `args_append` / `args` / `acp_args` /
  `env` on the provider patch, or `option_defaults` on the agent instead.

## 4. If the agents aren't in the merged config at all

If `gc agent list` and `gc config show` never show the pack's rig-scoped agents,
no patch or override can reach them, because nothing has stamped them. The fix
is structural: have a rig import the pack (a declared `[[rigs]]` entry with
`name`, its path binding in `.gc/site.toml`, plus `[rigs.imports.<binding>]`, or
`[defaults.rig.imports.<binding>]`). That changes city structure and can
interact with rigs registered at runtime, so treat it as an operator decision
and confirm it with the user before writing it.

If that isn't acceptable, say so plainly: the pack's agents **cannot be tiered
from city.toml**, and shipping commented-out patches plus a note is the honest
outcome.

## 5. Import the pack before patching it

A patch resolves only against agents that are actually imported. A pack listed
in a registry but absent from the city's imports produces the "not found in
merged config" error above. Check the city's imports (the root `pack.toml`, and
`[rigs.imports.*]` for rig-scoped agents), and declare a missing one with
`gc import add <source> [--version sha:<commit>]`. Tiering never requires
touching the pack's own workflow or formula graph, only the agents' provider
wiring.

**Hand-writing a remote import works on `v1.5.1` (re-checked
2026-12-08).** A hand-written `[imports.<binding>]` in `pack.toml` with a
pinned `version = "sha:<commit>"` and no `packs.lock` at all loads, and its
agents appear in `gc agent list` immediately (verified with the `bd` pack
source, cold cache and warm alike). `gc import install` then fetches what
`pack.toml` declares, prints `Installed N remote import(s) into ...`, and
writes the `packs.lock` entries itself — so the older claim that hand-written
remote imports dead-end here does not hold on this build; do not carry it
forward. Two limits do hold: an import with **no** `version` pin resolves
through tag listing (`git ls-remote --tags`), which needs `bash` and network
on the host — pin the commit instead (an earlier `gc init` also pins every
built-in import this way) — and a locked import whose cache entry is missing
fails every config-reading command with

```
city import "bd": remote import <url> is locked but not cached at
/root/.gc/cache/repos/<hash>; run "gc import install"
```

`gc import install` itself shells out to `git clone` (and, on some hosts,
`bash`), so the error's own remedy can fail circularly: on a
`docker-desktop` WSL host reached through a Windows `gc.cmd` shim, retest
2026-12-10 found `git` on PATH resolving to the Windows declick shim
(`exec "C:/nvm4w/nodejs/node.exe" ...`, which dies relative to the city
directory with `exit status 127`) and no `bash` at all (busybox `sh`
only), giving `env: can't execute 'bash': No such file or directory`.
Check `which git` and `which bash` on the host that runs `gc` before
treating `gc import install` as a one-step fix; point them at real
binaries first (`references/gotchas.md` #14). If the cache entry keeps
disappearing between commands, re-run `gc import install` in the same
invocation window as the command that needs the pack, and prefer a
sha-pinned import (the `^0.1`-style semver range resolves through tag
listing even for a locked entry on this host).

`gc import add` remains the supported way to declare a pack (it fetches,
writes `packs.lock`, and rewrites the `[imports.*]` entry), and `gc import
status` prints the `packs.lock` digest and one line per pack. Local paths
are the cheapest way to exercise this: a directory with a `pack.toml` plus
`agents/<name>/agent.toml` imports as a path source with no network.

**Local-path imports (reproduced on `v1.5.1`).** A hand-written
`[imports.<binding>]` whose `source` is a plain local path loads with no lock
at all: the pack's agents appear in `gc agent list` immediately. (Running
`gc import install` afterwards still installs the city's remote imports and
writes their `packs.lock` entries; the local source itself gets no lock
entry, which `gc import status` shows as an empty version column.) The path
must be in the form the running `gc` accepts: a Windows-absolute source
(`C:/...`) written under a WSL `gc` is joined relative to the city directory
and fails to load — use the path form `gc` itself runs with (re-checked
2026-12-08 with the host-mount path).
