# slug-twinread v1 Specification (2026-12-11)

## One-Line Summary

Pass the same list of titles to the slugify functions actually used in frontend and backend code, as well as the heading anchor generators of documentation tools, run each once with its default settings, and list where the resulting URL segments or `#anchor` fragments differ—specifically highlighting "became an empty string" and "two different titles collided into the same result".

Users: teams migrating a website from Django/WordPress to a JS framework such as Next.js (Chinese and Japanese article URLs change in bulk); teams migrating documentation from MkDocs to Docusaurus or VitePress (`#anchor` links for Chinese headings break in bulk); projects whose README anchor links work on GitHub but break on the documentation site; and coding agents writing code for them. The tool does not judge which result is "right"—whether to transliterate to pinyin or keep Chinese characters is a design choice—it only lays out the differences.

## Scope

**In scope:**
- Command `slug-twinread TITLE [TITLE ...]`, with options:
  - `--mode url|anchor`: compare URL slugs (`url`) or Markdown heading anchors (`anchor`). See "Mode" below for default rules.
  - `--file PATH`: one title per line; `-` means stdin. Strip a single trailing line ending per line (`\n` or `\r\n`; keep the last entry as-is if it has no trailing line ending; do not remove `\r` inside the data), and do not strip other whitespace (leading/trailing whitespace is itself a test case); skip empty lines (length-0 lines; keep whitespace-only lines). Can be combined with positional arguments (positional arguments come first).
  - `--markdown PATH`: read a Markdown file, extract only ATX headings (lines starting with `#`), and use them in file order as the title list (`-` means stdin, at most once). Can be repeated, and PATH can be a folder; see "Several Markdown files" below. See "`--markdown`" below for rules and limitations. Cannot be combined with positional arguments or `--file` (combining them exits with code 3).
  - `--libs LIST`: comma-separated, run only the specified libraries (leading/trailing whitespace around names is trimmed; empty names such as `a,,b`, a trailing comma, or whitespace-only fields exit with code 3). Typical usage is comparing only the two libraries before and after a migration, e.g. `--libs python-markdown,github-slugger`.
  - `--json`
  - `--install-js`: install the Node libraries into the cache directory (see below).
- Two groups of libraries with fixed names and order (referred to below as "canonical order"):
  - `url`: `python-slugify`, `django`, `django-unicode`, `slugify`, `slugify-strict`, `@sindresorhus/slugify`
  - `anchor`: `python-markdown`, `python-markdown-unicode`, `pymdownx`, `pymdownx-lower`, `github-slugger`, `markdown-it-anchor`, `mdit-vue`
- Highlight: empty strings, and two different titles producing the same result within the same library (collisions); anchor generators that automatically append `-1`/`_1` are presented with their actual results when processing a document sequentially.
- Output must include the version of each library for that run, because version updates can change results.

**Out of scope (v1):**
- Custom options for individual libraries (only compare defaults, plus the fixed variants listed in this spec: Django `allow_unicode=True`, npm slugify `lower`+`strict`, pymdownx `case="lower"`).
- Judging whether pinyin transliteration (`tai-wan`) or romanization (`ellenika` vs. `ellinika`) is right or wrong.
- WordPress (PHP `sanitize_title`), Hugo, Jekyll (kramdown), Rails `parameterize`, and other slug packages in the Next.js ecosystem.
- Actually running full builds of MkDocs, Docusaurus, VitePress, or GitHub (only run the anchor functions they use; see "Anchor approximations and limitations").
- Custom anchor syntax (`## Heading {#custom-id}`), setext headings, HTML headings.
- MCP server, automatic URL rewriting, redirect table generation.

## Package

- PyPI name `slug-twinread`; import name `slug_twinread`; command `slug-twinread`.
- `src/` layout, Python `>=3.12` (Django 6 requires 3.12 or higher). Runtime dependencies are only `python-slugify`, `django`, `markdown`, and `pymdown-extensions`; everything else uses only the standard library.
- Managed with uv: `uv run pytest` must run directly. Acceptance values were measured with versions pinned via `[tool.uv] constraint-dependencies`: `python-slugify==9.2.1`, `django==6.1.4`, `markdown==3.11.4`, `pymdown-extensions==13.1.2`.
- The version number is written only in `pyproject.toml` (`0.1.0`). `__version__` is read using `importlib.metadata.version("slug-twinread")`.
- Files (following email-twinread):
  - `src/slug_twinread/libs.py`: adapters for the thirteen libraries, availability and version detection, `--install-js`.
  - `src/slug_twinread/js_runner.js`: Node-side script (distributed as package data).
  - `src/slug_twinread/markdown_input.py`: `--markdown` folder search, heading extraction and document assembly.
  - `src/slug_twinread/compare.py`: grouping, notes, collisions, per-library statistics, report data structures.
  - `src/slug_twinread/cli.py`: argparse, text and JSON output, exit codes.
  - `src/slug_twinread/__init__.py`
- Pre-prepared files (do not modify):
  - `tests/titles.txt`: 34 title lines (33 distinct titles; `Getting Started` appears twice).
  - `tests/expected.json`: measured on 2026-12-11 (Python 3.12.13 and 3.13.13 gave identical results; Node v24.16.0), containing every title × every library result; anchor libraries have four views: `document`, `single`, `base`, and `raw` (see the `expected.json` description after "JSON (`--json`)").
  - `measure/`: scripts that generated `expected.json` (`measure.py`, `measure.js`, `combine.py`) and `package.json`.
- To add (during implementation): `tests/package.json`, `tests/package-lock.json`, pinning the test Node libraries to the versions listed under `--install-js` below, installed with `npm ci --prefix tests --ignore-scripts`; `.github/workflows/test.yml`, `publish.yml`, `LICENSE`, `.gitignore` following the template.

