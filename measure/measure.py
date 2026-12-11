"""Measure Python slug and heading-anchor generators on tests/titles.txt.

Usage: python measure.py TITLES_FILE > py.json

URL slugs: each library's slug function on the raw title.
Anchors: the real Python-Markdown `toc` extension (which renders the heading to
HTML, strips tags, unescapes, then calls the slugify function, then makes the
id unique within the document). Three readings per title:
  document - all titles as `# title` headings in one Markdown document, in order
  single   - each title as the only heading of its own document
  base     - the slugify function on the heading text toc extracted (before unique())
  raw      - the slugify function called on the raw title text (no Markdown)
"""

import importlib.metadata as md_meta
import html
import json
import sys

import markdown
from django.utils.text import slugify as django_slugify
from markdown.extensions.toc import slugify as toc_slugify
from markdown.extensions.toc import slugify_unicode as toc_slugify_unicode
from pymdownx.slugs import slugify as pymdownx_slugify
from slugify import slugify as python_slugify


def read_titles(path):
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    return [line.rstrip("\r") for line in lines if line.rstrip("\r") != ""]


def document(titles):
    return "\n\n".join("# " + t for t in titles) + "\n"


def flatten(tokens):
    out = []
    for t in tokens:
        out.append(t)
        out.extend(flatten(t["children"]))
    return out


def toc_ids(src, slug):
    m = markdown.Markdown(extensions=["toc"], extension_configs={"toc": {"slugify": slug}})
    m.convert(src)
    return [t["id"] for t in flatten(m.toc_tokens)], [t["name"] for t in flatten(m.toc_tokens)]


ANCHOR = {
    "python-markdown": toc_slugify,
    "python-markdown-unicode": toc_slugify_unicode,
    "pymdownx": pymdownx_slugify(),
    "pymdownx-lower": pymdownx_slugify(case="lower"),
}

URL = {
    "python-slugify": python_slugify,
    "django": django_slugify,
    "django-unicode": lambda s: django_slugify(s, allow_unicode=True),
}


def main():
    titles = read_titles(sys.argv[1])
    src = document(titles)
    out = {
        "versions": {
            n: md_meta.version(n)
            for n in ("python-slugify", "django", "markdown", "pymdown-extensions")
        },
        "python": sys.version.split()[0],
        "titles": titles,
        "url": {name: [fn(t) for t in titles] for name, fn in URL.items()},
        "anchor": {},
        "toc_text": None,
    }
    for name, fn in ANCHOR.items():
        doc_ids, names = toc_ids(src, fn)
        assert len(doc_ids) == len(titles), (name, len(doc_ids))
        single = [toc_ids(document([t]), fn)[0][0] for t in titles]
        out["anchor"][name] = {
            "document": doc_ids,
            "single": single,
            "raw": [fn(t, "-") for t in titles],
            # slugify() on the heading text toc extracted, before unique() turns "" into "_N"
            "base": [fn(html.unescape(n), "-") for n in names],
        }
        out["toc_text"] = names  # heading text as toc saw it (same for every slugify)
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
