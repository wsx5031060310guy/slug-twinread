# slug-twinread

Give the same list of titles to the slugify functions your backend and frontend actually use, and to the heading-anchor generators of your documentation tools, and see where the URL slugs or `#anchors` differ, where they come out empty, and where two different titles collide.

Moving a site from Django or WordPress to Next.js, or docs from MkDocs to Docusaurus or VitePress, changes the slug function. For English titles that rarely matters. For Chinese, Japanese, Korean, Greek, Cyrillic or Arabic titles, one library transliterates (`tai-wan`), one keeps the characters, one drops them and may return an empty string. Depending on the titles and the two libraries, many article URLs can change; every `#anchor` link that changes from other pages, search results and old READMEs stops pointing at its heading, and nothing fails loudly: the page still loads, it just scrolls to the top. slug-twinread runs every library with its default settings and lines the results up, so you can see the damage before the migration and plan redirects.

It does not decide which result is "right". Transliterating or keeping non-Latin text are both design choices; the tool only shows where they differ.

## Examples

URL slugs (the default mode). Django's default (ASCII) mode keeps only the ASCII it can decompose out of a title (`台灣 AI 工具 2026` becomes `ai-2026`, `café` becomes `cafe`), so a title written only in Chinese or Japanese comes out empty; python-slugify transliterates it, and five of six libraries turn `Hello World!` and `Hello, World` into the same slug:

```console
$ slug-twinread "台灣 AI 工具 2026" "C'est déjà l'été" "Hello World!" "Hello, World" "日本語のタイトル" 2026
slug-twinread 0.1.2
mode: url
checked by: python-slugify 9.2.1, django 6.1.4, django-unicode 6.1.4, slugify 1.6.9, slugify-strict 1.6.9, @sindresorhus/slugify 4.0.1
skipped: none

DIFF  台灣 AI 工具 2026  4 different results from 6
  tai-wan-ai-gong-ju-2026  <- python-slugify
  ai-2026  <- django, slugify-strict, @sindresorhus/slugify
  台灣-ai-工具-2026  <- django-unicode
  AI-2026  <- slugify

DIFF  C'est déjà l'été  4 different results from 6
  c-est-deja-l-ete  <- python-slugify, @sindresorhus/slugify
  cest-deja-lete  <- django, slugify-strict
  cest-déjà-lété  <- django-unicode
  C'est-deja-l'ete  <- slugify

DIFF  Hello World!  2 different results from 6
  hello-world  <- python-slugify, django, django-unicode, slugify-strict, @sindresorhus/slugify
  Hello-World!  <- slugify
  note: same slug as "Hello, World" in python-slugify, django, django-unicode, slugify-strict, @sindresorhus/slugify

DIFF  Hello, World  2 different results from 6
  hello-world  <- python-slugify, django, django-unicode, slugify-strict, @sindresorhus/slugify
  Hello-World  <- slugify
  note: same slug as "Hello World!" in python-slugify, django, django-unicode, slugify-strict, @sindresorhus/slugify

DIFF  日本語のタイトル  3 different results from 6
  ri-ben-yu-notaitoru  <- python-slugify
  ""  <- django, slugify, slugify-strict, @sindresorhus/slugify
  日本語のタイトル  <- django-unicode
  note: empty slug in django, slugify, slugify-strict, @sindresorhus/slugify

SAME  2026  2026 from all 6

per library:
  python-slugify         0 empty, 2 in collisions
  django                 1 empty, 2 in collisions
  django-unicode         0 empty, 2 in collisions
  slugify                1 empty, 0 in collisions
  slugify-strict         1 empty, 2 in collisions
  @sindresorhus/slugify  1 empty, 2 in collisions

5 of 6 titles slugged differently.
```

Heading anchors. Compare just the two sides of a migration with `--libs`: MkDocs' default (`python-markdown`) against GitHub and Docusaurus (`github-slugger`). The Chinese headings get `_1`, `_2` in MkDocs, numbered by position, and a repeated title gets `_1` in one and `-1` in the other:

