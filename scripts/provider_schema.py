#!/usr/bin/env python3
"""Show which options each built-in Gas City worker provider declares.

Reads the built-in provider catalog (internal/worker/builtin/profiles.go) and
prints, per provider: the option keys it declares, the effort values it
accepts (and the CLI flag shape), whether model/effort are "open" (any value is
passed through) or "closed" (value must be a declared choice), whether the
provider declares NO schema at all (so option_defaults is unusable and a tier
must travel by args_append), and whether it sets acp_args (so args_append does
not reach ACP launches).

Schema facts are build-specific. Point this at the source for YOUR build:

  provider_schema.py path/to/profiles.go
  provider_schema.py --gascity-dir path/to/gascity-checkout
  provider_schema.py --commit 2068171b4ad2     # fetch from GitHub by commit
  provider_schema.py --commit v1.5.1           # ...or by release tag, or `main`

It needs neither `gc` nor a city directory, so run it from anywhere by its
absolute path (python /path/to/skill/scripts/provider_schema.py ...). A bare
`scripts/provider_schema.py` only resolves from inside the skill folder.

Standard library only (Python 3). It is a reader, not an oracle: if a row shows
'?', is listed under "OptionsSchema not readable", or the output disagrees with
`gc config show`, read profiles.go directly.
"""
import argparse
import os
import re
import signal
import sys
import urllib.request

RAW = ("https://raw.githubusercontent.com/gastownhall/gascity/{ref}"
       "/internal/worker/builtin/profiles.go")
CATALOG_VAR = "builtinProviderSpecs"


# ---------------------------------------------------------------- Go scanning
def _skip_trivia(s, i):
    """Skip whitespace, commas and Go comments starting at i."""
    n = len(s)
    while i < n:
        if s[i] in " \t\r\n,":
            i += 1
        elif s.startswith("//", i):
            j = s.find("\n", i)
            i = n if j < 0 else j + 1
        elif s.startswith("/*", i):
            j = s.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            break
    return i


def _match(s, i, open_ch, close_ch):
    """s[i] == open_ch. Return the index of the matching close_ch.

    Aware of Go strings, raw strings, runes and comments, so braces inside
    "model_reasoning_effort={value}" or in a comment do not confuse the count.
    """
    depth, n = 0, len(s)
    while i < n:
        c = s[i]
        if s.startswith("//", i):
            j = s.find("\n", i)
            i = n if j < 0 else j
            continue
        if s.startswith("/*", i):
            j = s.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == '"':
            i += 1
            while i < n and s[i] != '"':
                i += 2 if s[i] == "\\" else 1
        elif c == "`":
            j = s.find("`", i + 1)
            i = n if j < 0 else j
        elif c == "'":
            i += 1
            while i < n and s[i] != "'":
                i += 2 if s[i] == "\\" else 1
        elif c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("unbalanced %s%s" % (open_ch, close_ch))


def _strings(s):
    return re.findall(r'"((?:[^"\\]|\\.)*)"', s)


def _flag_tokens(body):
    """Tokens of a `[]string{...}` body, with the value placeholder resolved.

    Handles `"model_reasoning_effort=" + optionValuePlaceholder`.
    """
    body = re.sub(r"\boptionValuePlaceholder\b", '"{value}"', body)
    prev = None
    while prev != body:
        prev = body
        body = re.sub(r'"((?:[^"\\]|\\.)*)"\s*\+\s*"((?:[^"\\]|\\.)*)"',
                      lambda m: '"%s%s"' % (m.group(1), m.group(2)), body)
    return _strings(body)


def _flag_shape(tokens, sample_value=None):
    """['--effort', 'low'] (sample 'low') -> '--effort <v>'."""
    out = []
    for t in tokens:
        t = t.replace("{value}", "<v>")
        if sample_value:
            if t == sample_value:
                t = "<v>"
            elif t.endswith("=" + sample_value):
                t = t[:-len(sample_value)] + "<v>"
        out.append(t)
    return " ".join(out)


