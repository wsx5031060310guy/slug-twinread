---
name: slug-twinread
description: >-
  Slugify the same titles with the libraries a project actually uses - python-slugify, Django, npm slugify, @sindresorhus/slugify - or with the heading-anchor generators of MkDocs (Python-Markdown, pymdownx), GitHub and Docusaurus (github-slugger), markdown-it-anchor and VitePress, and see where URL slugs or #anchors differ, come out empty, or collide. Use before migrating a site (Django, WordPress to Next.js and similar) or docs (MkDocs to Docusaurus or VitePress), when README anchor links break on a docs site, when titles are Chinese, Japanese, Korean or other non-Latin text, or before switching or upgrading a slug library.
---

# slug-twinread

Runs the same titles through up to six URL slug functions or seven Markdown heading-anchor generators with their default settings and lines up the results. It flags empty slugs and two different titles that end up with the same slug. It does not decide which result is right.

## When to use

- Before migrating a site from Django or WordPress to Next.js or another JS framework: will article URLs change?
- Before moving docs from MkDocs to Docusaurus or VitePress: which `#anchor` links will break?
- README anchor links work on GitHub but not on the docs site (or the reverse).
- Titles are Chinese, Japanese, Korean, Greek, Cyrillic, Arabic or contain emoji or symbols: these are where libraries disagree most, and where some return an empty slug.
- Switching slug packages, changing the MkDocs `toc` `slugify` setting, or upgrading any of these libraries.

## How to run

```bash
uvx slug-twinread '<title>'
```

- URL slugs are the default mode. For heading anchors add `--mode anchor`, or use `--markdown docs/page.md` to check every ATX heading of a real page (levels, order and repeats are kept, so the ids approximate the page's: the headings are taken out of the page, so anything that depends on the rest of it is lost, for example a heading made of a reference link `# [Go][r]` gets `gor` here but `go` on the real page, where `[r]: /path` is defined).
- Several pages at once: repeat `--markdown` (`--markdown a.md --markdown b.md`, not `--markdown a.md b.md`) or give a folder (`--markdown docs`; needs a version newer than 0.1.2). Folders are searched for `.md` and `.markdown` files, skipping dot folders, `node_modules` and symbolic links. Each file is a page of its own, so repeats and collisions are only looked for within a file.
- To include the JavaScript libraries (slugify, @sindresorhus/slugify, github-slugger, markdown-it-anchor, mdit-vue), either run from a project folder that already has those packages installed (that copy is used first, so you test what the project ships), or run `uvx slug-twinread --install-js` once to install pinned versions into a cache folder. Node.js must be on PATH. Missing ones are listed under `skipped:` with the reason.
- For a migration, compare only the two sides with `--libs`, for example `--libs django,@sindresorhus/slugify` or `--libs python-markdown,mdit-vue`. Names: url `python-slugify`, `django`, `django-unicode`, `slugify`, `slugify-strict`, `@sindresorhus/slugify`; anchor `python-markdown`, `python-markdown-unicode`, `pymdownx`, `pymdownx-lower`, `github-slugger`, `markdown-it-anchor`, `mdit-vue`. The mode follows from the names; do not mix the two groups.
- A list of titles: `--file titles.txt` (one per line) or `--file -` for stdin. Leading and trailing spaces are kept on purpose.
- `--json` for machine-readable output, for example to build an old-to-new mapping.

Quote titles in the shell (`'C++ / C# 範例'`).

## How to read the result

- First lines: tool version, `mode:`, `checked by:` with each library's version (results change between versions), and `skipped:`.
- `SAME <title> <value> from all N`: every available library agrees.
- `DIFF <title> K different results from N`, then one line per distinct value with the libraries that produced it. `""` is an empty slug.
- `note:` lines:
  - `empty slug in ...`: in url mode, those libraries return an empty slug, so the title has no usable URL. In anchor mode, the slug was empty before the generator made it unique: the heading still gets a linkable id (`_1`, `_2` in Python-Markdown, `""` then `-1` in github-slugger), but it says nothing about the title.
  - `Python-Markdown turns an empty slug into _1, _2, ...`: MkDocs' default anchor for that heading is a number by position, and it changes when a heading that also gets a number is added above it (a heading with a normal slug does not shift it).
  - `same slug as "..." in ...`: two different titles collide (in anchor mode, the later heading gets a `_1` or `-1` suffix).
  - `same title as an earlier heading ... in <libraries>`: an exact repeat; the listed generators give this heading a different id than it would get alone (Python generators add `_1`, JS generators add `-1`, so the anchors differ even when the slug rules agree). A generator that reads the two lines differently (`## Foo ##  ` vs `## Foo`) may add no suffix and is not listed.
  - `markdown-it-anchor writes this id percent-encoded`: values are compared after decoding; the note shows the raw id.
  - `Python-Markdown reads the heading text as ...` / `heading text after Markdown: ...`: Markdown parsing changed the heading text before it was slugified.
- `per library:` counts empty slugs and collisions per library across the list.
- Last line: `K of M titles slugged differently.`
- With several files, only titles that need attention are listed, as `DIFF  docs/a.md:12  <title> ...` (file and line); a `SAME` title is listed when it has an empty slug or a collision. Then come the number of files with no differences, the names of files with no headings or that cannot be read, and `F files, D with differences; K of M titles slugged differently.` `--json` has `files` (each with `file`, `status` and its full report, with `line` per title) and `summary`.

Exit codes: `0` everything agrees with no empty slug or collision, `1` some title differs or some library gives an empty slug or a collision (even if all libraries agree on it), `2` fewer than two libraries available (install the Node packages or widen `--libs`; `--json` still lists the inputs, with status `not_compared`), `3` usage error (no titles, a line break in an anchor-mode title, unreadable file, a folder with no Markdown files, no headings in any `--markdown` file, unknown, empty or mixed `--libs` names, or `--install-js` failed). With several files it is the highest code of any file; on `3` for an unreadable file the other files are still reported.

`github-slugger` and `mdit-vue` approximate GitHub/Docusaurus and VitePress (no full build, no GitHub API): inline HTML and `:emoji:` shortcodes in headings may come out differently on the real sites.

## How to fix differences

The tool does not say which library is right: transliterating or keeping non-Latin text are both valid choices. Pick one deliberately, then:

- Before a migration, produce an old-to-new URL mapping (`--json` on the full title list) and add redirects for every changed slug.
- Configure the docs site's slugify explicitly instead of relying on defaults, for example MkDocs `toc` with `slugify: markdown.extensions.toc.slugify_unicode` or `pymdownx.slugs.slugify(case="lower")`, and choose the setting whose results match the target site.
- Give important headings a custom id so their anchors survive tool changes.
- Avoid headings on the same page that differ only in punctuation or case: they collide and get position-dependent suffixes.
- Do not link externally to MkDocs' default `_1`, `_2` anchors; they shift when headings are added.
- After upgrading a slug library, rerun the title list against the old output and keep the `checked by:` line with the result.
