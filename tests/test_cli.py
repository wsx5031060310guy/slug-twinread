"""Exit codes, the two text examples from the spec, mode inference, JSON shape and input handling."""

import io
import json
import os
from pathlib import Path

import pytest

from conftest import skip_or_fail
from slug_twinread import __version__, cli, libs

TESTS = Path(__file__).parent

EXAMPLE_URL = f"""\
slug-twinread {__version__}
mode: url
checked by: <ignored>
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
"""

EXAMPLE_ANCHOR = f"""\
slug-twinread {__version__}
mode: anchor
checked by: <ignored>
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
"""


@pytest.fixture(autouse=True)
def in_tests_dir(monkeypatch, tmp_path):
    # The Node libraries are found from the current folder first; tests/ has them.
    monkeypatch.chdir(TESTS)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))


def run(capsys, *argv, stdin=None, monkeypatch=None):
    if stdin is not None:
        monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(stdin.encode("utf-8")), encoding="utf-8"))
    try:
        code = cli.main(list(argv))
    except SystemExit as e:
        code = e.code
    out, err = capsys.readouterr()
    return code, out, err


def require_all_libs(out):
    if "skipped: none" not in out:
        skip_or_fail(next(line for line in out.splitlines() if line.startswith("skipped:")))


def require_json_libs(report):
    missing = [f"{lib['name']} ({lib['reason']})" for lib in report["libraries"] if lib["status"] != "ok"]
    if missing:
        skip_or_fail(", ".join(missing))


def mask_checked_by(text):
    return "\n".join("checked by: <ignored>" if line.startswith("checked by: ") else line for line in text.split("\n"))


# --- the two spec examples, word for word ------------------------------------------------


def test_example_url(capsys):
    code, out, _ = run(capsys, "台灣 AI 工具 2026", "C'est déjà l'été", "Hello World!", "Hello, World", "日本語のタイトル", "2026")
    require_all_libs(out)
    assert code == 1
    assert mask_checked_by(out) == EXAMPLE_URL


def test_example_anchor(capsys):
    code, out, _ = run(
        capsys, "--mode", "anchor", "安裝與設定", "API 參考（v2）", "C++ / C# 範例",
        "Getting Started", "Getting Started", "Hello World!", "Hello, World",
    )
    require_all_libs(out)
    assert code == 1
    assert mask_checked_by(out) == EXAMPLE_ANCHOR


def test_checked_by_line_lists_versions(capsys):
    _, out, _ = run(capsys, "x")
    require_all_libs(out)
    assert out.splitlines()[2] == (
        "checked by: python-slugify 9.2.1, django 6.1.4, django-unicode 6.1.4, "
        "slugify 1.6.9, slugify-strict 1.6.9, @sindresorhus/slugify 4.0.1"
    )


# --- exit codes ---------------------------------------------------------------------------


def test_exit_0_when_all_same(capsys):
    code, out, _ = run(capsys, "2026", "getting-started")
    require_all_libs(out)
    assert code == 0
    assert "SAME  2026  2026 from all 6" in out
    assert "SAME  getting-started  getting-started from all 6" in out
    assert "per library:" not in out
    assert out.endswith("\n0 of 2 titles slugged differently.\n")


def test_exit_1_on_empty_even_if_all_agree(capsys):
    code, out, _ = run(capsys, "--libs", "python-slugify,django", "🎉🚀✨")
    assert code == 1
    assert 'SAME  🎉🚀✨  "" from all 2' in out
    assert "note: empty slug in python-slugify, django" in out
    assert "per library:" not in out  # only one title
    assert out.endswith("\n0 of 1 titles slugged differently.\n")


def test_exit_1_on_collision_even_if_all_agree(capsys):
    code, out, _ = run(capsys, "--libs", "python-slugify,django", "Hello World!", "Hello, World")
    assert code == 1
    assert "per library:\n  python-slugify  0 empty, 2 in collisions\n  django          0 empty, 2 in collisions\n" in out


def test_exit_1_on_differ(capsys):
    code, out, _ = run(capsys, "--libs", "python-slugify,django", "台灣")
    assert code == 1
    assert "DIFF  台灣  2 different results from 2" in out


def test_repeat_alone_is_not_a_problem(capsys):
    code, out, _ = run(capsys, "--libs", "python-markdown,python-markdown-unicode", "Intro", "Intro")
    assert code == 0
    assert "note: same title as an earlier heading" in out