def _elements(body):
    """Yield top-level elements of a composite literal body:
    ('lit', text) for `{...}` and ('call', name, argtext) for `name(...)`."""
    i, n = 0, len(body)
    ident = re.compile(r"[A-Za-z_]\w*")
    while True:
        i = _skip_trivia(body, i)
        if i >= n:
            return
        if body[i] == "{":
            j = _match(body, i, "{", "}")
            yield ("lit", body[i + 1:j])
            i = j + 1
            continue
        m = ident.match(body, i)
        if m and body[m.end():m.end() + 1] == "(":
            j = _match(body, m.end(), "(", ")")
            yield ("call", m.group(0), body[m.end() + 1:j])
            i = j + 1
            continue
        i += 1  # unrecognised token; keep scanning rather than failing


def _field_body(blk, field, open_ch="{"):
    """Return the text inside `Field: <type>{ ... }`, or None."""
    close_ch = "}" if open_ch == "{" else ")"
    m = re.search(r"\b%s:\s*[\w\[\]\.\*]*\s*%s" % (re.escape(field), re.escape(open_ch)), blk)
    if not m:
        return None
    start = m.end() - 1
    return blk[start + 1:_match(blk, start, open_ch, close_ch)]


# ------------------------------------------------------------------- catalog
def parse_catalog(src):
    m = re.search(r"%s\s*=\s*map\[string\]BuiltinProviderSpec\s*\{" % CATALOG_VAR, src)
    if not m:
        raise SystemExit("could not find %s in the file. Check that this is a complete "
                         "profiles.go for your build (an empty or truncated copy has no "
                         "catalog), or pass --commit <sha-or-tag> instead." % CATALOG_VAR)
    start = m.end() - 1
    body = src[start + 1:_match(src, start, "{", "}")]
    out, i, n = {}, 0, len(body)
    # `"claude": { ... }` in the upstream file, but tolerate an explicit type
    # (`"claude": BuiltinProviderSpec{ ... }`) rather than silently finding none.
    entry = re.compile(r'"([^"]+)"\s*:\s*(?:[A-Za-z_][\w\.\[\]\*]*\s*)?\{')
    while True:
        i = _skip_trivia(body, i)
        if i >= n:
            break
        k = entry.match(body, i)
        if not k:
            i += 1
            continue
        j = _match(body, k.end() - 1, "{", "}")
        out[k.group(1)] = body[k.end():j]
        i = j + 1
    if not out:
        raise SystemExit("found %s but read no provider entries from it. The map may be "
                         "written in a shape this reader doesn't handle; read the file by "
                         "hand (references/provider-option-schemas.md)." % CATALOG_VAR)
    return out


def effort_tiers(src):
    m = re.search(r"\bvar\s+effortTiers\s*=\s*\[\]string\s*\{([^}]*)\}", src)
    return _strings(m.group(1)) if m else None


def func_body(src, name):
    m = re.search(r"\bfunc\s+%s\s*\([^)]*\)[^{]*\{" % re.escape(name), src)
    if not m:
        return None
    return src[m.end():_match(src, m.end() - 1, "{", "}")]


def _effort_from_call(args, tiers):
    """Parse the arguments of effortOption([]string{flags...}, tier...)."""
    lit = re.match(r"\s*\[\]string\s*\{", args)
    flags, rest = [], args
    if lit:
        j = _match(args, lit.end() - 1, "{", "}")
        flags = _flag_tokens(args[lit.end():j])
        rest = args[j + 1:]
    values = tiers if ("effortTiers" in rest and tiers) else _strings(rest)
    return {"values": [v for v in values if v], "flags": _flag_shape(flags), "open": True}


def _option_from_literal(text):
    """Parse one option literal body -> (key, info), or (None, None)."""
    km = re.search(r'\bKey:\s*"([^"]+)"', text)
    if not km:
        return None, None
    info = {"values": [], "flags": "", "open": "FlagTemplate:" in text}
    ch = _field_body(text, "Choices")
    if ch is not None:
        info["values"] = [v for v in re.findall(r'\bValue:\s*"([^"]*)"', ch) if v]
        fa = re.search(r"FlagArgs:\s*\[\]string\s*\{([^}]*)\}", ch)
        if fa and info["values"]:
            info["flags"] = _flag_shape(_flag_tokens(fa.group(1)), info["values"][0])
    return km.group(1), info


