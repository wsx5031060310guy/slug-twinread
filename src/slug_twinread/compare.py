"""Grouping, empty slugs, collisions, notes, per-library counts and the report structure."""

import unicodedata
from urllib.parse import unquote

from .libs import PY_ANCHOR

PERCENT_LIB = "markdown-it-anchor"
NUMBERED_TEXT = (
    "Python-Markdown turns an empty slug into _1, _2, ... by position in the document, "
    "so this anchor changes when a heading that also gets a number is added above it"
)


def _special(c):
    return unicodedata.category(c) in ("Cc", "Cf")


def quote(s):
    """Always quoted: `"` and `\\` escaped, Cc/Cf characters as \\uXXXX (UTF-16 surrogate pairs above U+FFFF)."""
    out = []
    for c in s:
        if c in '"\\':
            out.append("\\" + c)
        elif _special(c):
            o = ord(c)
            if o > 0xFFFF:
                o -= 0x10000
                out.append(f"\\u{0xD800 + (o >> 10):04x}\\u{0xDC00 + (o & 0x3FF):04x}")
            else:
                out.append(f"\\u{o:04x}")
        else:
            out.append(c)
    return '"' + "".join(out) + '"'


def display(s):
    """How a title or value is written in the text output."""
    if s and s == s.strip() and not any(_special(c) for c in s):
        return s
    return quote(s)


def decode(lib, value):
    """The value used for comparing: markdown-it-anchor ids are percent-decoded."""
    if lib != PERCENT_LIB or "%" not in value:
        return value
    try:
        return unquote(value, errors="strict")
    except UnicodeDecodeError:
        return value


def context(names, titles, data):
    """Per-report lookups, computed once: decoded bases, for each non-empty decoded base the
    distinct titles that produce it (title -> first index, in order), and whether each title
    repeats an earlier one."""
    keys = {n: [decode(n, v) for v in data["base"][n]] for n in names}
    index = {}
    for n in names:
        by_key = {}
        for j, key in enumerate(keys[n]):
            if key != "":
                by_key.setdefault(key, {}).setdefault(titles[j], j)
        index[n] = by_key
    seen = set()
    repeat = []
    for t in titles:
        repeat.append(t in seen)
        seen.add(t)
    return {"keys": keys, "index": index, "repeat": repeat}


def _collisions(mode, titles, names, ctx, i):
    """[(libs, with)] for title i: libraries whose base equals a different title's base."""
    by_with = {}
    for n in names:
        key = ctx["keys"][n][i]
        if key == "":
            continue
        others = []
        for title, j in ctx["index"][n].get(key, {}).items():
            if mode == "anchor" and j >= i:
                break
            if title != titles[i]:
                others.append(title)
        if others:
            by_with.setdefault(tuple(others), []).append(n)
    return [{"libs": libs, "with": list(w)} for w, libs in by_with.items()]


