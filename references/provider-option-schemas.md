# Built-in worker provider option schemas

Reference for `SKILL.md` Steps 0–2. Load before writing any `option_defaults` or
`args_append` that carries `model`, `effort` or `permission_mode`, and before
telling a user whether their provider can express a tier at all.

Checked against the gascity source at two points, plus a partial re-test:

- **build `2068171b4ad2`** (2026-09-11), the build the gotchas were reproduced on;
- **`main` at `3d1b92f9f555`** (2026-12-01);
- **release v1.5.1**, largely: the real `gc` 1.5.1 binary (Linux, in Docker)
  was run against a live city, and `provider_schema.py --commit v1.5.1` plus the
  source were read. Every provider row and all but one row of "Differences
  between builds" now carry a checked v1.5.1 value.

The builds differ in ways that matter, and the differences do not travel
together (v1.5.1 has `main`'s open values but the older build's codex default),
so check **your** build:
`python3 <skill-dir>/scripts/provider_schema.py --commit <sha-or-tag>` (`py -3`
on Windows; `python` only where it already points at Python 3), where
`<skill-dir>` is the folder that holds `SKILL.md` (use the absolute path), or
read the source by hand (last section).

## The mechanism: options are symbolic, choices emit flags

Built-in worker providers are declared in `internal/worker/builtin/profiles.go`
as `BuiltinProviderSpec`s, each with an optional `OptionDefaults` map and an
optional `OptionsSchema` list. A schema option has a `Key` and a list of
`Choices`; every non-default choice carries `FlagArgs`, the literal CLI flags
emitted when that value is selected:

```go
type BuiltinProviderOption struct {
    Key          string   // the key you write in option_defaults
    Label        string
    Type         string
    Default      string
    Choices      []BuiltinOptionChoice
    FlagTemplate []string // newer builds only: makes the option "open" (see below)
}

type BuiltinOptionChoice struct {
    Value       string     // the symbolic value you write
    Label       string
    FlagArgs    []string   // the flags actually emitted
    FlagAliases [][]string
}
```

Three consequences drive the rest of the skill:

1. `option_defaults = { effort = "high" }` is **symbolic**. It is legal only if
   the provider's schema declares an `effort` option; the flags come from
   `FlagArgs`.