## Mode

- If `--mode` is given, use it as specified.
- If `--mode` is not given:
  1. If `--libs` is given and all names belong to the same group → use that group. If names span both groups → exit code 3, message `--libs mixes url and anchor libraries; run them separately`.
  2. Otherwise, if `--markdown` is given → `anchor`.
  3. Otherwise → `url`.
- If `--mode` is given and `--libs` contains a name from the other group → exit code 3, verbatim message `<name> is a url library; use --mode url` or `<name> is an anchor library; use --mode anchor`.
- In `anchor` mode, if a title from positional arguments or `--file` contains a line break (`\n` or `\r`) → exit code 3, message `title <N> contains a line break; anchor mode needs single-line titles` (N is 1-indexed). Each title is written as a single line `# <title>`, so a line break would split it into a paragraph or another heading. `url` mode processes the raw string as-is.

**Why default to `url`:** In measurements, URL slug functions receive the raw string directly, so the input maps one-to-one to what the library receives; anchor generators receive "heading text after Markdown parsing", where the same line of text can be read differently by different parsers (in 5 out of 34 titles, Python-Markdown and markdown-it read different heading text—for example, `C++ vs C#` becomes `C++ vs C` in Python-Markdown), and anchors depend on heading order (duplicate headings get numbered). When a user passes just a single title, `url` is the least surprising; when reading a Markdown file, `anchor` is natural.

## Libraries

Each library produces one **result** per title (a string, which may be empty). Availability is checked for each library first: if available, attach `version`; if unavailable, mark as `skipped` with a `reason`. The four Python libraries are required dependencies and are marked `skipped` only if import fails.

### `url` (URL slugs): raw string passed directly to the function

| Name | How it is computed | Version |
|---|---|---|
| `python-slugify` | `slugify.slugify(s)` | `importlib.metadata.version("python-slugify")` |
| `django` | `django.utils.text.slugify(s)` (does not require `settings.configure`) | `importlib.metadata.version("django")` |
| `django-unicode` | `django.utils.text.slugify(s, allow_unicode=True)` | Same as above |
| `slugify` | Node: `require("slugify")(s)` (simov/slugify; by default does not lowercase and keeps `'`, `!`, `+`) | Library's `package.json` |
| `slugify-strict` | Node: `require("slugify")(s, {lower: true, strict: true})` | Same as above |
| `@sindresorhus/slugify` | Node: ESM, `(await import(pathToFileURL(resolved))).default(s)` | Same as above |

### `anchor` (heading anchors): entire list treated as one Markdown document

First assemble the titles into a document: write each title as `# ` + title (in `--markdown` mode, preserve the original number of `#`), separated by one blank line (`"\n\n".join(...) + "\n"`). Each generator processes the **entire document** once in order and extracts each heading's `id`; this is the result used for comparison (the `_1` and `-1` suffixes on duplicate headings are real behavior). Also compute each title individually as a document containing only that title (`single`), and include it in JSON for reference.

| Name | Used by | How it is computed | Version |
|---|---|---|---|
| `python-markdown` | MkDocs default | `markdown.Markdown(extensions=["toc"])`, after `convert(doc)` flatten `md.toc_tokens` (including `children`) in order and take `id` | `markdown` version |
| `python-markdown-unicode` | MkDocs with `slugify: markdown.extensions.toc.slugify_unicode` | Same as above, `extension_configs={"toc": {"slugify": slugify_unicode}}` | Same as above |
| `pymdownx` | MkDocs with `pymdownx.slugs.slugify` | Same as above, `slugify=pymdownx.slugs.slugify()` (default `case="none"`, **does not lowercase**) | `pymdown-extensions` version |
| `pymdownx-lower` | Recommended setting in Material for MkDocs docs | Same as above, `slugify=pymdownx.slugs.slugify(case="lower")` | Same as above |
| `github-slugger` | GitHub README, Docusaurus | Node: parse the document with `new MarkdownIt()`; for the `inline` token following each `heading_open`, concatenate the `content` of `text` and `code_inline` tokens in its children as the heading text; share one `new GithubSlugger()` across the whole document and call `slug(text)` in order | `github-slugger` version |
| `markdown-it-anchor` | Sites using markdown-it directly | Node: `new MarkdownIt().use(anchor)` (all defaults), after `parse` read the `id` attribute of each `heading_open` | `markdown-it-anchor` version |
| `mdit-vue` | VitePress default | Node: `new MarkdownIt().use(anchor, {slugify})`, with `slugify` from `@mdit-vue/shared` (ESM) | `@mdit-vue/shared` version |

`github-slugger`, `markdown-it-anchor`, and `mdit-vue` also require `markdown-it`; when `markdown-it` cannot be found, these three are skipped with reason `not installed: markdown-it (run slug-twinread --install-js, or run from a project that has it)`.

**Each title's `base` (for detecting empty strings and collisions):**
- Four Python libraries: `slugify_fn(html.unescape(token["name"]), "-")`, where `token` is the corresponding entry in `toc_tokens`. Python-Markdown's `unique()` turns empty strings into `_1`, `_2`, ..., so `id` does not reveal that it was empty; `base` must be checked.
- Three Node libraries: the result computed individually (`single`).

### Whether to include `@mdit-vue/shared`: yes, named `mdit-vue`

