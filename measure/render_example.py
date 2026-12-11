"""Throwaway renderer: turns measured py.json + js.json into the text output
proposed in SPEC.md, so the SPEC example uses real values. Not the tool.

Usage: python render_example.py url|anchor py.json js.json
       python render_example.py pairs ../tests/expected.json
"""

import html
import json
import sys
import unicodedata
from collections import defaultdict
from urllib.parse import unquote

URL_ORDER = ["python-slugify", "django", "django-unicode", "slugify", "slugify-strict", "@sindresorhus/slugify"]
ANCHOR_ORDER = ["python-markdown", "python-markdown-unicode", "pymdownx", "pymdownx-lower",
                "github-slugger", "markdown-it-anchor", "mdit-vue"]
PY_TOC = {"python-markdown", "python-markdown-unicode", "pymdownx", "pymdownx-lower"}
VERSION_OF = {"python-slugify": "python-slugify", "django": "django", "django-unicode": "django",
              "slugify": "slugify", "slugify-strict": "slugify", "@sindresorhus/slugify": "@sindresorhus/slugify",
              "python-markdown": "markdown", "python-markdown-unicode": "markdown", "pymdownx": "pymdown-extensions",
              "pymdownx-lower": "pymdown-extensions", "github-slugger": "github-slugger",
              "markdown-it-anchor": "markdown-it-anchor", "mdit-vue": "@mdit-vue/shared"}


def show(s):
    if s == "":
        return '""'
    if s != s.strip() or any(unicodedata.category(c) in ("Cc", "Cf") for c in s):
        out = "".join(f"\\u{ord(c):04x}" if unicodedata.category(c) in ("Cc", "Cf")
                      else ("\\" + c if c in '"\\' else c) for c in s)
        return f'"{out}"'
    return s


def q(s):
    return '"' + s + '"'


def render(mode, py, js):
    titles = py["titles"]
    versions = {**py["versions"], **js["versions"]}
    if mode == "url":
        order = URL_ORDER
        res = {**py["url"], **js["url"]}
        base = res
        anchor = None
    else:
        order = ANCHOR_ORDER
        anchor = {**py["anchor"], **js["anchor"]}
        res = {l: anchor[l]["document"] for l in order}
        base = {l: anchor[l].get("base", anchor[l]["single"]) for l in order}
    out = ["slug-twinread 0.1.0", f"mode: {mode}",
           "checked by: " + ", ".join(f"{l} {versions[VERSION_OF[l]]}" for l in order), "skipped: none", ""]
    differ = 0
    empty_count = defaultdict(int)
    coll_count = defaultdict(int)
    for i, t in enumerate(titles):
        key = {l: (unquote(res[l][i]) if l == "markdown-it-anchor" else res[l][i]) for l in order}
        groups = {}
        for l in order:
            groups.setdefault(key[l], []).append(l)
        notes = []
        empties = [l for l in order if base[l][i] == ""]
        for l in empties:
            empty_count[l] += 1
        if empties:
            notes.append(f"empty slug in {', '.join(empties)}")
            if mode == "anchor" and any(l in PY_TOC for l in empties):
                notes.append("Python-Markdown turns an empty slug into _1, _2, ... by position in the document, so a heading added above it changes this anchor")
        # collisions: same non-empty base as a different title
        coll = defaultdict(list)
        repeat = []
        for l in order:
            bk = unquote(base[l][i]) if l == "markdown-it-anchor" else base[l][i]
            if bk == "":
                continue
            rng = range(i) if mode == "anchor" else range(len(titles))
            others = []
            for j in rng:
                if j == i:
                    continue
                bj = unquote(base[l][j]) if l == "markdown-it-anchor" else base[l][j]
                if bj == bk:
                    if titles[j] == t:
                        if mode == "anchor" and l not in repeat:
                            repeat.append(l)
                    elif titles[j] not in others:
                        others.append(titles[j])
            if others:
                coll[tuple(others)].append(l)
                coll_count[l] += 1
        for others, libs in coll.items():
            tail = ": the anchor gets a suffix" if mode == "anchor" else ""
            notes.append(f"same slug as {', '.join(q(o) for o in others)} in {', '.join(libs)}{tail}")
        if repeat:
            notes.append(f"same title as an earlier heading: the anchor gets a suffix in {', '.join(repeat)}")
        if mode == "anchor":
            enc = res["markdown-it-anchor"][i]
            if unquote(enc) != enc:
                notes.append(f"markdown-it-anchor writes this id percent-encoded: {enc}")
            pt = html.unescape(py["toc_text"][i])
            jt = js["heading_text"][i]
            if pt != jt:
                notes.append(f"Python-Markdown reads the heading text as {q(pt)}, markdown-it as {q(jt)}")
            elif jt != t.strip():
                notes.append(f"heading text after Markdown: {q(jt)}")
        if len(groups) == 1:
            out.append(f"SAME  {show(t)}  {show(next(iter(groups)))} from all {len(order)}")
        else:
            differ += 1
            out.append(f"DIFF  {show(t)}  {len(groups)} different results from {len(order)}")
            for v, libs in groups.items():
                out.append(f"  {show(v)}  <- {', '.join(libs)}")
        out += [f"  note: {n}" for n in notes]
        out.append("")
    if len(titles) >= 2 and (empty_count or coll_count):
        out.append("per library:")
        w = max(len(l) for l in order)
        for l in order:
            if empty_count[l] or coll_count[l]:
                out.append(f"  {l.ljust(w)}  {empty_count[l]} empty, {coll_count[l]} in collisions")
        out.append("")
    out.append(f"{differ} of {len(titles)} titles slugged differently.")
    return "\n".join(out)


def pairs(exp):
    titles = exp["titles"]
    n = len(titles)
    for mode, order, get in (("url", URL_ORDER, lambda l: exp["url"][l]),
                             ("anchor document", ANCHOR_ORDER, lambda l: [unquote(v) if l == "markdown-it-anchor" else v for v in exp["anchor"][l]["document"]])):
        print(f"\n{mode}: titles with identical result, per pair (of {n})")
        print("| | " + " | ".join(order) + " |")
        print("|---" * (len(order) + 1) + "|")
        for a in order:
            row = []
            for b in order:
                row.append("—" if a == b else str(sum(x == y for x, y in zip(get(a), get(b)))))
            print(f"| {a} | " + " | ".join(row) + " |")


if __name__ == "__main__":
    if sys.argv[1] == "pairs":
        pairs(json.load(open(sys.argv[2], encoding="utf-8")))
    else:
        print(render(sys.argv[1], json.load(open(sys.argv[2], encoding="utf-8")), json.load(open(sys.argv[3], encoding="utf-8"))))