def test_exit_2_when_fewer_than_two_libraries(capsys):
    code, out, err = run(capsys, "--libs", "django", "x")
    assert code == 2
    assert "fewer than 2 libraries" in err
    assert out.splitlines()[:3] == [f"slug-twinread {__version__}", "mode: url", "checked by: django 6.1.4"]
    assert "DIFF" not in out and "SAME" not in out


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["--libs", "django,nope", "x"],
        ["--libs", "", "x"],
        ["--libs", "django,github-slugger", "x"],
        ["--mode", "url", "--libs", "github-slugger", "x"],
        ["--mode", "anchor", "--libs", "django", "x"],
        ["--mode", "nope", "x"],
        ["--file", "does-not-exist.txt"],
        ["--markdown", "does-not-exist.md"],
        ["--markdown", "-", "x"],
        ["--markdown", "-", "--file", "-"],
        ["--no-such-option", "x"],
        # 10: empty names in --libs
        ["--libs", "django,,django-unicode", "x"],
        ["--libs", "django,", "x"],
        ["--libs", " ,django", "x"],
        ["--libs", "django, ,django-unicode", "x"],
        # 1: anchor titles must be single-line
        ["--libs", "python-markdown,python-markdown-unicode", "alpha\nbeta"],
        ["--mode", "anchor", "hi\n# there"],
        ["--mode", "anchor", "a\rb"],
    ],
)
def test_exit_3_usage_errors(capsys, argv):
    code, out, err = run(capsys, *argv)
    assert code == 3
    assert out == ""
    assert err


def test_mixed_libs_message(capsys):
    _, _, err = run(capsys, "--libs", "django,github-slugger", "x")
    assert "--libs mixes url and anchor libraries; run them separately" in err
    _, _, err = run(capsys, "--mode", "url", "--libs", "github-slugger", "x")
    assert "github-slugger is an anchor library; use --mode anchor" in err


def test_mode_mismatch_messages_word_for_word(capsys):
    # 11: SPEC lists both strings literally.
    _, _, err = run(capsys, "--mode", "anchor", "--libs", "django", "x")
    assert err == "slug-twinread: error: django is a url library; use --mode url\n"
    _, _, err = run(capsys, "--mode", "url", "--libs", "mdit-vue", "x")
    assert err == "slug-twinread: error: mdit-vue is an anchor library; use --mode anchor\n"


def test_empty_libs_name_message(capsys):
    _, _, err = run(capsys, "--libs", "django,,django-unicode", "hi")
    assert "empty name in --libs" in err


# --- 1: line breaks in anchor titles ---------------------------------------------------------


def test_anchor_line_break_names_the_title(capsys):
    code, out, err = run(capsys, "--mode", "anchor", "ok", "hi\n# there")
    assert (code, out) == (3, "")
    assert "title 2 contains a line break; anchor mode needs single-line titles" in err


def test_anchor_line_break_from_file(capsys, monkeypatch):
    code, _, err = run(capsys, "--mode", "anchor", "--file", "-", stdin="a\r\r\nb\n", monkeypatch=monkeypatch)
    assert code == 3 and "title 1 contains a line break" in err


def test_url_mode_keeps_line_break(capsys):
    code, out, _ = run(capsys, "--json", "--libs", "django,django-unicode", "alpha\nbeta")
    assert json.loads(out)["inputs"][0]["input"] == "alpha\nbeta"


# --- 3: fewer than two libraries keeps the inputs ----------------------------------------------


def test_exit_2_json_keeps_inputs_and_results(capsys):
    code, out, err = run(capsys, "--libs", "django", "--json", "台灣", "Hello")
    assert code == 2 and "fewer than 2 libraries" in err
    report = json.loads(out)
    assert [e["input"] for e in report["inputs"]] == ["台灣", "Hello"]
    assert [e["status"] for e in report["inputs"]] == ["not_compared", "not_compared"]
    assert [e["results"] for e in report["inputs"]] == [{"django": ""}, {"django": "hello"}]
    assert report["inputs"][0]["empty"] == ["django"]
    assert report["per_library"] == [{"name": "django", "empty": 1, "collisions": 0}]
    assert report["summary"] == {"inputs": 2, "differ": 0, "empty": 1, "collisions": 0}