def compare_input(mode, titles, i, names, data, ctx=None):
    """Build the report entry for title i. `names` are the available libraries in standard order.
    With fewer than two of them nothing is compared and the status is "not_compared"."""
    if ctx is None:
        ctx = context(names, titles, data)
    title = titles[i]
    results = {n: data["results"][n][i] for n in names}
    keys = {n: decode(n, v) for n, v in results.items()}
    groups = {}
    for n in names:
        groups.setdefault(keys[n], []).append(n)
    base = data["base"]
    empty = [n for n in names if base[n][i] == ""]
    collisions = _collisions(mode, titles, names, ctx, i)

    notes = []
    if empty:
        notes.append({"code": "empty", "text": "empty slug in " + ", ".join(empty)})
        if mode == "anchor" and any(n in PY_ANCHOR for n in empty):
            notes.append({"code": "numbered", "text": NUMBERED_TEXT})
    for c in collisions:
        text = f"same slug as {', '.join(quote(t) for t in c['with'])} in {', '.join(c['libs'])}"
        if mode == "anchor":
            text += ": the anchor gets a suffix"
        notes.append({"code": "collision", "text": text})
    entry = {
        "input": title,
        "status": "not_compared" if len(names) < 2 else "same" if len(groups) == 1 else "differ",
        "results": results,
        "decoded": {n: keys[n] for n in names if keys[n] != results[n]},
        "groups": [{"value": v, "libs": libs} for v, libs in groups.items()],
        "empty": empty,
        "collisions": collisions,
    }
    if mode == "anchor":
        suffixed = [n for n in names if results[n] != data["single"][n][i]]
        if ctx["repeat"][i] and suffixed:
            notes.append(
                {
                    "code": "repeat",
                    "text": "same title as an earlier heading: the anchor gets a suffix in " + ", ".join(suffixed),
                }
            )
        if PERCENT_LIB in entry["decoded"]:
            notes.append(
                {
                    "code": "percent_encoded",
                    "text": f"{PERCENT_LIB} writes this id percent-encoded: {results[PERCENT_LIB]}",
                }
            )
        texts = {k: v[i] for k, v in data.get("heading_text", {}).items()}
        py_text, mdit_text = texts.get("python-markdown"), texts.get("markdown-it")
        if py_text is not None and mdit_text is not None and py_text != mdit_text:
            notes.append(
                {
                    "code": "heading_text",
                    "text": f"Python-Markdown reads the heading text as {quote(py_text)}, markdown-it as {quote(mdit_text)}",
                }
            )
        else:
            if mdit_text is not None and mdit_text != title.strip():
                notes.append({"code": "markdown_text", "text": f"heading text after Markdown: {quote(mdit_text)}"})
        entry["single"] = {n: data["single"][n][i] for n in names}
        entry["heading_text"] = texts
    entry["notes"] = notes
    return entry


def build_report(version, mode, libraries, titles, data):
    """The whole report (also the --json output). `data` comes from libs.run()."""
    names = [lib["name"] for lib in libraries if lib["status"] == "ok"]
    ctx = context(names, titles, data)
    inputs = [compare_input(mode, titles, i, names, data, ctx) for i in range(len(titles))]
    per_library = []
    for n in names:
        per_library.append(
            {
                "name": n,
                "empty": sum(n in e["empty"] for e in inputs),
                "collisions": sum(any(n in c["libs"] for c in e["collisions"]) for e in inputs),
            }
        )
    return {
        "tool": "slug-twinread",
        "version": version,
        "mode": mode,
        "libraries": libraries,
        "inputs": inputs,
        "per_library": per_library,
        "summary": {
            "inputs": len(inputs),
            "differ": sum(e["status"] == "differ" for e in inputs),
            "empty": sum(bool(e["empty"]) for e in inputs),
            "collisions": sum(bool(e["collisions"]) for e in inputs),
        },
    }


# --- several Markdown files ------------------------------------------------------------

# status of a file -> exit code of a run
FILE_CODES = {"same": 0, "differ": 1, "flagged": 1, "not_compared": 2, "no_headings": 0, "unreadable": 3}


def file_status(report):
    """"flagged": the libraries agree on every title, but some slug is empty or collides."""
    s = report["summary"]
    if sum(lib["status"] == "ok" for lib in report["libraries"]) < 2:
        return "not_compared"
    if s["differ"]:
        return "differ"
    return "flagged" if s["empty"] or s["collisions"] else "same"


def build_file_entry(path, report, numbers):
    """The report of one file; `numbers` are the line numbers of its headings."""
    inputs = [{"input": e["input"], "line": n, **e} for e, n in zip(report["inputs"], numbers)]
    return {"file": path, "status": file_status(report), **report, "inputs": inputs}


def build_many_report(version, mode, entries):
    """The --json output for several files. `entries` come from build_file_entry(), or are
    {"file", "status": "no_headings"} or {"file", "status": "unreadable", "error"}."""
    reports = [e["summary"] for e in entries if "summary" in e]
    return {
        "tool": "slug-twinread",
        "version": version,
        "mode": mode,
        "files": entries,
        "summary": {
            "files": len(entries),
            **{status: sum(e["status"] == status for e in entries) for status in FILE_CODES},
            "titles": {k: sum(r[k] for r in reports) for k in ("inputs", "differ", "empty", "collisions")},
            "exit_code": max(FILE_CODES[e["status"]] for e in entries),
        },
    }