Reasons (12-11 measurement, 34 titles, full document):
1. It is VitePress's default anchor slugify and the other side of the "migrating docs from MkDocs to VitePress" scenario; without it, the tool cannot answer "how many anchors break when migrating to VitePress".
2. Its results differ substantially from other generators and cannot be substituted by another: compared with `markdown-it-anchor` default, only 14 match (after decoding), 16 match `github-slugger`, and 16 match `python-markdown-unicode`. Its distinctive behaviors include: NFKD normalization stripping diacritics while keeping CJK characters (`C'est déjà l'été` → `c-est-deja-l-ete`), keeping emoji (`🎉🚀✨` → `🎉🚀✨`), prepending an underscore to leading digits (`2026` → `_2026`), converting fullwidth alphanumeric characters to halfwidth (`ＡＰＩ　設定１２３` → `api-設定123`), and turning parentheses into hyphens (`API 參考（v2）` → `api-參考-v2`).
3. Low cost: one extra npm package (plus `@mdit-vue/types` that it pulls in), and `markdown-it` is installed anyway.

Limitations (document in README): the tool does not install VitePress; it only reproduces the combination "markdown-it default + markdown-it-anchor + @mdit-vue/shared slugify". VitePress additionally enables `html: true` and other plugins (emoji shortcodes, etc.), so results may differ when headings contain HTML or `:emoji:` shortcodes. The version column displays the version of `@mdit-vue/shared`, not VitePress.

### Anchor approximations and limitations

| Generator | Tool approach | Matches real environment? |
|---|---|---|
| Four Python libraries | Actually runs Python-Markdown's `toc` extension (renders the heading to HTML, strips tags, unescapes entities, slugifies, then calls `unique()`) | Matches Python-Markdown with only `toc` enabled. MkDocs also enables extensions such as `attr_list` by default; syntax like `{#id}` is out of scope |
| `github-slugger` | Renders with markdown-it default settings (CommonMark, `html: false`), extracts `text` and `code_inline` text, and passes it to github-slugger | **Approximate**. GitHub renders with cmark-gfm before extracting heading text. Known differences: inline HTML (the tool treats it as plain text; GitHub strips tags, e.g. `<kbd>Ctrl</kbd>`), `:emoji:` shortcodes (GitHub replaces them with emoji first), GFM autolinks. GitHub's HTML `id` has a `user-content-` prefix, but URL fragments omit the prefix and the tool compares fragments. Docusaurus parses with MDX, so it is likewise approximate |
| `markdown-it-anchor` | Actually runs markdown-it + plugin, all defaults | Matches markdown-it with all defaults |
| `mdit-vue` | See previous section | Approximate for VitePress |

Differences caused by Markdown parsing in measurements (12-11):
- Inline syntax: for the three titles `Use \`npm install\` first`, `**粗體** 標題`, and `[連結](x) 說明`, each generator receives the parsed text (`Use npm install first`, `粗體 標題`, `連結 說明`). If the raw string were passed directly to the slug function (`raw`), `[連結](x) 說明` would differ in all 7 generators (for example, `github-slugger` would produce `連結x-說明`, whereas the actual result is `連結-說明`). This is why the tool always assembles a Markdown document first in `anchor` mode.
- Python-Markdown and markdown-it read different heading text for 5 titles: Python-Markdown treats any trailing `#` at the end of a line as a closing marker (`C++ vs C#` → `C++ vs C`; CommonMark requires preceding whitespace), collapses consecutive whitespace and fullwidth space U+3000 into a single ASCII space (`ＡＰＩ　設定１２３`, `  spaces  and--dashes  `), and stores `&` in toc `name` as `&amp;` (unescaped before slugifying, so it does not affect the result).

## Comparison

Each title is compared separately, considering only available libraries (skipped ones are excluded).

1. **Comparison value**: in `url` mode, the function's result string. In `anchor` mode, the `id` in the full document; `markdown-it-anchor`'s value is percent-decoded first (`urllib.parse.unquote(v, errors="strict")`, UTF-8), while other libraries' values are not decoded (they do not output percent-encoding).
2. **Grouping**: libraries with identical comparison values (case-sensitive, character-by-character comparison, no Unicode normalization) form one group. One group is `same`; two or more groups is `differ`.
3. **Empty string**: in `url` mode, the result is `""`; in `anchor` mode, `base` is `""` (Python-Markdown displays `_N`, and github-slugger displays `-1` for the second empty one; both count as empty).
4. **Collision**: within the same library, two **different** inputs (unequal strings) produce the same non-empty comparison value (in `anchor` mode, compare using `base`, decoding `markdown-it-anchor` first as above).
   - `url` mode is symmetric: each title lists the other titles it collides with (in input order, without duplicates).
   - `anchor` mode marks only the later occurrence (the earlier one gets the clean id; later ones get a suffix).
   - Identical titles appearing multiple times: not marked in `url` mode; marked as `repeat` in `anchor` mode (generators append a number).
   - Empty strings do not count as collisions (all empty strings inherently collide with each other and are already flagged as "empty").
5. **Presentation of percent-encoding**: grouping and text output use the decoded value, with an additional note line showing the raw encoded value. Reason: decoding is only for grouping and does not guarantee that a link will work. When resolving a fragment target under the HTML spec, the browser first matches the raw fragment against `id`, and if not found, matches the percent-decoded **fragment** (`id` itself is not decoded); a link like `#安裝與設定` gets encoded by the browser to `%E5...`, so it matches `id="%E5%AE%89%E8%A3%9D%E8%88%87%E8%A8%AD%E5%AE%9A"`, whereas `#c++` cannot find `id="c%2B%2B"` (only `#c%2B%2B` finds it). README must explain: use the real id in JSON `results` when building a mapping table. Symbols like `+`, `,`, and `&` behave differently: `markdown-it-anchor` encodes `C++` as `c%2B%2B`, which decodes to `c++`, still different from other generators' `c-c`, so it is still placed in a separate group. JSON keeps both the raw value and the decoded value.

### Notes

All applicable notes are listed in the order of the table below (including on `same`, since empty-string titles are often empty across all libraries).