def test_exit_2_with_no_library_available(capsys, monkeypatch):
    monkeypatch.setattr(libs.shutil, "which", lambda name: None)
    code, out, _ = run(capsys, "--libs", "slugify,slugify-strict", "--json", "a")
    report = json.loads(out)
    assert code == 2
    assert report["inputs"][0] == {
        "input": "a", "status": "not_compared", "results": {}, "decoded": {}, "groups": [],
        "empty": [], "collisions": [], "notes": [],
    }


# --- 4: JSON is UTF-8 whatever stdout's encoding; argv must be UTF-8 ----------------------------


def _subprocess(args, **env):
    import subprocess
    import sys

    return subprocess.run(
        [sys.executable, "-m", "slug_twinread.cli", *args], capture_output=True, cwd=TESTS, env={**os.environ, **env}
    )


def test_json_is_utf8_with_ascii_stdout():
    p = _subprocess(["--libs", "django,django-unicode", "--json", "中文"], PYTHONIOENCODING="ascii")
    assert p.returncode == 1, p.stderr
    report = json.loads(p.stdout.decode("utf-8"))
    assert report["inputs"][0]["input"] == "中文"
    assert report["inputs"][0]["results"]["django-unicode"] == "中文"


def test_text_with_ascii_stdout_does_not_crash():
    p = _subprocess(["--libs", "django,django-unicode", "中文"], PYTHONIOENCODING="ascii")
    assert p.returncode == 1 and b"Traceback" not in p.stderr
    assert b"DIFF  \\u4e2d\\u6587" in p.stdout


def test_argv_that_is_not_utf8_is_usage_error():
    p = _subprocess(["--json", "--libs", "django,django-unicode", os.fsdecode(b"\xff")])
    assert p.returncode == 3 and p.stdout == b""
    assert b"argument 4 is not valid UTF-8" in p.stderr


# --- mode inference ---------------------------------------------------------------------------


def test_mode_default_is_url(capsys):
    _, out, _ = run(capsys, "--json", "x")
    assert json.loads(out)["mode"] == "url"


def test_mode_from_markdown(capsys, tmp_path):
    f = tmp_path / "page.md"
    f.write_text("# 安裝\n\n## 安裝\n", encoding="utf-8")
    _, out, _ = run(capsys, "--json", "--markdown", str(f))
    report = json.loads(out)
    assert report["mode"] == "anchor"
    assert [e["input"] for e in report["inputs"]] == ["安裝", "安裝"]


def test_mode_from_libs(capsys):
    code, out, _ = run(capsys, "--json", "--libs", "python-markdown,github-slugger", "x")
    report = json.loads(out)
    assert report["mode"] == "anchor"
    assert [lib["name"] for lib in report["libraries"]] == ["python-markdown", "github-slugger"]


# --- JSON ------------------------------------------------------------------------------------


def test_json_url_structure(capsys):
    code, out, _ = run(capsys, "--json", "Hello World!", "Hello, World", "日本語のタイトル")
    report = json.loads(out)
    require_json_libs(report)
    assert code == 1
    assert report["tool"] == "slug-twinread" and report["version"] == __version__ and report["mode"] == "url"
    assert report["libraries"][0] == {"name": "python-slugify", "status": "ok", "version": "9.2.1", "reason": None}
    first = report["inputs"][0]
    assert set(first) == {"input", "status", "results", "decoded", "groups", "empty", "collisions", "notes"}
    assert first["results"]["slugify"] == "Hello-World!"
    assert first["collisions"] == [
        {"libs": ["python-slugify", "django", "django-unicode", "slugify-strict", "@sindresorhus/slugify"], "with": ["Hello, World"]}
    ]
    assert report["inputs"][2]["empty"] == ["django", "slugify", "slugify-strict", "@sindresorhus/slugify"]
    assert report["per_library"][1] == {"name": "django", "empty": 1, "collisions": 2}
    assert report["summary"] == {"inputs": 3, "differ": 3, "empty": 1, "collisions": 2}


def test_json_anchor_structure(capsys):
    code, out, _ = run(capsys, "--json", "--mode", "anchor", "安裝與設定", "C++ vs C#")
    report = json.loads(out)
    require_json_libs(report)
    first, second = report["inputs"]
    assert first["results"]["python-markdown"] == "_1"
    assert first["results"]["markdown-it-anchor"] == "%E5%AE%89%E8%A3%9D%E8%88%87%E8%A8%AD%E5%AE%9A"
    assert first["decoded"] == {"markdown-it-anchor": "安裝與設定"}
    assert first["groups"][0] == {"value": "_1", "libs": ["python-markdown"]}
    assert first["single"]["python-markdown"] == "_1"
    assert first["heading_text"] == {"python-markdown": "安裝與設定", "markdown-it": "安裝與設定"}
    assert first["notes"][0] == {"code": "empty", "text": "empty slug in python-markdown"}
    assert second["heading_text"] == {"python-markdown": "C++ vs C", "markdown-it": "C++ vs C#"}
    assert "heading_text" in [n["code"] for n in second["notes"]]
    assert len(report["per_library"]) == 7