2. A provider that declares **no** `OptionsSchema` cannot take *any*
   `option_defaults` key; config load rejects it. For those, a tier must travel
   by `args_append` with the provider's own CLI flags — with one build caveat:
   on `v1.5.1` `args_append` on a **custom** (`base = ""`) provider never reaches
   its launch (`references/gotchas.md` #6); there, bake the flags into `args` /
   `acp_args` or declare an `options_schema` (last section).
3. Layering: schema default, then provider `option_defaults`, then agent
   `option_defaults`. Later wins.

## What each built-in declares

18 providers. "Yes" means the option is declared on both builds.

| Provider | `model` | `effort` values | Other options | Worth knowing |
|---|---|---|---|---|
| `claude` | yes | low medium high xhigh max | `permission_mode` | unset effort is **`max`** (built-in default) |
| `codex` | yes | low medium high xhigh max on `v1.5.1` and `main`; four (no `max`) on `2068171b4ad2` | `permission_mode`, `sandbox` | emits `-c model_reasoning_effort=<v>`; defaults differ by build |
| `grok` | yes | low medium high xhigh max | `permission_mode` | has a default model, no default effort |
| `antigravity` | yes | low medium high | `permission_mode`, `sandbox` | effort and model flags are version-gated (below) |
| `gemini` | yes | none | `permission_mode` | |
| `kimi`, `opencode`, `mimocode`, `cerebras`, `groq` | yes | none | none | set `acp_args` |
| `pi` | yes | none | none | |
| `cursor` | yes on `v1.5.1` and `main`; absent on `2068171b4ad2` | none | `mcp_approval` | `model` arrived after the older build |
| `copilot` | none | none | `ask_user` on `main` only | schema-less on `2068171b4ad2` **and** `v1.5.1` |
| `kiro` | none | none | none | schema-less; sets `acp_args` |
| `amp`, `zcode`, `auggie`, `omp` | none | none | none | schema-less |

- **Declare effort (4):** `claude`, `codex`, `grok`, `antigravity`. Everything
  else rejects an `effort` key in `option_defaults`.
- **Declare no schema at all:** `kiro`, `copilot`, `amp`, `zcode`, `auggie`,
  `omp` on `2068171b4ad2` **and** on `v1.5.1`; on `main` the same list minus
  `copilot`, which declares `ask_user`. For these, `option_defaults` is unusable
  and **that is expected, not a bug**; carry the tier with `args_append`.
- `permission_mode` is declared by five providers only (`claude`, `codex`,
  `gemini`, `grok`, `antigravity`); `sandbox` by `codex` and `antigravity`.
- `omp` is the common schema-less case. Its CLI has real `--model` and
  `--thinking` flags (`off|minimal|low|medium|high|xhigh|max`, plus `auto`;
  `omp --help` is the authority for your version), so it tiers cleanly through
  `args_append` with no provider-side model config.
- Defaults: the `claude` built-in launches at `effort = max`. Set effort
  explicitly on every tier you use; leaving it unset on a lower tier still runs
  at the top. On main, `effort = ""` launches with no effort flag at all.

### Effort and the four tiers

Effort values come from one provider-independent vocabulary on main
(`low · medium · high · xhigh · max`); each provider accepts a subset
(`antigravity` only three, `codex` four on the older build). Separating four
tiers by effort alone takes four distinct steps the provider accepts and a user
who wants to spend them that way. Otherwise differentiate by model, or by a
provider-specific lower thinking level where the CLI has one (`omp --thinking
off|minimal`). Ask the user which they want; don't pick the mapping for them.

## Differences between builds

| | build `2068171b4ad2` | release v1.5.1 | `main` `3d1b92f9f555` |
|---|---|---|---|
| `model` / `effort` values | **closed**: a provider-level `option_defaults` value must be a declared choice, else load fails with `... value "<v>" is not a valid choice` | **open** | **open**: any value is passed to the CLI through the option's flag template (on Windows hosts it must be a plain word) |
| Invalid per-agent `option_defaults` | no warning in the source; the pin is silently ignored | **fatal at session start**: `resolving provider launch command: unknown option: <key>` / `invalid value for <key>: <v>` (reproduced; `WARNING: … flag omitted` text **not** reproduced on `v1.5.1` — see gotchas #1 wording caveat) | same warning text claimed, unverified live |
| `codex` effort values | low medium high xhigh | low medium high xhigh max | low medium high xhigh max |
| `codex` when unset | default model and `effort = xhigh` | default model `gpt-5.5` and `effort = xhigh` | gc passes no model or effort flag; the CLI's own config decides |
| `copilot` | no schema | no schema | declares `ask_user` only (still no model or effort) |
| `cursor` | `mcp_approval` | `mcp_approval`, `model` | adds `model` |
| `[session.acp]` keys | `handshake_timeout`, `nudge_busy_timeout`, `output_buffer_lines` | same three; **no** `stop_grace` / `cancel_timeout` | adds `stop_grace`, `cancel_timeout` |
| Args dropped by `acp_args` | silent | silent (no warning in `provider.go`) | silent in `provider.go` too; see `references/acp-providers.md` |

`provider_schema.py --commit v1.5.1` shows the provider rows.
Don't read the columns as a timeline and interpolate:
v1.5.1 is `main`-like on value openness and on `cursor`/`codex`, but
older-build-like on the `codex` default and on `[session.acp]` keys, so treat
each row as its own fact and check the build you have.

That per-agent failure is not a load-time check: v1.5.1 passed a bogus
per-agent `option_defaults` key with `gc doctor` and `gc config show` both
green and silent; the failure only appears when a session resolves the agent's
template (`references/gotchas.md` #1).

## Worked example: `codex` on the older build

`OptionDefaults` is `{ permission_mode = "unrestricted", model = "<a built-in model
id>", effort = "xhigh" }`, and the `effort` option is:

```go
{
    Key:   "effort",
    Label: "Effort",
    Type:  "select",
    Choices: []BuiltinOptionChoice{
        {Value: "",       Label: "Default"},
        {Value: "low",    FlagArgs: []string{"-c", "model_reasoning_effort=low"}},
        {Value: "medium", FlagArgs: []string{"-c", "model_reasoning_effort=medium"}},
        {Value: "high",   FlagArgs: []string{"-c", "model_reasoning_effort=high"}},
        {Value: "xhigh",  FlagArgs: []string{"-c", "model_reasoning_effort=xhigh"}},
    },
},
```

So `option_defaults = { effort = "xhigh" }` on a codex-based provider is legal,
and tiering by effort on codex is purely symbolic: no `args_append` needed.
`max` is **rejected** for `codex` on this build (valid for `claude` and `grok`);
on main it is accepted.

## A custom provider can declare its own schema

A provider with `base = ""` inherits no built-in schema, but nothing stops it
declaring one: `options_schema` is an ordinary provider field. Declare one when
you want symbolic, portable values on a custom CLI; otherwise `args_append` is
simpler. The shape below comes from `ProviderOption` / `OptionChoice` in
`internal/config/provider.go`. Exercised on `v1.5.1`: it loads, resolves and
supplies the flags. One escape is unchecked — `type` accepts any string
(`type = "radio"` loaded silently; only `select` is implemented) — while a bad
`default` or a bad `option_defaults` value does fail, with
`option "effort": default "<v>" is not a valid choice` /
`option_defaults key "effort": value "<v>" is not a valid choice`.

```toml
[[providers.jcode.options_schema]]
key = "effort"
label = "Effort"
type = "select"                 # the only supported type
default = ""
  [[providers.jcode.options_schema.choices]]
  value = "<HIGH_EFFORT>"
  label = "High"
  flag_args = ["<EFFORT_FLAG>", "<HIGH_EFFORT>"]
```

`flag_args` holds the CLI's real flags (SKILL.md, Step 1; `<cli> --help`), never
the blank. After that, `option_defaults = { effort = "<HIGH_EFFORT>" }` works on that
provider or on agents using it, and the schema flags reach the ACP launch too
(verified on `v1.5.1`: `jcode acp --effort high`); `args_append` on the same
custom provider reached neither launch (`references/gotchas.md` #6).
`options_schema_merge` (`replace` by default, or
`by_key`) only controls how a child provider's own `options_schema` entries
combine with its parent's; it cannot conjure a schema the parent lacks.

## The antigravity trap

`antigravity` declares an `effort` option but deliberately leaves it out of
`OptionDefaults`. The source comment explains why:

> `effort` intentionally has no Default and no `OptionDefaults` entry:
> `agy < 1.1.10` silently ignores `--effort` (and `--model`) on the
> `--prompt-interactive` launch path, so the flag must only ever be sent when a
> user opts in explicitly.

Generalise this: a provider declaring an option is not a promise that the flag
works on every launch path. When a tier silently has no effect, suspect a
version-gated or path-gated flag before suspecting your config syntax.

## How to read the schema yourself

1. Record the build: `gc version --long` (version, full commit and build date
   in one line; `gc version --json` emits the same fields as JSON) — prefer
   those over `go version -m "$(command -v gc)"`, which needs a Go toolchain
   many `gc` hosts do not have and is only a fallback for a `gc` that prints a
   bare `dev` with no commit at all. Schema facts are **build-specific**.
2. Run `python3 <skill-dir>/scripts/provider_schema.py --commit <sha-or-tag>`
   (`py -3` on Windows; `python` only where it already points at Python 3 —
   if no Python 3 is on PATH, read the catalog by hand, below). (A short sha
   is fine, and so is `main`, or point it at a local `profiles.go` or
   a gascity checkout.) `<skill-dir>` is the folder that holds `SKILL.md`; use its
   absolute path, since the script needs neither `gc` nor your city directory.
   If it prints a `?`, lists the provider under "OptionsSchema not readable", or
   shows something else surprising, read the provider's entry in
   `internal/worker/builtin/profiles.go` at that commit directly
   (`github.com/gastownhall/gascity`). "Not readable" means the field is there
   but written in a shape the script couldn't resolve (a helper call, say): the
   provider may well declare `model`/`effort`, so don't read it as schema-less
   and route the tier to `args_append` on that basis.
   `internal/config/provider.go` defines the
   provider fields, and `docs/guides/configuring-an-agent.md` is the upstream
   explanation of the axes.
3. Do **not** infer a provider's schema from `strings <gc-binary> | grep effort`.
   Effort literals exist in the binary for some providers, so a string hit
   proves nothing about the provider you care about. This is the single most
   common way to get this wrong.

## Reading `profiles.go` by hand

Use this when `scripts/` is missing from the installed skill (an install that
predates the script has none) or when Python isn't available. It is what the
script does, done by eye.

1. Get the file for your build:
   `https://raw.githubusercontent.com/gastownhall/gascity/<sha-or-tag>/internal/worker/builtin/profiles.go`
   (curl or a browser), or open it in a checkout. If the sandbox has no network,
   ask the user to paste the entries for the providers in play.
2. Find the `builtinProviderSpecs` map. It has one entry per provider id.
3. Read an entry like this:
   - **No `OptionsSchema` field means schema-less.** Every `option_defaults` key
     is rejected; carry the tier with `args_append`.
   - An `OptionsSchema` lists the declared options. A literal with
     `Key: "effort"` declares effort (its `Choices` are the accepted values,
     each with the `FlagArgs` it emits). So does an `effortOption(...)` call (its
     arguments are the flag template and the values; the `effortTiers` variable
     is the shared vocabulary). A `modelOption()` call declares an open `model`.
   - A literal option with `FlagTemplate` is **open** (any value passes); one
     with only `Choices` is **closed**.
   - `OptionDefaults` is what runs when you set nothing (the `claude` built-in
     launches at effort `max`, for one).
   - `ACPArgs` present means `args_append` won't reach that provider's ACP
     launch; `SupportsACP: true` means it can run over ACP.
