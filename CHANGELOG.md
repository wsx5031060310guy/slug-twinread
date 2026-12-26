# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Check several Markdown files in one run: `--markdown` can be repeated, and its value can be a folder, which is searched for `.md` and `.markdown` files. Each file is compared as a page of its own, and differences are listed with file and line number. A file that cannot be read does not stop the others, and the exit code is the highest of any file. `--json` writes one object with `files` and `summary`. Output for a single file is unchanged.

### Fixed

- `--markdown a.md --markdown b.md` checked only `b.md` and said nothing about `a.md`. Both are checked now.

## [0.1.2] - 2026-12-14

### Changed

- Pin pymdown-extensions 14.0 (was 13.1.2) for development and the test suite. Every expected slug and anchor is unchanged.

## [0.1.1] - 2026-12-14

### Changed

- Document the two known places where github-slugger differs from the anchors GitHub actually generates, both checked against GitHub: a Greek capital sigma at the end of a word becomes `ς` in github-slugger but `σ` on GitHub ([github-slugger#54](https://github.com/Flet/github-slugger/issues/54)), and the zero-width non-joiner and joiner (U+200C, U+200D) are removed by github-slugger but kept by GitHub ([github-slugger#56](https://github.com/Flet/github-slugger/issues/56)).
- Translate SPEC.md to English.

No change to the comparison logic or the output, apart from the version number.

## [0.1.0] - 2026-12-12

- First release: compare URL slugs from python-slugify, Django (default and `allow_unicode=True`), npm slugify (default and lower+strict) and @sindresorhus/slugify, and Markdown heading anchors from Python-Markdown `toc` (default and `slugify_unicode`), pymdown-extensions (default and `case=lower`), github-slugger, markdown-it-anchor and @mdit-vue/shared.
