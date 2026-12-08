# Wiring in an ACP-compatible CLI as a custom provider

Gas City's built-in provider presets (`claude`, `codex`, `gemini`, `grok`, … —
the full list is in `internal/worker/builtin/profiles.go`) are a convenience,
not the whole universe of what Gas City can run. **Any CLI that speaks ACP
(Agent Client Protocol — JSON-RPC 2.0 over stdio) can be wired in as a custom
provider**, even though it has no built-in preset. This reference walks the
setup with `jcode` as the example. Substitute the user's actual CLI name; never
assume it's `jcode` for real.

Read this file when the user's CLI isn't one of the built-in presets and either
they've said it supports ACP, or they're asking to set `supports_acp`,
`session = "acp"`, `acp_args` or `[session.acp]`. Read the last section too when
tiering a *built-in* provider whose agents run over ACP.

## 1. Confirm the CLI is installed and actually speaks ACP

On the machine that will run the session, run the CLI's own version and health
commands (for jcode: `jcode version`, `jcode doctor`). Then probe the ACP
entrypoint with a real protocol message, an `initialize` request:

```
(printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":1,"clientCapabilities":{}}}'; sleep 3) | timeout 10 jcode acp
```

That one-liner needs a POSIX shell (`sh`/`bash`) with `timeout` on PATH. On
Windows hosts without them, send the same JSON line over the CLI's stdin from
your language's subprocess API instead (for example Python:
`subprocess.Popen(["<cli>", "acp"], stdin=PIPE, stdout=PIPE, text=True)`,
write the `initialize` JSON plus a newline, flush, and read one line with a
timeout). The probe is protocol-level, not shell-level.

Expected: one line of JSON back, either a `result` describing the agent's
capabilities or an `error`. Any JSON-RPC reply proves the entrypoint speaks the
protocol. A banner, a TUI, or silence until the timeout means it doesn't, or
that it needs a different subcommand or flag. Merely "sitting there waiting"
proves little, because an interactive CLI also waits on stdin.

**Don't skip this.** If it exits immediately or errors here, the provider
declaration in step 2 will fail the same way, and the resulting `gc` error won't
clearly point back to this root cause.

## 2. Declare the CLI as a custom provider