| Code | Mode | Condition | Message |
|---|---|---|---|
| `empty` | Both | At least one library has an empty string | `empty slug in <libraries, canonical order>` |
| `numbered` | anchor | At least one of the four Python libraries is in `empty` | `Python-Markdown turns an empty slug into _1, _2, ... by position in the document, so this anchor changes when a heading that also gets a number is added above it` |
| `collision` | Both | Collision; libraries colliding with the same set of other titles are merged into one line, ordered by the first library in canonical order | url: `same slug as "<title>", "<title>" in <libraries>`; anchor: same plus `: the anchor gets a suffix` |
| `repeat` | anchor | An identical title appeared earlier, and at least one library's `id` in the full document differs from its `single` result | `same title as an earlier heading: the anchor gets a suffix in <libraries where id differs from single, canonical order>` (`## Foo ##  ` and `## Foo`, which both display as `Foo`, are read as different text by Python-Markdown and do not get numbered, so it is not listed) |
| `percent_encoded` | anchor | `markdown-it-anchor`'s raw value differs from its decoded value | `markdown-it-anchor writes this id percent-encoded: <raw value>` |
| `heading_text` | anchor | Heading text read by Python-Markdown (`html.unescape(token["name"])`) differs from markdown-it | `Python-Markdown reads the heading text as "<text>", markdown-it as "<text>"` |
| `markdown_text` | anchor | Previous note does not hold, and markdown-it ran (has its heading text) and it differs from `title.strip()`; does not appear when running only Python generators | `heading text after Markdown: "<text>"` |

### Per-library statistics

Printed only when there are at least 2 titles and at least one empty string or collision. One line per library with any empty string or collision (in canonical order): count of empty-string titles, and count of titles involved in collisions (in `url` mode, both sides are counted; in `anchor` mode, only the later occurrence is counted).

## Exit Codes

| Code | Meaning |
|---|---|
| 0 | At least 2 libraries available, every title is `same`, and there are no empty strings and no collisions (`repeat` does not count as an issue) |
| 1 | At least 2 libraries available, and at least one title is `differ`, or there is an empty string, or there is a collision |
| 2 | Fewer than 2 libraries available; cannot compare |
| 3 | Argument error: no titles (and no `--install-js`), a title in `anchor` mode contains a line break, a command-line argument is not valid UTF-8, `--libs` contains an empty name, `--file` or `--markdown` cannot be read, a `--markdown` folder contains no Markdown file, no `--markdown` file contains an ATX heading, `--markdown -` is given twice, `--markdown` is combined with positional arguments or `--file`, `--libs` contains an unrecognized name or mismatches the mode or mixes both groups, or `--install-js` fails. argparse errors must also return 3, not 2 |

With several Markdown files, the exit code is the most severe code of any file, in the order 3, 2, 1, 0: a file that cannot be read (or a folder without Markdown files) is 3, a file with fewer than 2 available libraries is 2, a file with a difference, an empty string or a collision is 1. A file without headings does not raise the code. If no file has headings, the code is 3 and nothing is compared.

## `--markdown`

- Read the file as UTF-8 (strip BOM if present), treating `\r\n` as `\n`.
- If the first line is `---`, skip front matter up to the next `---` or `...`.
- Fenced code blocks: open with 0–3 leading spaces followed by 3 or more `` ` `` or `~`, and close at a line with the same character of at least the opening length (end of file also closes the block). Do not extract headings inside blocks.
- Headings: lines matching `^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$`. When assembling the document, use the original `#` count and the full line with leading spaces stripped; the displayed title is group 2 with CommonMark's closing sequence stripped (`[ \t]+#+$`, or the entire string if it consists only of `#`).
- Extract only top-level headings: do not extract lines inside list items (including indented continuation lines inside items) or HTML blocks (CommonMark types 1–6, including `<!-- -->` comments); blockquote lines start with `>` and already do not match.
- Because headings are extracted and reassembled into a document, ids are approximate: things depending on other parts of the page are lost—for example, `# [Go][r]` with `[r]: /path` produces `go` on the full page, while the tool produces `gor` (document in README and SKILL).
- Limitations (document in README): does not extract setext headings (`===`/`---` underlines), HTML headings (`<h2>`), headings inside lists or blockquotes, lines inside HTML blocks, or MDX components; does not recognize custom ids (`{#custom-id}` is treated as part of the heading text); settings such as Docusaurus's `toc_max_heading_level` do not affect ids and are not handled.

### Several Markdown files

One file prints exactly the output of the sections below; this includes a folder that contains a single Markdown file. With two or more files:

- Values are handled in the order given. A file given twice is compared twice.
- A folder is searched recursively for regular files ending in `.md` or `.markdown` (any letter case), sorted by path (by code point). Subfolders whose name starts with `.`, subfolders named `node_modules`, symbolic links (to files or folders) and Windows junctions are skipped, so the search cannot loop or leave the folder. The folder named on the command line is always searched, even if it is hidden, named `node_modules` or itself a symbolic link. A subfolder that cannot be opened is reported like an unreadable file.
- Each file is a separate document: numbering of repeated headings, empty strings and collisions never cross files.
- A file that cannot be read or is not valid UTF-8, or a folder without Markdown files, does not stop the run: stderr names it with the single-file wording (`cannot read --markdown <path>: <reason>`, the path formatted like a title, so that control characters in a file name are escaped), and the other files are still compared.
- A file without ATX headings is listed as such and is not an error. If no file has headings, stdout is empty and stderr says `no ATX headings found in --markdown <path>, <path>`.
- `--markdown -` twice is an argument error, detected before anything is read.

## Output

### Formatting of titles and values