```console
$ slug-twinread --libs python-markdown,github-slugger 安裝與設定 "API 參考（v2）" "Getting Started" "Getting Started" "**粗體** 標題"
slug-twinread 0.1.2
mode: anchor
checked by: python-markdown 3.11.4, github-slugger 2.0.0
skipped: none

DIFF  安裝與設定  2 different results from 2
  _1  <- python-markdown
  安裝與設定  <- github-slugger
  note: empty slug in python-markdown
  note: Python-Markdown turns an empty slug into _1, _2, ... by position in the document, so this anchor changes when a heading that also gets a number is added above it

DIFF  API 參考（v2）  2 different results from 2
  api-v2  <- python-markdown
  api-參考v2  <- github-slugger

SAME  Getting Started  getting-started from all 2

DIFF  Getting Started  2 different results from 2
  getting-started_1  <- python-markdown
  getting-started-1  <- github-slugger
  note: same title as an earlier heading: the anchor gets a suffix in python-markdown, github-slugger

DIFF  **粗體** 標題  2 different results from 2
  _2  <- python-markdown
  粗體-標題  <- github-slugger
  note: empty slug in python-markdown
  note: Python-Markdown turns an empty slug into _1, _2, ... by position in the document, so this anchor changes when a heading that also gets a number is added above it
  note: heading text after Markdown: "粗體 標題"

per library:
  python-markdown  2 empty, 0 in collisions

4 of 5 titles slugged differently.
```

A whole Markdown page, MkDocs default against VitePress (`mdit-vue`). Headings inside code blocks and the front matter are ignored; heading levels and order are kept, so the anchors approximate the ones the page gets (see `--markdown` limits for what extracting the headings loses):

````console
$ cat docs/install.md
---
title: Install guide
---
# 安裝與設定

## Getting Started

```bash
# not a heading
```

## API 參考（v2）

### Getting Started

## C++ vs C#
$ slug-twinread --markdown docs/install.md --libs python-markdown,mdit-vue
slug-twinread 0.1.2
mode: anchor
checked by: python-markdown 3.11.4, mdit-vue 4.0.0
skipped: none

DIFF  安裝與設定  2 different results from 2
  _1  <- python-markdown
  安裝與設定  <- mdit-vue
  note: empty slug in python-markdown
  note: Python-Markdown turns an empty slug into _1, _2, ... by position in the document, so this anchor changes when a heading that also gets a number is added above it

SAME  Getting Started  getting-started from all 2

DIFF  API 參考（v2）  2 different results from 2
  api-v2  <- python-markdown
  api-參考-v2  <- mdit-vue

DIFF  Getting Started  2 different results from 2
  getting-started_1  <- python-markdown
  getting-started-1  <- mdit-vue
  note: same title as an earlier heading: the anchor gets a suffix in python-markdown, mdit-vue

SAME  C++ vs C#  c-vs-c from all 2
  note: Python-Markdown reads the heading text as "C++ vs C", markdown-it as "C++ vs C#"

per library:
  python-markdown  1 empty, 0 in collisions

3 of 5 titles slugged differently.
````

## Check several files

This needs a version newer than 0.1.2, which checks only the last `--markdown` it is given. Repeat `--markdown` for each file, or give it a folder. Here `docs/index.md` agrees, `docs/install.md` does not, and `docs/notes/draft.md` has no headings:

```text
$ slug-twinread --markdown docs --libs python-markdown,mdit-vue
slug-twinread 0.1.2
mode: anchor
checked by: python-markdown 3.11.4, mdit-vue 4.0.0
skipped: none

docs/install.md: 1 of 2 titles slugged differently
DIFF  docs/install.md:4  安裝與設定  2 different results from 2
  _1  <- python-markdown
  安裝與設定  <- mdit-vue
  note: empty slug in python-markdown
  note: Python-Markdown turns an empty slug into _1, _2, ... by position in the document, so this anchor changes when a heading that also gets a number is added above it

1 file with no differences
1 file with no headings: docs/notes/draft.md
3 files, 1 with differences; 1 of 4 titles slugged differently.
```

