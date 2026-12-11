"""Merge py.json and js.json into tests/expected.json and print a data summary.

Usage: python combine.py py.json js.json ../tests/expected.json > summary.md
"""

import html
import json
import sys
from collections import defaultdict
from urllib.parse import unquote

URL_ORDER = ["python-slugify", "django", "django-unicode", "slugify", "slugify-strict", "@sindresorhus/slugify"]
ANCHOR_ORDER = ["python-markdown", "python-markdown-unicode", "pymdownx", "pymdownx-lower",
                "github-slugger", "markdown-it-anchor", "mdit-vue"]
PERCENT = {"markdown-it-anchor"}


def key(lib, v):
    return unquote(v, errors="strict") if lib in PERCENT else v


def collisions(titles, values):
    groups = defaultdict(list)
    for t, v in zip(titles, values):
        if v != "" and t not in groups[v]:
            groups[v].append(t)
    return {v: ts for v, ts in groups.items() if len(ts) > 1}


def summarize(titles, table, order, decode):
    n = len(titles)
    differ = differ_strict = 0
    differ_titles = []
    for i in range(n):
        strict = {table[l][i] for l in order}
        dec = {key(l, table[l][i]) if decode else table[l][i] for l in order}
        differ_strict += len(strict) > 1
        if len(dec) > 1:
            differ += 1
            differ_titles.append(titles[i])
    return differ, differ_strict, differ_titles


def main():
    py = json.load(open(sys.argv[1], encoding="utf-8"))
    js = json.load(open(sys.argv[2], encoding="utf-8"))
    assert py["titles"] == js["titles"]
    titles = py["titles"]
    anchor = {**py["anchor"], **js["anchor"]}
    for lib in js["anchor"]:
        anchor[lib]["base"] = anchor[lib]["single"]
    expected = {
        "measured": "2026-12-11",
        "python": py["python"],
        "node": js["node"],
        "versions": {**py["versions"], **js["versions"]},
        "titles": titles,
        "heading_text": {"python-markdown": [html.unescape(t) for t in py["toc_text"]], "markdown-it": js["heading_text"]},
        "url": {lib: {**py["url"], **js["url"]}[lib] for lib in URL_ORDER},
        "anchor": {lib: {k: anchor[lib][k] for k in ("document", "single", "base", "raw")} for lib in ANCHOR_ORDER},
    }
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        json.dump(expected, f, ensure_ascii=False, indent=1)
        f.write("\n")

    n = len(titles)
    uniq = len(set(titles))
    print(f"titles: {n} lines, {uniq} distinct\n")

    url = expected["url"]
    d, ds, dt = summarize(titles, url, URL_ORDER, False)
    print(f"## url: {d}/{n} titles differ; same: {[t for t in titles if t not in dt]}")
    for lib in URL_ORDER:
        empt = [t for t, v in zip(titles, url[lib]) if v == ""]
        print(f"- {lib}: empty {len(empt)} {empt}")
    for lib in URL_ORDER:
        for v, ts in collisions(titles, url[lib]).items():
            print(f"- collision {lib}: {v!r} <- {ts}")
    for lib in URL_ORDER:
        print(f"- {lib}: distinct non-empty slugs {len({v for v in url[lib] if v})} of {uniq} distinct titles")

    for reading in ("document", "single"):
        tab = {l: anchor[l][reading] for l in ANCHOR_ORDER}
        d, ds, dt = summarize(titles, tab, ANCHOR_ORDER, True)
        print(f"\n## anchor/{reading}: {d}/{n} differ after percent-decoding, {ds}/{n} differ as exact strings; same: {[t for t in titles if t not in dt]}")
    # without markdown-it-anchor and the case-preserving pymdownx default
    core = ["python-markdown", "python-markdown-unicode", "pymdownx-lower", "github-slugger", "mdit-vue"]
    d, _, _ = summarize(titles, {l: anchor[l]["document"] for l in core}, core, False)
    print(f"- document, only {core}: {d}/{n} differ")
    d, _, _ = summarize(titles, {l: anchor[l]["document"] for l in ["python-markdown-unicode", "pymdownx-lower", "github-slugger"]},
                        ["python-markdown-unicode", "pymdownx-lower", "github-slugger"], False)
    print(f"- document, only md-unicode/pymdownx-lower/github-slugger: {d}/{n} differ")
    for lib in ANCHOR_ORDER:
        empt = [t for t, v in zip(titles, anchor[lib]["base"]) if v == ""]
        print(f"- {lib}: empty base {len(empt)} {empt}; ids {[anchor[lib]['document'][i] for i, v in enumerate(anchor[lib]['base']) if v == '']}")
    for lib in ANCHOR_ORDER:
        for v, ts in collisions(titles, [key(lib, x) for x in anchor[lib]["base"]]).items():
            ids = [anchor[lib]["document"][i] for i, t in enumerate(titles) if key(lib, anchor[lib]["base"][i]) == v]
            print(f"- collision {lib}: {v!r} <- {ts} -> document ids {ids}")
    for lib in ANCHOR_ORDER:
        changed = [(titles[i], anchor[lib]["single"][i], anchor[lib]["document"][i]) for i in range(n)
                   if anchor[lib]["single"][i] != anchor[lib]["document"][i]]
        print(f"- {lib}: document != single for {len(changed)}: {changed}")
    md_inline = [i for i, t in enumerate(titles) if any(c in t for c in "`*[")]
    for lib in ANCHOR_ORDER:
        diff = [(titles[i], anchor[lib]["raw"][i], anchor[lib]["single"][i]) for i in range(n)
                if anchor[lib]["raw"][i] != anchor[lib]["single"][i]]
        print(f"- {lib}: raw != single for {len(diff)}: {diff}")
    print("\n## heading text differences (python-markdown toc vs markdown-it)")
    for t, a, b in zip(titles, py["toc_text"], js["heading_text"]):
        if a != b:
            print(f"- {t!r}: toc={a!r} markdown-it={b!r}")


if __name__ == "__main__":
    main()