In text output, titles and results are printed as-is; however, if a string has leading or trailing whitespace, or contains characters in Unicode categories `Cc` or `Cf`, wrap it in double quotes: format `Cc` and `Cf` characters as `\uXXXX` (lowercase 4-digit hex; characters above U+FFFF as two UTF-16 surrogates, e.g. U+E0001 as `\udb40\udc01`), and prefix `"` and `\` with `\`. Empty strings are printed as `""`. Titles quoted inside note messages are always wrapped in double quotes (with the same escaping rules). JSON output always uses raw values.

### Text (default)

Format:
- Line 1: `slug-twinread <version>`, line 2: `mode: url` or `mode: anchor`, line 3: `checked by:` (each library as `<name> <version>`, canonical order, with variants listed separately), line 4: `skipped:` (`<name> (<reason>)`, comma-separated; `none` if none), followed by a blank line.
- One block per title, with a blank line between blocks:
  - `differ`: `DIFF  <title>  <group count> different results from <N>`, followed by one line per group `  <value>  <- <libraries, canonical order>`; groups are ordered by the canonical order of each group's first library.
  - `same`: `SAME  <title>  <value> from all <N>`.
  - Then one line per note: `  note: <message>`.
  - N is the number of available libraries.
- Per-library statistics (if any): `per library:`, each line `  <name left-aligned, padded to the longest name width>  <E> empty, <C> in collisions`, followed by a blank line.
- Final line: `K of M titles slugged differently.` (K is the number of `differ` titles; M is the number of titles, including duplicates).

Full example 1 (2026-12-11 measured values; all libraries available):

`slug-twinread "台灣 AI 工具 2026" "C'est déjà l'été" "Hello World!" "Hello, World" "日本語のタイトル" 2026`

```
slug-twinread 0.1.0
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

Exit code 1.

Full example 2 (`anchor`, measured values):

`slug-twinread --mode anchor 安裝與設定 "API 參考（v2）" "C++ / C# 範例" "Getting Started" "Getting Started" "Hello World!" "Hello, World"`

```
slug-twinread 0.1.0
mode: anchor
checked by: python-markdown 3.11.4, python-markdown-unicode 3.11.4, pymdownx 13.1.2, pymdownx-lower 13.1.2, github-slugger 2.0.0, markdown-it-anchor 10.1.0, mdit-vue 4.0.0
skipped: none

DIFF  安裝與設定  2 different results from 7
  _1  <- python-markdown
  安裝與設定  <- python-markdown-unicode, pymdownx, pymdownx-lower, github-slugger, markdown-it-anchor, mdit-vue
  note: empty slug in python-markdown
  note: Python-Markdown turns an empty slug into _1, _2, ... by position in the document, so this anchor changes when a heading that also gets a number is added above it
  note: markdown-it-anchor writes this id percent-encoded: %E5%AE%89%E8%A3%9D%E8%88%87%E8%A8%AD%E5%AE%9A

DIFF  API 參考（v2）  5 different results from 7
  api-v2  <- python-markdown
  api-參考v2  <- python-markdown-unicode, pymdownx-lower, github-slugger
  API-參考v2  <- pymdownx
  api-參考（v2）  <- markdown-it-anchor
  api-參考-v2  <- mdit-vue
  note: markdown-it-anchor writes this id percent-encoded: api-%E5%8F%83%E8%80%83%EF%BC%88v2%EF%BC%89

DIFF  C++ / C# 範例  5 different results from 7
  c-c  <- python-markdown
  c-c-範例  <- python-markdown-unicode, mdit-vue
  C--C-範例  <- pymdownx
  c--c-範例  <- pymdownx-lower, github-slugger
  c++-/-c#-範例  <- markdown-it-anchor
  note: markdown-it-anchor writes this id percent-encoded: c%2B%2B-%2F-c%23-%E7%AF%84%E4%BE%8B

DIFF  Getting Started  2 different results from 7
  getting-started  <- python-markdown, python-markdown-unicode, pymdownx-lower, github-slugger, markdown-it-anchor, mdit-vue
  Getting-Started  <- pymdownx

DIFF  Getting Started  3 different results from 7
  getting-started_1  <- python-markdown, python-markdown-unicode, pymdownx-lower
  Getting-Started_1  <- pymdownx
  getting-started-1  <- github-slugger, markdown-it-anchor, mdit-vue
  note: same title as an earlier heading: the anchor gets a suffix in python-markdown, python-markdown-unicode, pymdownx, pymdownx-lower, github-slugger, markdown-it-anchor, mdit-vue

DIFF  Hello World!  3 different results from 7
  hello-world  <- python-markdown, python-markdown-unicode, pymdownx-lower, github-slugger, mdit-vue
  Hello-World  <- pymdownx
  hello-world!  <- markdown-it-anchor

DIFF  Hello, World  4 different results from 7
  hello-world_1  <- python-markdown, python-markdown-unicode, pymdownx-lower
  Hello-World_1  <- pymdownx
  hello-world-1  <- github-slugger, mdit-vue
  hello,-world  <- markdown-it-anchor
  note: same slug as "Hello World!" in python-markdown, python-markdown-unicode, pymdownx, pymdownx-lower, github-slugger, mdit-vue: the anchor gets a suffix
  note: markdown-it-anchor writes this id percent-encoded: hello%2C-world

per library:
  python-markdown          1 empty, 1 in collisions
  python-markdown-unicode  0 empty, 1 in collisions
  pymdownx                 0 empty, 1 in collisions
  pymdownx-lower           0 empty, 1 in collisions
  github-slugger           0 empty, 1 in collisions
  mdit-vue                 0 empty, 1 in collisions

7 of 7 titles slugged differently.
```

(The two examples above were generated from measured values with `measure/render_example.py`; tests must match them verbatim, except for the `checked by:` line.)

### Text with several Markdown files