- Every file is a page of its own: `Getting Started` in two files does not get a `_1` or `-1`, only a repeat inside one file does.
- Only the titles that need attention are listed, with `file:line`: every `DIFF`, and a `SAME` title when a library gives it an empty slug or a collision (that also makes the exit code 1). The files without any are counted in one line.
- Values are checked in the order given; a file named twice is checked twice. Each `--markdown` takes one value: `--markdown a.md b.md` (or `--markdown *.md`) is a usage error, write `--markdown a.md --markdown b.md` or name the folder.
- In a folder, every `.md` and `.markdown` file (in any letter case) is read, subfolders included, sorted by path. Folders whose name starts with a dot, `node_modules`, and symbolic links to files or folders are skipped. A folder you name yourself is always searched, whatever its name.
- A file without ATX headings is listed and is not an error, unless no file has any. A file that cannot be read or is not UTF-8, or a folder with no Markdown file, is named on stderr and in the report; the other files are still checked and the exit code is 3.
- One file, also when it is the only one in a folder, prints exactly the single-file report.
- Node is started once for all files. If it does not answer within 60 seconds on 3 files, the Node libraries are skipped for the rest.

`--json` prints one object, whose shape differs from the single-file report:

| Field | Content |
|---|---|
| `tool`, `version`, `mode` | Same as in the single-file report. |
| `files` | One entry per file, in order: `file`, `status` and the full single-file report, with the `line` of each title in `inputs`. A file without headings is `{"file": PATH, "status": "no_headings"}`, one that cannot be read `{"file": PATH, "status": "unreadable", "error": REASON}`. |
| `summary` | `files`, then the number of files with each `status`: `same`, `differ` (at least one title differs), `flagged` (no title differs, but some slug is empty or collides), `not_compared` (fewer than 2 libraries), `no_headings`, `unreadable`. `titles` has the totals `inputs`, `differ`, `empty` and `collisions`. `exit_code` is the overall exit code. |

## Install

```console
$ uvx slug-twinread 'Getting Started'
```

or `pip install slug-twinread`. Python 3.12 or newer. The Python libraries (python-slugify, Django, Markdown, pymdown-extensions) are installed as dependencies. The JavaScript libraries need Node.js and the packages themselves, either:

- run slug-twinread from your project folder: the packages installed there are found first, so you check the versions you actually ship, or
- run `slug-twinread --install-js` once to install pinned versions into a cache folder.

If Node or a package is missing, that library is listed under `skipped:` with the reason and the others still run.

## The libraries

Each library runs with its default settings; the only variants are the fixed ones listed here.

`--mode url` (URL slugs; the title string is passed straight to the function):

| Name | What runs | Version shown |
|---|---|---|
| `python-slugify` | `slugify.slugify(s)` | python-slugify |
| `django` | `django.utils.text.slugify(s)` | Django |
| `django-unicode` | `django.utils.text.slugify(s, allow_unicode=True)` | Django |
| `slugify` | npm `slugify(s)` (simov/slugify; keeps case, `'`, `!`, `+` by default) | slugify |
| `slugify-strict` | npm `slugify(s, {lower: true, strict: true})` | slugify |
| `@sindresorhus/slugify` | `slugify(s)` | @sindresorhus/slugify |

`--mode anchor` (Markdown heading anchors; the titles are written as one Markdown document, one `# title` per title, and every generator processes the whole document in order, so repeated titles get their real `_1` / `-1` suffixes):

| Name | Used by | What runs | Version shown |
|---|---|---|---|
| `python-markdown` | MkDocs default | Python-Markdown `toc` extension, default `slugify` | Markdown |
| `python-markdown-unicode` | MkDocs with `slugify: markdown.extensions.toc.slugify_unicode` | `toc` with `slugify_unicode` | Markdown |
| `pymdownx` | MkDocs with `pymdownx.slugs.slugify` | `toc` with `pymdownx.slugs.slugify()` (keeps case) | pymdown-extensions |
| `pymdownx-lower` | the setting Material for MkDocs recommends | `toc` with `pymdownx.slugs.slugify(case="lower")` | pymdown-extensions |
| `github-slugger` | GitHub READMEs, Docusaurus | heading text from markdown-it, one `GithubSlugger` per document | github-slugger |
| `markdown-it-anchor` | sites using markdown-it directly | `markdown-it` + `markdown-it-anchor`, all defaults | markdown-it-anchor |
| `mdit-vue` | VitePress default | `markdown-it-anchor` with `slugify` from `@mdit-vue/shared` | @mdit-vue/shared |