def _options_from_text(text, src, tiers, depth=0):
    """Collect declared options from a schema body or a helper's function body.

    A schema may be written as a literal, as a call to a helper that returns
    the literal, or as a mix of both; and a helper may itself return one
    option literal rather than calling effortOption/modelOption. Descend one
    level per shape so those do not read as "no schema". Depth-capped so a
    self-referential helper cannot loop.
    """
    opts = {}
    for el in _elements(text):
        if el[0] == "lit":
            key, info = _option_from_literal(el[1])
            if key:
                opts[key] = info
            elif depth < 3:
                # A wrapper literal such as []BuiltinProviderOption{...}:
                # the options are the elements inside it.
                opts.update(_options_from_text(el[1], src, tiers, depth + 1))
            continue
        _, name, args = el
        if name == "effortOption":
            opts["effort"] = _effort_from_call(args, tiers)
            continue
        if name == "modelOption":
            opts["model"] = {"values": [], "flags": "--model <v>", "open": True}
            continue
        body = func_body(src, name) if depth < 3 else None
        nested = _options_from_text(body, src, tiers, depth + 1) if body else {}
        if nested:
            opts.update(nested)
        else:
            opts["?" + name] = {"values": [], "flags": "", "open": False}
    return opts


def schema_of(blk, src, tiers):
    """Return ({option key: info}, status) for the provider's OptionsSchema.

    status is "absent" (no OptionsSchema field, or it is nil — genuinely
    schema-less), "parsed" (read from a literal or a helper that resolves to
    one), or "unreadable" (the field exists but this reader cannot resolve it).
    The three must stay distinct: "no schema" tells the user to move the tier
    to args_append, which is the wrong advice for a schema we merely failed to
    read.
    """
    m = re.search(r"\bOptionsSchema:\s*", blk)
    if not m:
        return {}, "absent"
    rest = blk[m.end():]
    if re.match(r"nil\b", rest):
        return {}, "absent"
    lit = re.match(r"[\w\[\]\.\*]*\s*\{", rest)
    if lit:
        start = m.end() + lit.end() - 1
        body = blk[start + 1:_match(blk, start, "{", "}")]
        return _options_from_text(body, src, tiers), "parsed"
    call = re.match(r"([A-Za-z_]\w*)\s*\(", rest)
    if call:
        body = func_body(src, call.group(1))
        if body:
            opts = _options_from_text(body, src, tiers)
            if opts:
                return opts, "parsed"
    return {}, "unreadable"


def defaults_of(blk):
    body = _field_body(blk, "OptionDefaults")
    if body is None:
        return {}
    return dict(re.findall(r'"([^"]+)"\s*:\s*"([^"]*)"', body))


def summarize(src):
    tiers = effort_tiers(src)
    rows = []
    for name, blk in parse_catalog(src).items():
        opts, schema = schema_of(blk, src, tiers)
        rows.append({
            "name": name,
            "opts": opts,
            "schema": schema,
            "defaults": defaults_of(blk),
            "acp": re.search(r"\bSupportsACP:\s*true", blk) is not None,
            "acp_args": _field_body(blk, "ACPArgs") is not None,
        })
    return rows