- The first four lines are the same. A library is in `checked by:` if it ran for at least one file; a file it failed on has the line `  skipped for this file: <name> (<reason>)`.
- After an empty line, one section per file that has a title to list, a library that failed only there, or fewer than 2 libraries: `<file>: K of M titles slugged differently` (or `<file>: not compared, fewer than 2 libraries are available`), then the titles. Listed are the `DIFF` titles, and `SAME` titles with an empty string or a collision, because those also cause exit code 1. They have the single-file format with `<file>:<line>  ` before the title; line numbers are 1-based and count every line of the file, front matter included.
- After an empty line, those that apply of: `N files with no differences` (the files without a section), `N files with no headings: <files>`, `N files that cannot be read: <files>` (`1 file ...` for one).
- Final line: `F files, D with differences; K of M titles slugged differently.` F counts every file, also those without headings or not readable (a folder without Markdown files counts as one); D is the number of files with at least one `DIFF`; M is the number of titles in all files.
- There are no per-library statistics; JSON has them for each file.

### JSON (`--json`)

```json
{
  "tool": "slug-twinread", "version": "0.1.0", "mode": "anchor",
  "libraries": [{"name": "python-markdown", "status": "ok", "version": "3.11.4", "reason": null}],
  "inputs": [{
    "input": "安裝與設定", "status": "differ",
    "results": {"python-markdown": "_1", "markdown-it-anchor": "%E5%AE%89%E8%A3%9D%E8%88%87%E8%A8%AD%E5%AE%9A"},
    "decoded": {"markdown-it-anchor": "安裝與設定"},
    "groups": [{"value": "_1", "libs": ["python-markdown"]}, {"value": "安裝與設定", "libs": ["python-markdown-unicode", "..."]}],
    "empty": ["python-markdown"],
    "collisions": [{"libs": ["python-markdown"], "with": ["..."]}],
    "single": {"python-markdown": "_1"},
    "heading_text": {"python-markdown": "安裝與設定", "markdown-it": "安裝與設定"},
    "notes": [{"code": "empty", "text": "empty slug in python-markdown"}]
  }],
  "per_library": [{"name": "python-markdown", "empty": 1, "collisions": 1}],
  "summary": {"inputs": 7, "differ": 7, "empty": 1, "collisions": 1}
}
```

- Always write to stdout as UTF-8 (unaffected by `PYTHONIOENCODING` or locale). Command-line arguments that are not valid UTF-8 return exit code 3 at entry.
- `libraries` is in canonical order (listing only libraries for that mode); `status` is `ok` or `skipped`.
- When fewer than 2 libraries are available (exit code 2), `inputs` still lists every input along with the available library's results, empty strings, and collisions, with `status` always set to `not_compared` (when 0 libraries are available, `results` and `groups` are empty); `summary.inputs` is the actual input count, and `summary.differ` is 0. Text output prints only the first 4 lines.
- `results`: raw result from each available library (`anchor` uses the `id` in the full document). `decoded`: included only when decoding produces a different value. `groups[].value` is the comparison value (after decoding).
- `empty` and `collisions[].libs` are in canonical order; `collisions[].with` is in input order. Empty arrays when none.
- `single` and `heading_text` appear only in `anchor` mode (these two keys are omitted in `url` mode).
- `per_library` lists every available library (including 0s). `summary.empty` is the number of titles that are empty in at least one library; `summary.collisions` is the number of titles that have a `collision` note.

With several Markdown files, the output is one object:

```json
{
  "tool": "slug-twinread", "version": "0.1.2", "mode": "anchor",
  "files": [
    {"file": "docs/a.md", "status": "differ", "...": "the full single-file report", "inputs": [{"input": "安裝", "line": 3, "...": "..."}]},
    {"file": "docs/b.md", "status": "no_headings"},
    {"file": "not-here.md", "status": "unreadable", "error": "No such file or directory"}
  ],
  "summary": {
    "files": 3, "same": 0, "differ": 1, "flagged": 0, "not_compared": 0, "no_headings": 1, "unreadable": 1,
    "titles": {"inputs": 1, "differ": 1, "empty": 1, "collisions": 0},
    "exit_code": 3
  }
}
```

- `status` of a file: `differ` (at least one title differs), `flagged` (no title differs, but there is an empty string or a collision), `same`, `not_compared` (fewer than 2 libraries), `no_headings`, `unreadable`. `summary` counts the files with each status; the counts add up to `files`.
- `line` exists only here; the single-file report is unchanged.

### Structure of `tests/expected.json` (pre-prepared)

`versions`, `python`, `node`, `titles` (34 items, in `tests/titles.txt` order), `heading_text` (one array each for `python-markdown` and `markdown-it`), `url` (one array per library), `anchor` (four arrays per library: `document` is the id from processing the full document sequentially; `single` is the id from a single-heading document; `base` is the value used to detect empty strings; `raw` is the result of passing the raw string directly to the slug function, only to illustrate the effect of Markdown parsing and not output by the tool).

## Node Side