# --- input handling ------------------------------------------------------------------------------


def test_file_from_stdin_keeps_whitespace(capsys, monkeypatch):
    stdin = "  padded  \r\n\r\n   \nlast"
    code, out, _ = run(
        capsys, "--json", "--libs", "python-slugify,django", "first", "--file", "-", stdin=stdin, monkeypatch=monkeypatch
    )
    report = json.loads(out)
    assert [e["input"] for e in report["inputs"]] == ["first", "  padded  ", "   ", "last"]


def test_file_path_and_quoted_display(capsys, tmp_path):
    f = tmp_path / "list.txt"
    f.write_bytes(" lead\r\nzero​width\n".encode())
    code, out, _ = run(capsys, "--libs", "python-slugify,django", "--file", str(f))
    assert 'SAME  " lead"  lead from all 2' in out
    assert '"zero\\u200bwidth"' in out


def test_markdown_from_stdin_keeps_levels(capsys, monkeypatch):
    stdin = "---\ntitle: x\n---\n# Intro\n\n```\n# code\n```\n\n## Intro ##\n"
    code, out, _ = run(
        capsys, "--json", "--libs", "python-markdown,python-markdown-unicode", "--markdown", "-",
        stdin=stdin, monkeypatch=monkeypatch,
    )
    report = json.loads(out)
    assert [e["input"] for e in report["inputs"]] == ["Intro", "Intro"]
    assert [e["results"]["python-markdown"] for e in report["inputs"]] == ["intro", "intro_1"]
    assert [n["code"] for n in report["inputs"][1]["notes"]] == ["repeat"]
    assert code == 0


def test_file_keeps_data_carriage_return(capsys, monkeypatch):
    # 7: one line ending per line; a CR that is data stays.
    code, out, _ = run(
        capsys, "--json", "--libs", "django,django-unicode", "--file", "-", stdin="a\r\r\nb\r\nc\r", monkeypatch=monkeypatch
    )
    assert [e["input"] for e in json.loads(out)["inputs"]] == ["a\r", "b", "c\r"]


# --- 2, 6: --markdown on lists, HTML comments and closing sequences ------------------------------


def _md(capsys, monkeypatch, text, libs_):
    code, out, _ = run(capsys, "--json", "--markdown", "-", "--libs", libs_, stdin=text, monkeypatch=monkeypatch)
    return code, json.loads(out)


def test_markdown_list_continuation_is_not_a_heading(capsys, monkeypatch):
    _, report = _md(capsys, monkeypatch, "- item\n  ## Install\n\n# Install\n", "github-slugger,markdown-it-anchor")
    require_json_libs(report)
    assert [[e["input"], e["results"]["github-slugger"]] for e in report["inputs"]] == [["Install", "install"]]


def test_markdown_html_comment_is_not_a_heading(capsys, monkeypatch):
    _, report = _md(capsys, monkeypatch, "<!--\n# Install\n-->\n\n# Install\n", "python-markdown,python-markdown-unicode")
    assert [[e["input"], e["results"]["python-markdown"]] for e in report["inputs"]] == [["Install", "install"]]


def test_repeat_note_lists_only_libraries_that_add_a_suffix(capsys, monkeypatch):
    _, report = _md(capsys, monkeypatch, "## Foo ##  \n## Foo\n", "pymdownx,github-slugger")
    require_json_libs(report)
    e = report["inputs"][1]
    assert e["results"] == {"pymdownx": "Foo", "github-slugger": "foo-1"}
    assert e["single"] == {"pymdownx": "Foo", "github-slugger": "foo"}
    assert e["notes"][0]["text"] == "same title as an earlier heading: the anchor gets a suffix in github-slugger"


# --- 8, 16 ----------------------------------------------------------------------------------------------


def test_no_markdown_text_note_without_markdown_it(capsys):
    _, out, _ = run(capsys, "--libs", "python-markdown,pymdownx-lower", "C#")
    assert "note: heading text after Markdown" not in out