# -------------------------------------------------------------------- output
def render(rows, label):
    print("Source: %s   (%d built-in providers)\n" % (label, len(rows)))
    # Provider ids are usually short, but a custom or future one can outgrow a
    # fixed column and shear the rest of the row.
    w = max([12] + [min(24, len(r["name"])) for r in rows])
    hdr = "%-*s %-42s %-28s %s" % (w, "provider", "declared options", "effort values", "notes")
    print(hdr)
    print("-" * len(hdr))
    schemaless, unreadable, with_effort = [], [], []
    for r in rows:
        keys = list(r["opts"])
        unresolved = [k[1:] for k in keys if k.startswith("?")]
        eff = r["opts"].get("effort")
        if eff is None:
            eff_s = "-"
        elif eff["values"]:
            eff_s = " ".join(eff["values"])
        elif eff["open"]:
            eff_s = "(open)"
        else:
            eff_s = "(choices unread)"
        notes = []
        if not keys:
            if r["schema"] == "unreadable":
                unreadable.append(r["name"])
                notes.append("OptionsSchema present but not readable by this reader: "
                             "read profiles.go by hand")
            else:
                schemaless.append(r["name"])
                notes.append("NO schema: option_defaults unusable; on a built-in-derived preset carry the tier via args_append (custom providers: see below)")
        elif not unresolved and "model" not in r["opts"] and "effort" not in r["opts"]:
            notes.append("declares no model/effort option: carry those via args_append on a built-in-derived preset, or a declared options_schema")
        if unresolved:
            notes.append("unresolved helper(s) %s: confirm by hand" % ", ".join(unresolved))
        if eff:
            with_effort.append(r["name"])
            if eff["flags"]:
                notes.append("effort flag: " + eff["flags"])
        for k in ("effort", "model"):
            if k in r["opts"]:
                notes.append("%s %s" % (k, "open" if r["opts"][k]["open"] else "closed"))
        if r["defaults"].get("effort"):
            notes.append("default effort=" + r["defaults"]["effort"])
        if r["acp_args"]:
            notes.append("sets acp_args: args_append won't reach ACP launches")
        elif r["acp"]:
            notes.append("supports ACP")
        print("%-*s %-42s %-28s %s" % (w, r["name"], ", ".join(keys) or "-", eff_s,
                                       "; ".join(notes)))
    print()
    print("Declare effort:  %s" % (", ".join(with_effort) or "none"))
    print("Declare no schema at all:  %s" % (", ".join(schemaless) or "none"))
    if unreadable:
        print("OptionsSchema not readable (treat as unknown, not schema-less):  %s"
              % ", ".join(unreadable))
    print("\n'closed' = a value must be one of the declared choices; 'open' = any value is "
          "passed through to the CLI.\nRows are read from source text; confirm anything "
          "surprising against `gc config show`.\nNote: on a custom (base = \"\") provider, args_append may never "
          "reach the launch — verify with the launched command before relying on it.")


def main():
    if hasattr(signal, "SIGPIPE"):  # exit quietly when piped into head/less
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("profiles_go", nargs="?", help="path to profiles.go")
    ap.add_argument("--gascity-dir", help="path to a gascity checkout")
    ap.add_argument("--commit", help="git commit, tag or branch to fetch from GitHub "
                    "(short sha ok; e.g. 2068171b4ad2, v1.5.1, main)")
    a = ap.parse_args()
    if a.commit:
        url = RAW.format(ref=a.commit)
        try:
            src = urllib.request.urlopen(url, timeout=30).read().decode()
        except Exception as e:  # network blocked, bad ref, ...
            sys.exit("could not fetch %s (%s). Check the ref (a short sha, a release tag "
                     "such as v1.5.1, or main). With no network, download profiles.go for "
                     "your build and pass its path, or use --gascity-dir." % (url, e))
        label = "github gastownhall/gascity @ " + a.commit
    else:
        path = a.profiles_go
        if a.gascity_dir:
            path = os.path.join(a.gascity_dir, "internal", "worker", "builtin", "profiles.go")
        if not path:
            ap.error("give a path, --gascity-dir, or --commit")
        try:
            with open(path, encoding="utf-8") as fh:
                src = fh.read()
        except UnicodeDecodeError as e:
            sys.exit("could not decode %s as UTF-8 (%s). A profiles.go saved in a "
                     "legacy Windows encoding (e.g. cp1252) will not read; re-save it "
                     "as UTF-8, or use --commit instead." % (path, e))
        except OSError as e:
            sys.exit("could not read %s (%s). Pass the path to profiles.go, a gascity "
                     "checkout via --gascity-dir, or use --commit." % (path, e))
        label = path
    try:
        rows = summarize(src)
    except ValueError as e:
        sys.exit("%s: %s — the source looks truncated or is not a complete profiles.go. "
                 "Re-fetch it for your build (--commit <sha-or-tag>) or pass a full copy."
                 % (label, e))
    render(rows, label)


if __name__ == "__main__":
    main()