- Spawn one `node js_runner.js` subprocess (without a shell), copying the current environment variables. Pass JSON on stdin: mode, title list, assembled Markdown document, JS libraries to run, and search paths. Read JSON from stdout: each library's version and path (or reason if not found), plus results (`anchor` mode includes `document`, `single`, and `heading_text`).
- Finding libraries: `require.resolve(name, {paths: [process.cwd(), cacheDir]})`. **Current directory takes priority**, because the versions installed in the user's project are what they actually run. ESM packages (`@sindresorhus/slugify`, `github-slugger`, `@mdit-vue/shared`) are resolved to a path and loaded via `import(pathToFileURL(resolved).href)` (confirmed on 12-11 that all three can be found by `require.resolve`). Version is found by walking up from the resolved file to the first `package.json` whose `name` equals the library name. `slugify` and `slugify-strict` are the same package; `markdown-it` is resolved once and shared by the three anchor generators. Tests must be able to point the search path to `tests/`.
- `node` not found: all JS libraries are skipped with reason `node not found`. A package not found: reason `not installed (run slug-twinread --install-js, or run from a project that has it)`.
- Subprocess timeout is 60 seconds; on timeout, all JS libraries are skipped with reason `node timed out`.
- Several Markdown files share one Node process, which runs `js_runner.js` once per file and writes one line of JSON per file. Measured on 2026-12-25 with 50 files of 20 headings and all 7 generators: 4.8 seconds with one process per file, 1.4 seconds with one process (median of 3 runs, identical results). If the process fails or times out, finished files keep their results, the JS libraries are skipped for the file it failed on, and a new process continues with the rest. After a timeout on 3 files, Node is not started again: the JS libraries are skipped for the remaining files with reason `node timed out on 3 other files`.

### `--install-js`

- Cache directory: `$XDG_CACHE_HOME/slug-twinread/node`, or `~/.cache/slug-twinread/node` if unset.
- Print the command to run first, then execute it (without a shell): `npm install --prefix <cache dir> --ignore-scripts --no-audit --no-fund slugify@1.6.9 @sindresorhus/slugify@4.0.1 github-slugger@2.0.0 markdown-it@15.0.3 markdown-it-anchor@10.1.0 @mdit-vue/shared@4.0.0`.
- Both the command and npm's output go to stderr; stdout is reserved strictly for the report.
- On success, exit with code 0 if no titles were given; if titles were given, proceed to compare. If `npm` is not found, times out (120 seconds), or installation fails, exit with code 3.

## 12-11 Measurement Summary (`tests/titles.txt`, 34 titles)

Versions: python-slugify 9.2.1, Django 6.1.4, Markdown 3.11.4, pymdown-extensions 13.1.2 (Python 3.12.13; 3.13.13 produced identical results); Node v24.16.0: slugify 1.6.9, @sindresorhus/slugify 4.0.1, github-slugger 2.0.0, markdown-it 15.0.3, markdown-it-anchor 10.1.0, @mdit-vue/shared 4.0.0.

**`url` (6 libraries):**
- 28 of 34 titles produced different results; 6 were identical across all libraries (`  spaces  and--dashes  `, `emoji 🎉 party`, `🎉🚀✨` (empty in all), `2026`, `hello world`, `foo-bar baz`).
- Empty strings: `django` 11 (all CJK, Greek, Russian, and Arabic titles, plus emoji and pure punctuation), `slugify-strict` 8, `slugify` 7, `@sindresorhus/slugify` 7, `python-slugify` 2, `django-unicode` 2. `🎉🚀✨` is an empty string in all six.
- Collisions: `Hello World!`, `Hello, World`, and `hello world` all become `hello-world` in `python-slugify`, `django`, `django-unicode`, `slugify-strict`, and `@sindresorhus/slugify` (`slugify` default keeps case and `!`, so they do not collide); `foo_bar baz` and `foo-bar baz` collide into `foo-bar-baz` in `python-slugify` and `@sindresorhus/slugify`.
- Pairwise identical titles (out of 34): `django` vs. `slugify-strict` 26, `slugify-strict` vs. `@sindresorhus/slugify` 25, `python-slugify` vs. `django` 16, `slugify` (default) vs. `python-slugify` only 6.
- Other notable cases: `ＡＰＩ　設定１２３` is empty under both npm `slugify` settings (fullwidth characters are not in its character map), while other libraries convert them to halfwidth; `!@#$%^&*()` becomes `!@dollarpercentand*()` in npm `slugify` and `and` in `@sindresorhus/slugify`.

**`anchor` (7 generators, full document):**
- 34 of 34 titles differed in at least one generator (still 34 after decoding); computed individually (`single`), 32 differed. The main causes are `pymdownx` not lowercasing by default and `markdown-it-anchor` not removing punctuation. Looking only at `python-markdown-unicode`, `pymdownx-lower`, and `github-slugger`, 10 of 34 differed.
- Empty strings (`base`): `python-markdown` 12 (all non-Latin titles, plus emoji, pure punctuation, `**粗體** 標題`, and `[連結](x) 說明`), turning into `_1` through `_12` numbered by order of appearance in the document—inserting a Chinese heading above shifts the anchors of all subsequent Chinese headings; `python-markdown-unicode`, `pymdownx`, and `pymdownx-lower` have 2 each (`🎉🚀✨`, `!@#$%^&*()`, becoming `_1`, `_2`); `github-slugger` has 2 (becoming `""` and `-1`); `mdit-vue` has 1 (`!@#$%^&*()` → `""`); `markdown-it-anchor` has 0 (it only percent-encodes and removes nothing).
- Collisions: `Hello World!`, `Hello, World`, and `hello world` collide in `python-markdown`, `python-markdown-unicode`, `pymdownx-lower`, `github-slugger`, and `mdit-vue`, with the latter two changed to `hello-world_1`/`hello-world_2` (Python family) or `hello-world-1`/`hello-world-2` (JS family); `pymdownx` is case-sensitive, so only the first two collide; `markdown-it-anchor` has no collisions (`hello-world!`, `hello%2C-world`, `hello-world`); `mdit-vue` also collides `foo_bar baz` and `foo-bar baz` into `foo-bar-baz`/`foo-bar-baz-1`.
- Duplicate heading `Getting Started`: the Python family appends `_1`, while the JS family appends `-1`—even when slug rules are identical on both sides, duplicate headings will always have different anchors.
- Pairwise identical titles (full document, out of 34): `python-markdown-unicode` vs. `pymdownx-lower` 30, `pymdownx-lower` vs. `github-slugger` 27, `python-markdown-unicode` vs. `github-slugger` 24, `github-slugger` vs. `markdown-it-anchor` (decoded) 20, `github-slugger` vs. `mdit-vue` 16, **`python-markdown` (MkDocs default) vs. `github-slugger` only 9**.
- Percent-encoding: 24 of `markdown-it-anchor`'s results contain percent-encoding (all non-ASCII characters, plus symbols such as `&`, `,`, `+`, `#`, `?`).