Pinned versions measured for this release: python-slugify 9.2.1, Django 6.1.4, Markdown 3.11.4, pymdown-extensions 14.0, slugify 1.6.9, @sindresorhus/slugify 4.0.1, github-slugger 2.0.0, markdown-it 15.0.3, markdown-it-anchor 10.1.0, @mdit-vue/shared 4.0.0.

## Options

```
slug-twinread TITLE [TITLE ...] [--mode url|anchor] [--file PATH] [--markdown PATH]... [--libs LIST] [--json] [--install-js]
```

- `--mode url|anchor`: compare URL slugs or Markdown heading anchors (see "Which mode" below).
- `--file PATH`: one title per line, `-` for stdin. Only the line ending is removed: leading and trailing spaces are kept, because that is one of the things being tested. Empty lines are skipped; lines with only spaces are kept. Can be combined with TITLE arguments (those come first).
- `--markdown PATH`: take the ATX headings (`#` ... `######`) of a Markdown file, in order (`-` for stdin, at most once), or of every Markdown file in a folder. Can be repeated; see [Check several files](#check-several-files). Cannot be combined with TITLE arguments or `--file`.
- `--libs LIST`: comma-separated libraries to run (an empty name, as in `a,,b` or a trailing comma, is a usage error), for example `--libs python-markdown,github-slugger` to compare just the two sides of a migration.
- `--json`: print the report as UTF-8 JSON, whatever the terminal encoding (raw and decoded values, groups, empty slugs, collisions, single-document ids, heading text, notes, per-library counts).
- `--install-js`: install the Node libraries into the cache folder (see below).

### Which mode

- `--mode` given: that mode. Naming a library of the other mode in `--libs` is a usage error.
- Otherwise, if every name in `--libs` belongs to one mode, that mode (mixing both is a usage error: run them separately).
- Otherwise `--markdown` means `anchor`, and everything else is `url`.

`url` is the default because a URL slug function gets exactly the string you typed. An anchor generator gets the heading text *after* Markdown parsing, which can differ between parsers (Python-Markdown reads `# C++ vs C#` as `C++ vs C`) and depends on the other headings in the page.

### Reading the output

- The header names the mode, every library with its version (`checked by:`), and what was skipped and why.
- `SAME <title> <value> from all N`: every available library produced the same value.
- `DIFF <title> K different results from N`, then one line per distinct value with the libraries that produced it.
- `note:` lines:
  - `empty slug in ...`: the library produced an empty string (in `anchor` mode this is judged before Python-Markdown turns it into `_1`, or github-slugger's second empty slug into `-1`);
  - `Python-Markdown turns an empty slug into _1, _2, ...`: the anchor is a number by position, so it changes when a heading that also gets a number is added above it (a heading with a normal slug does not shift it);
  - `same slug as "..." in ...`: a collision, two different titles giving the same slug. In `url` mode it is shown on both titles; in `anchor` mode only on the later one, which gets a suffix;
  - `same title as an earlier heading: the anchor gets a suffix in ...`: an exact repeat; the listed generators give the heading a different id than it gets alone. A generator that reads the two heading lines differently (`## Foo ##  ` and `## Foo`) may add no suffix and is not listed (not counted as a problem);
  - `markdown-it-anchor writes this id percent-encoded: ...`: the raw id; values are compared after percent-decoding (see below);
  - `Python-Markdown reads the heading text as "...", markdown-it as "..."` and `heading text after Markdown: "..."`: the Markdown parser changed the text before slugifying.
- With two or more titles and any empty slug or collision, `per library:` counts both per library.
- Last line: `K of M titles slugged differently.`

Titles and values with leading or trailing spaces, or invisible characters (Unicode categories Cc and Cf, such as a zero-width space), are shown in double quotes with those characters as `\uXXXX`. An empty value is `""`. JSON always has the raw values.

### How results are compared

- Values are compared exactly: case-sensitive, character by character, no Unicode normalization.
- In `anchor` mode the compared value is the id the heading gets in the whole document. `markdown-it-anchor` percent-encodes non-ASCII characters and many symbols (`安裝` becomes `%E5%AE%89%E8%A3%9D`); its ids are percent-decoded before grouping, so `安裝` lines up with the other generators. The raw value is kept in a note and in JSON. Decoding is for comparing, not a promise that a link works: the browser percent-decodes the URL *fragment*, never the id. A link `#安裝` reaches `id="%E5%AE%89%E8%A3%9D"` because the browser percent-encodes non-ASCII characters in the fragment, but `#c++` does not reach `id="c%2B%2B"`; only `#c%2B%2B` does. Symbols also stay different after decoding: `c++` is not `c-c`. To build a mapping, use the real ids in `results` of `--json`.
- Empty slug: the value is `""` (in `anchor` mode, the slug before the generator makes it unique).
- Collision: two different titles get the same non-empty value from one library. Identical titles are not a collision; in `anchor` mode they are a `repeat`.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | at least 2 libraries available, every title gave the same value everywhere, no empty slug and no collision (repeated titles are fine) |
| 1 | at least 2 libraries available, and some title differs, or some library gave an empty slug, or two titles collide. This is 1 even when all libraries agree on the empty slug or collision |
| 2 | fewer than 2 libraries available, nothing to compare. `--json` still lists every input with the available library's results, with `status` `not_compared` |
| 3 | usage error: no titles, a line break in a title in `anchor` mode, an argument that is not valid UTF-8, unreadable `--file` or `--markdown`, a `--markdown` folder with no Markdown file, no ATX heading in any `--markdown` file, `--markdown -` given twice, `--markdown` combined with TITLE or `--file`, unknown, empty, mismatched or mixed names in `--libs`, or `--install-js` failed |

With several Markdown files, the exit code is the highest code of any file: 3 if one cannot be read (the others are still reported), else 2 if one could not be compared, else 1, else 0. A file without headings does not count.

## --install-js

Installs `slugify@1.6.9 @sindresorhus/slugify@4.0.1 github-slugger@2.0.0 markdown-it@15.0.3 markdown-it-anchor@10.1.0 @mdit-vue/shared@4.0.0` with

```
npm install --prefix <cache> --ignore-scripts --no-audit --no-fund ...
```

into `$XDG_CACHE_HOME/slug-twinread/node` (or `~/.cache/slug-twinread/node`). The command and npm's output go to stderr, so `--install-js --json TITLE` still prints clean JSON on stdout. Packages in the current folder always win over the cache.

## How the anchors are approximated

The tool runs the anchor functions the documentation tools use, not the full builds.

| Generator | What the tool does | Same as the real thing? |
|---|---|---|
| Python four | runs Python-Markdown's real `toc` extension (renders the heading to HTML, strips tags, unescapes entities, slugifies, makes the id unique) | Same as Python-Markdown with only `toc` enabled. MkDocs also enables `attr_list` and others; `{#id}` syntax is out of scope |
| `github-slugger` | renders with markdown-it defaults (CommonMark, `html: false`), takes the `text` and `code_inline` content, passes it to github-slugger | **Approximate.** GitHub renders with cmark-gfm. Known differences: inline HTML (kept as text here, GitHub strips the tags, for example `<kbd>Ctrl</kbd>`), `:emoji:` shortcodes (GitHub replaces them first), GFM autolinks. GitHub's HTML `id` has a `user-content-` prefix, but links use the fragment without it, which is what is compared. On the 34 titles in `tests/titles.txt`, 33 matched the ids GitHub produced for the same file (checked on 2026-12-12); for `🎉🚀✨` github-slugger gives an empty slug and GitHub adds no anchor at all. github-slugger itself differs from GitHub in two known places (both checked against GitHub on 2026-12-14): a Greek capital sigma at the end of a word becomes the final sigma `ς` in github-slugger but `σ` on GitHub (`ΗΣ` gives `ης` and `ησ`, [github-slugger#54](https://github.com/Flet/github-slugger/issues/54)), and the zero-width non-joiner and joiner (U+200C, U+200D) are removed by github-slugger but kept by GitHub ([github-slugger#56](https://github.com/Flet/github-slugger/issues/56)). Docusaurus parses MDX, so it is also an approximation. The tool does not call the GitHub API |
| `markdown-it-anchor` | runs markdown-it with the plugin, all defaults | Same as markdown-it with defaults |
| `mdit-vue` | markdown-it defaults + markdown-it-anchor + `slugify` from `@mdit-vue/shared` | **Approximate VitePress.** VitePress is not installed; it also enables `html: true` and other plugins (emoji shortcodes and more), so headings with HTML or `:emoji:` may differ. The version shown is `@mdit-vue/shared`'s, not VitePress's |

Because the generators get the heading text after Markdown parsing, titles with inline syntax are compared on the parsed text (`**bold** title` becomes `bold title`, `[link](x) text` becomes `link text`). Python-Markdown and markdown-it also read some headings differently: Python-Markdown always treats trailing `#` as a closing sequence (`C++ vs C#` becomes `C++ vs C`; CommonMark needs a space before it), and collapses runs of spaces, including the ideographic space U+3000, into one.

How a browser finds the target follows the HTML standard: it compares the raw fragment with each id, then the percent-decoded fragment. It has not been checked in every browser.

## `--markdown` limits

- Only top-level ATX headings (`#` to `######`, up to three leading spaces). Not read: setext headings (`===` / `---` underlines), HTML headings (`<h2>`), headings inside lists (including indented continuation lines of a list item) or block quotes, lines inside HTML comments and other HTML blocks, MDX components.
- The headings are taken out of the page, so the ids are an approximation: anything that depends on the rest of the page is lost. For example `# [Go][r]` with `[r]: /path` defined further down gets `go` on the real page (with the same Python-Markdown and `toc` settings) but `gor` here, because the reference definition is not in the extracted document.
- Fenced code blocks (`` ``` `` or `~~~`) and YAML front matter at the top of the file are skipped.
- Custom ids (`## Title {#custom-id}`) are not recognised: the `{#custom-id}` is treated as part of the heading text.
- Settings like Docusaurus' `toc_max_heading_level` do not change ids, so they are ignored.
- The file is read as UTF-8 (a BOM is removed); `\r\n` line endings are fine. Line numbers count from the first line of the file, front matter included.
- With several files, headings are never compared across files, because ids only have to be unique within a page.

## Not supported, and why

- Library options other than the fixed variants above: only defaults are compared, because that is what most sites run.
- Judging transliteration (`tai-wan`, `ellenika` vs `ellinika`): a design choice, not a bug.
- WordPress (PHP `sanitize_title`), Hugo, Jekyll (kramdown), Rails `parameterize` and other Next.js slug packages: not in this version.
- Full builds of MkDocs, Docusaurus, VitePress or GitHub: only their anchor functions run (see above).
- Custom anchor syntax, setext headings, HTML headings.
- Fixing URLs or generating a redirect map: the tool reports; use `--json` to build your own mapping.

## Versions change results

Slug libraries change their rules between releases. The `checked by:` line (and `libraries` in JSON) records the version of every library used in that run; keep it with any result you save, and rerun after upgrading.

## Agent skill

`skills/slug-twinread/SKILL.md` is an agent skill file for coding agents: it tells the agent when to run slug-twinread (site or docs migrations, non-Latin titles, switching or upgrading a slug library), how to run it, how to read the result, and how to fix differences without picking a "right" library. Copy the folder into your agent's skills directory.

## License

MIT