A CLI that isn't a built-in preset is declared standalone with `base = ""`, plus
`supports_acp = true`. The source documents that flag as required ("the agent's
resolved provider must have `supports_acp = true`"). Config load and
`gc doctor` do not enforce it — a `session = "acp"` agent with the flag absent
still loads green — but session start does. Reproduced on `v1.5.1`, the message
you actually see is:

```
gc session new: provider "jcode" does not support ACP transport
```

and, when the reconciler builds the session from a template, the log line

```
buildDesiredState: named session "acpworker": agent "acpworker": provider "jcode" does not support ACP transport (skipping)
```

(The `cmd/gc/template_resolve.go` source also carries a longer form,
`agent "<a>": session = "acp" but provider "<p>" does not support ACP (set
supports_acp = true on the provider)`. Grep for `does not support ACP` if you
need to match either.) Set the flag, and keep `session = "acp"` on the agent: for
a custom CLI the flag is the capability gate, not a default transport. A custom
provider with no `acp_args` never defaults to ACP — only an explicit
`session = "acp"` selects it.

Which built-ins do default to ACP depends on **which path creates the session**
(source at `v1.5.1`: `ResolvedProvider.DefaultSessionTransport` and
`ProviderSessionCreateTransport`):

- `gc session new` → ACP for any built-in whose resolved provider carries
  `acp_args`: `opencode`, `cerebras` and `groq` (`cerebras` and `groq` both run
  the `opencode` binary), and `kimi`. `kiro` and `mimocode` are excluded by name
  and keep the CLI transport despite setting `acp_args`.
- The reconciler's default session transport → ACP for `opencode` **only**.
  A `kimi` / `cerebras` / `groq` session built that way stays on the CLI
  transport unless the agent sets `session = "acp"`.

```toml
# city.toml
[providers.jcode]
base = ""
command = "jcode"
args = ["acp"]
supports_acp = true
```

Notes:

- Don't drop the `"acp"` entry from `args`. With no `acp_args` set, the ACP
  launch is `command` + `args` (+ `args_append`), the same command a
  tmux-transport agent on this provider would run.
- If the CLI also has a normal interactive mode you want on tmux, split the two
  launches: interactive in `command` / `args`, ACP in `acp_command` /
  `acp_args` (each falls back to `command` / `args` independently). Caveat: as
  soon as any layer sets `acp_args`, `args` and `args_append` no longer reach
  the ACP launch, so tier flags must then go inside `acp_args`.
- Tier-specific flags (model, effort, …) belong in the **provider's**
  `args_append`, appended after `args`. `args_append` is a provider field;
  agents have none. See "Interaction with tiering".

## 3. Point an agent at the provider over ACP

On the current pack layout, scaffold the agent with
`gc agent add --name jcode-worker` (it needs a root `pack.toml`) and put its keys
in `agents/jcode-worker/agent.toml`:

```toml
# agents/jcode-worker/agent.toml
provider = "jcode"
session = "acp"
```

A legacy city keeps the same keys in an `[[agent]]` table in city.toml — but
only where that layout still loads. On release `v1.5.1` `[[agent]]` aborts every
`gc` command **when a root `pack.toml` exists** (`references/gotchas.md` #13;
a legacy city with no `pack.toml` still loads there), so in a pack city the
pack layout above is the only option. Don't convert a city to or from the legacy layout as a side
effect:

```toml
[[agent]]
name = "jcode-worker"
provider = "jcode"
session = "acp"
dir = "jcode-worker"
```

`session = "acp"` forces the ACP transport for this agent instead of gascity's
default tmux session. If jcode needs a working directory or env vars, set
`work_dir` / `env` on this agent rather than baking them into the provider's
`args`, so the provider declaration stays reusable across agents. Model and
effort flags don't go on the agent: for a provider without a schema, carry them
with the provider's `args_append`. An agent's own `args` would **replace** the
provider's (dropping `acp`, and the provider's `args_append` with it — see
`references/gotchas.md` #5), and agent-level `option_defaults` needs a declared
schema.

## 4. Tune ACP session behavior (optional)

```toml
[session.acp]
handshake_timeout = "30s"   # the default; raise this first if the CLI is slow to boot
```

If the CLI is slow to complete the ACP handshake, or `gc` reports premature
"not ready" errors, raise `handshake_timeout`. The other keys are
`nudge_busy_timeout` (default `60s`) and `output_buffer_lines` (default `1000`);
set only the ones you're changing. `stop_grace` (`5s`) and `cancel_timeout`
(`10s`) exist on `main` but **not on release `v1.5.1`** — writing them there is
accepted and then ignored, with `gc config show` printing
`warning: unknown field "session.acp.stop_grace"`. These settings are city-wide:
they apply to every agent using `session = "acp"`, not just the one you're
debugging.

## 5. Start and verify

```
gc start
gc session new jcode-worker --no-attach
```

Do **not** verify with `gc session attach`: on `v1.5.1` it refuses an ACP
session with `agent "<a>" uses ACP transport (no terminal to attach to)` —
that refusal is the transport working, not a failure. Confirm instead that
the session was created over ACP (the create event carries
`transport: "acp"`, and `gc session peek <id>` shows an ACP session, not a
tmux one), and check the launched process's arguments (below).

Use `gc doctor` and the provider-readiness check to confirm gascity sees the
provider as healthy before sending real work at it with `bd create` /
`gc sling`. As with any provider (main skill, Step 3), a green `gc doctor` does
not confirm tier flags actually took effect; cross-check `gc config show`
(warnings included) and `gc start --dry-run` too, and look at the launched
process's arguments once.

## Interaction with tiering

- A custom provider (`base = ""`) inherits no built-in schema, so by default
  there is nothing for `option_defaults` to validate against. **The tier carrier
  is `args_append` with the CLI's real flags.** A custom provider *can* declare
  its own `options_schema` (shape in `references/provider-option-schemas.md`),
  after which `option_defaults` works; `args_append` is the simpler default.
  This overrides the general "check the schema first" rule, which only applies
  to built-in presets.
- If the same custom CLI needs more than one tier, declare one
  `[providers.<name>-<tier>]` block per tier, each with its own `args_append`
  (and its own `args = ["acp"]` plus `supports_acp = true`). Same pattern as
  tiering a built-in provider: a provider block is the unit that carries
  `args_append`.
- **If the CLI only ever needs one tier**, skip the suffixed block: add
  `args_append` directly to the single `[providers.<name>]` block declared in
  step 2, alongside its existing `args = ["acp"]`. A separate `-<tier>` block is
  only warranted once a second tier exists to distinguish it from; creating one
  for a CLI that only ever runs one tier is exactly the "named tier preset
  purely as metadata" overuse the main skill's Step 2 notes warn against.
- Every provider block, per-tier ones included, adds an implicit agent at city
  level and in each rig (`references/gotchas.md` #12). That is one more reason
  not to declare a `-<tier>` block a CLI doesn't need.
- `session = "acp"` is orthogonal to tiering. It controls transport, not
  intelligence. Set it once per agent based on whether the CLI needs ACP at all,
  and vary tier via the provider's `args_append` as usual.

### Built-in providers that run over ACP

`kimi`, `kiro`, `opencode`, `mimocode`, `cerebras` and `groq` ship with their
own `acp_args`, and they run over ACP whenever an agent sets `session = "acp"`
(`opencode` also defaults to ACP on both paths; `kimi`, `cerebras` and `groq` on
`gc session new` only — see step 2). A preset layered on top that adds tier flags
with `args_append` never reaches that ACP launch: the drop is silent on both
v1.5.1 and main (`references/gotchas.md` #6). Carry the tier another way:

- through `option_defaults` where the provider declares the key (schema-managed
  flags such as a curated `model` are carried by both launches); or
- for a provider with no schema, like `kiro`, by giving the preset its own
  `acp_args` that restates the built-in's ACP arguments (copy them from
  `profiles.go` at your build) plus the tier flags.

The helper script (`<skill-dir>/scripts/provider_schema.py`, SKILL.md Step 0)
marks which providers set `acp_args`; an `ACPArgs` field in `profiles.go` is the
by-hand equivalent.