## Tests (Acceptance Criteria)

Run everything with `uv run pytest`; for the JS side, run `npm ci --prefix tests --ignore-scripts` first.

- `tests/test_libs.py`
  - `url`: for every title in `expected.json` × 6 libraries, results match `url[lib][i]` exactly.
  - `anchor`: assemble the 34 titles into one document and run once; all 7 generators' ids match `anchor[lib]["document"]` exactly; run each title individually and match `single`; `base` also matches; both `heading_text` arrays match.
  - Node libraries are resolved from `tests/`; skip with a reason if `node` or a library is not found; **when the `CI` environment variable is set, turn skips into failures**.
- `tests/test_compare.py` (synthetic data): grouping; values identical after percent-decoding must be grouped together, while `c%2B%2B` must not be grouped with `c-c`; empty strings (including Python's `_N` and github-slugger's `-1` both counting as empty); `url` collisions are symmetric while `anchor` collisions mark only the later occurrence; identical repeated titles do not count as collisions in `url` and are `repeat` in `anchor`; one triggered and one non-triggered example for every note type; per-library statistics; formatting of titles and values (leading/trailing whitespace, zero-width space, empty string, quotes and backslashes).
- `tests/test_markdown_input.py`: headings inside list items (including continuation lines and fences inside items) and HTML blocks (including comments) are not extracted; ATX headings levels 1–6; 4 leading spaces do not count; `#` inside fences (`` ``` `` and `~~~`, including longer opening fences) is not extracted; front matter is skipped; setext is not extracted; closing sequences `## Foo ##` display as `Foo`, `# C#` displays as `C#`; exit code 3 when there are no headings.
- `tests/test_markdown_many.py`: several files and folders (order, skipped folders, symbolic links), no numbering or collisions across files, line numbers (front matter, fences, CRLF), each file's report equal to a run of that file alone, unreadable and heading-less files, exit codes, JSON structure, one Node process for 50 files, and the README example.
- `tests/test_cli.py`:
  - Exit codes 0 (e.g. `slug-twinread 2026 getting-started`: both titles are identical across all 6 url libraries, with no empty strings and no collisions), 1, 2 (`--libs django`), and 3.
  - Verbatim comparison against the two text examples above (excluding the `checked by:` line).
  - Mode inference: no `--mode` gives `url`; `--markdown` gives `anchor`; `--libs python-markdown,github-slugger` gives `anchor`; `--libs django,github-slugger` returns 3; `--mode url --libs github-slugger` returns 3.
  - JSON structure (`url` mode has no `single` or `heading_text`); `--file -` reads from stdin (lines with leading/trailing whitespace preserved as-is, whitespace-only lines not skipped); invalid `--libs` name and nonexistent `--file` or `--markdown` all return 3; combining `--markdown` with positional arguments returns 3; stdout is empty when `--install-js` fails.
- `tests/test_docs.py`: the three console examples in README match actual output verbatim (`python tests/test_docs.py --update` reruns and updates them); SKILL.md front matter parses with YAML and has a complete `description`; sdist includes `tests/expected.json`, `titles.txt`, `package.json`, `package-lock.json`, and `conftest.py` (`MANIFEST.in`).
- `tests/test_cli.py` also includes: Node search order (project version takes priority over cache version), Node 60-second timeout, npm timeout / non-zero exit / success paths (returns 0 with no titles; proceeds to compare with titles and `--json` is parseable).
- CI detection uses `"CI" in os.environ` (being set counts, even as an empty string); all skips share `skip_or_fail` from `tests/conftest.py`.
- CI and publish workflows follow the template; tests must all pass in that environment with no skips.

## Agent Skill

`skills/slug-twinread/SKILL.md` (English), with `name` and `description` in frontmatter. Contents:
- When to use: checking whether URLs will change before migrating a site (Django, WordPress → Next.js, etc.); migrating docs from MkDocs to Docusaurus or VitePress; README anchor links breaking on documentation sites; titles in Chinese, Japanese, Korean, or other non-Latin scripts; switching or upgrading slug packages.
- How to run: `uvx slug-twinread '<title>'`; to compare JS libraries, run `uvx slug-twinread --install-js` once first, or run inside a project directory that already has those packages installed. Use `--libs` during migration to compare only the before and after libraries. Use `--markdown docs/page.md` for a whole document.
- How to read results, empty-string and collision notes, and exit codes.
- Remediation principles (without judging which is right): generate an old-to-new mapping table and add redirects before migrating; explicitly configure slugify on documentation sites (e.g. switch MkDocs to `slugify_unicode` or `pymdownx.slugs.slugify(case="lower")`) instead of relying on defaults; add custom ids to important headings; avoid headings on the same page that differ only in punctuation or case; do not use MkDocs's default `_N` anchors for external links.

## README

In English. Start with a one-sentence description, followed by actual execution output demonstrating one `url` example, one `anchor` example, and one `--markdown` example (**paste real output from running the tool; do not write it by hand**); then document installation, options, mode inference, exit codes, `--install-js`, each anchor generator's approximations and limitations (the "Anchor approximations and limitations" table above), `--markdown` limitations, unsupported features and reasons, how versions affect results, and that "differences are mostly design choices; the tool does not judge which is right".