def test_numbered_anchor_only_shifts_for_numbered_headings(capsys):
    def last(*titles):
        _, out, _ = run(capsys, "--json", "--libs", "python-markdown,python-markdown-unicode", *titles)
        return json.loads(out)["inputs"][-1]["results"]["python-markdown"]

    assert [last("中文"), last("Hello", "中文"), last("日本", "中文")] == ["_1", "_1", "_2"]


# --- 21: Node search order, Node timeout, npm success/failure -------------------------------------


def _fake_package(root, version, value):
    pkg = root / "node_modules" / "slugify"
    pkg.mkdir(parents=True)
    (pkg / "package.json").write_text(json.dumps({"name": "slugify", "version": version, "main": "index.js"}))
    (pkg / "index.js").write_text(f"module.exports = () => {json.dumps(value)};\n")


def test_project_packages_win_over_cache(capsys, monkeypatch, tmp_path):
    project = tmp_path / "project"
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    _fake_package(project, "1.0.0-project", "from-project")
    _fake_package(libs.cache_dir(), "1.0.0-cache", "from-cache")
    monkeypatch.chdir(project)
    _, out, _ = run(capsys, "--json", "--libs", "django,slugify", "x")
    report = json.loads(out)
    require_json_libs(report)
    assert report["libraries"][1]["version"] == "1.0.0-project"
    assert report["inputs"][0]["results"]["slugify"] == "from-project"


def test_node_timeout_is_60_seconds(capsys, monkeypatch):
    import subprocess

    seen = {}

    def fake_run(cmd, **kw):
        seen["timeout"] = kw.get("timeout")
        raise subprocess.TimeoutExpired(cmd, kw.get("timeout"))

    monkeypatch.setattr(libs.shutil, "which", lambda name: "/fake/" + name)
    monkeypatch.setattr(libs.subprocess, "run", fake_run)
    _, out, _ = run(capsys, "--json", "--libs", "django,slugify", "x")
    assert seen["timeout"] == 60
    assert json.loads(out)["libraries"][1]["reason"] == "node timed out"


def _fake_npm(monkeypatch, behaviour):
    import subprocess

    calls = []

    def fake_run(cmd, **kw):
        calls.append((cmd, kw.get("timeout")))
        if behaviour == "timeout":
            raise subprocess.TimeoutExpired(cmd, kw.get("timeout"))
        return subprocess.CompletedProcess(cmd, 0 if behaviour == "ok" else 1, stdout="added 6 packages\n")

    monkeypatch.setattr(libs.shutil, "which", lambda name: "/fake/npm" if name == "npm" else None)
    monkeypatch.setattr(libs.subprocess, "run", fake_run)
    return calls


@pytest.mark.parametrize("behaviour, message", [("timeout", "timed out after 120 seconds"), ("fail", "failed with exit code 1")])
def test_install_js_npm_failures(capsys, monkeypatch, behaviour, message):
    calls = _fake_npm(monkeypatch, behaviour)
    code, out, err = run(capsys, "--install-js", "x")
    assert (code, out) == (3, "")
    assert message in err
    assert calls[0][1] == 120


def test_install_js_success_without_titles(capsys, monkeypatch):
    calls = _fake_npm(monkeypatch, "ok")
    code, out, err = run(capsys, "--install-js")
    assert (code, out) == (0, "")
    assert "added 6 packages" in err and calls[0][0][0] == "/fake/npm"


def test_install_js_success_then_compares(capsys, monkeypatch):
    _fake_npm(monkeypatch, "ok")
    code, out, err = run(capsys, "--install-js", "--json", "--libs", "django,django-unicode", "2026")
    assert code == 0 and "added 6 packages" in err
    assert json.loads(out)["inputs"][0]["results"] == {"django": "2026", "django-unicode": "2026"}


def test_install_js_failure_leaves_stdout_empty(capsys, monkeypatch):
    monkeypatch.setenv("PATH", "")
    code, out, err = run(capsys, "--install-js", "x")
    assert code == 3
    assert out == ""
    assert "npm install --prefix" in err
    assert (
        "slugify@1.6.9 @sindresorhus/slugify@4.0.1 github-slugger@2.0.0 markdown-it@15.0.3 "
        "markdown-it-anchor@10.1.0 @mdit-vue/shared@4.0.0"
    ) in err
