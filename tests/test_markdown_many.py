"""--markdown with several files or a folder: each file is compared as a page of its own."""

import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from conftest import skip_or_fail
from slug_twinread import __version__, cli, libs
from slug_twinread.markdown_input import extract_numbered_headings, find_markdown_files

TESTS = Path(__file__).parent
PY = ("--libs", "python-markdown,python-markdown-unicode")  # no Node needed; they differ on non-Latin titles


@pytest.fixture(autouse=True)
def workdir(monkeypatch, tmp_path):
    """Run in an empty folder; the Node libraries of tests/ are found through the cache folder."""
    cache = tmp_path / "cache"
    (cache / "slug-twinread").mkdir(parents=True)
    (cache / "slug-twinread" / "node").symlink_to(TESTS, target_is_directory=True)
    monkeypatch.setenv("XDG_CACHE_HOME", str(cache))
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    return work


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))


def run(capsys, *argv):
    try:
        code = cli.main(list(argv))
    except SystemExit as e:
        code = e.code
    out, err = capsys.readouterr()
    return code, out, err


def md(*paths):
    return [a for p in paths for a in ("--markdown", p)]


def set_stdin(monkeypatch, text):
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(text.encode("utf-8")), encoding="utf-8"))


def files_of(out):
    return [f["file"] for f in json.loads(out)["files"]]


def require_node(report):
    skipped = [f"{lib['name']} ({lib['reason']})" for lib in report["files"][0]["libraries"] if lib["status"] != "ok"]
    if skipped:
        skip_or_fail(", ".join(skipped))


# --- several files --------------------------------------------------------------------------


def test_both_files_are_checked(capsys):
    write("a.md", "# 甲\n")
    write("b.md", "# 乙\n\n## 丙\n")
    code, out, err = run(capsys, *PY, *md("a.md", "b.md"))
    assert (code, err) == (1, "")
    assert "DIFF  a.md:1  甲  2 different results from 2" in out
    assert "DIFF  b.md:1  乙  2 different results from 2" in out
    assert "DIFF  b.md:3  丙  2 different results from 2" in out


def test_text_output_word_for_word(capsys):
    write("a.md", "# Same\n\n## 安裝\n")
    write("b.md", "# Fine\n")
    write("c.md", "no headings\n")
    write("d.md", "# Also fine\n")
    code, out, err = run(capsys, *PY, *md("a.md", "b.md", "c.md", "d.md"))
    assert (code, err) == (1, "")
    assert re.sub(r"(?m)^checked by: .*", "checked by: ...", out) == f"""\
slug-twinread {__version__}
mode: anchor
checked by: ...
skipped: none

a.md: 1 of 2 titles slugged differently
DIFF  a.md:3  安裝  2 different results from 2
  _1  <- python-markdown
  安裝  <- python-markdown-unicode
  note: empty slug in python-markdown
  note: {libs_numbered_text()}

2 files with no differences
1 file with no headings: c.md
4 files, 1 with differences; 1 of 4 titles slugged differently.
"""


def libs_numbered_text():
    from slug_twinread.compare import NUMBERED_TEXT

    return NUMBERED_TEXT


def test_same_title_in_two_files_is_not_numbered(capsys):
    write("a.md", "# Getting Started\n")
    write("b.md", "# Getting Started\n\n## Getting Started\n")
    code, out, _ = run(capsys, *PY, "--json", *md("a.md", "b.md"))
    a, b = json.loads(out)["files"]
    assert [e["results"]["python-markdown"] for e in a["inputs"]] == ["getting-started"]
    assert [e["results"]["python-markdown"] for e in b["inputs"]] == ["getting-started", "getting-started_1"]
    assert [[n["code"] for n in e["notes"]] for e in b["inputs"]] == [[], ["repeat"]]
    assert code == 0


def test_same_title_in_two_files_is_not_numbered_by_node_libraries(capsys):
    write("a.md", "# Getting Started\n")
    write("b.md", "# Getting Started\n\n## Getting Started\n")
    _, out, _ = run(capsys, "--json", *md("a.md", "b.md"))
    report = json.loads(out)
    require_node(report)
    a, b = report["files"]
    for lib in ("github-slugger", "markdown-it-anchor", "mdit-vue"):
        assert [e["results"][lib] for e in a["inputs"]] == ["getting-started"]
        assert [e["results"][lib] for e in b["inputs"]] == ["getting-started", "getting-started-1"]


def test_collision_only_within_a_file(capsys):
    write("a.md", "# Hello World!\n")
    write("b.md", "# Hello, World\n")
    code, out, _ = run(capsys, *PY, *md("a.md", "b.md"))
    assert code == 0 and "2 files with no differences\n" in out
    write("b.md", "# Hello, World\n# Hello World!\n")
    code, out, _ = run(capsys, *PY, *md("a.md", "b.md"))
    # Exit code 1 without a DIFF: the title behind it is still shown.
    assert code == 1
    assert "b.md: 0 of 2 titles slugged differently\nSAME  b.md:2  Hello World!  hello-world_1 from all 2\n" in out
    assert '  note: same slug as "Hello, World" in ' in out
    assert "1 file with no differences\n2 files, 0 with differences; 0 of 3 titles" in out


def test_each_report_equals_the_run_of_that_file_alone(capsys):
    write("a.md", "# 安裝\n\n## C++ vs C#\n")
    write("b.md", "---\nt: x\n---\n## **Bold** `x` ##\n# ###\n")
    _, out, _ = run(capsys, "--json", *md("a.md", "b.md"))
    for entry in json.loads(out)["files"]:
        _, alone, _ = run(capsys, "--json", "--markdown", entry["file"])
        assert entry.pop("status") == "differ"
        path = entry.pop("file")
        lines = [e.pop("line") for e in entry["inputs"]]
        assert lines == ([1, 3] if path == "a.md" else [4, 5])
        assert entry == json.loads(alone)


def test_url_mode(capsys):
    write("a.md", "# 台灣\n")
    write("b.md", "# Same\n")
    code, out, _ = run(capsys, "--libs", "django,python-slugify", *md("a.md", "b.md"))
    assert code == 1 and "mode: url" in out and "DIFF  a.md:1  台灣" in out and "1 file with no differences" in out


def test_json_shape(capsys):
    write("a.md", "# 安裝\n")
    write("b.md", "text\n")
    write("c.md", "# ok\n")
    code, out, err = run(capsys, *PY, "--json", *md("a.md", "b.md", "nope.md", "c.md"))
    report = json.loads(out)
    assert set(report) == {"tool", "version", "mode", "files", "summary"}
    assert [f["status"] for f in report["files"]] == ["differ", "no_headings", "unreadable", "same"]
    assert report["files"][1] == {"file": "b.md", "status": "no_headings"}
    assert report["files"][2] == {"file": "nope.md", "status": "unreadable", "error": "No such file or directory"}
    assert report["summary"] == {
        "files": 4, "same": 1, "differ": 1, "flagged": 0, "not_compared": 0, "no_headings": 1, "unreadable": 1,
        "titles": {"inputs": 2, "differ": 1, "empty": 1, "collisions": 0},
        "exit_code": 3,
    }
    assert code == 3 and "cannot read --markdown nope.md: " in err


def test_stdin_is_one_of_the_files(capsys, monkeypatch):
    write("a.md", "# ok\n")
    set_stdin(monkeypatch, "\n# 安裝\n")
    code, out, _ = run(capsys, *PY, *md("-", "a.md"))
    assert code == 1 and "DIFF  -:2  安裝" in out


# --- folders --------------------------------------------------------------------------------


def test_folder_is_searched_in_a_fixed_order(capsys):
    for name in ["z.md", "a/b/deep.md", "a/x.markdown", "README.MD", "notes.txt", "b.mdx"]:
        write(f"docs/{name}", "# ok\n")
    for name in ["node_modules/p/README.md", "a/node_modules/q.md", ".git/x.md", "a/.cache/y.md"]:
        write(f"docs/{name}", "# skipped\n")
    code, out, _ = run(capsys, *PY, "--json", "--markdown", "docs")
    assert code == 0
    assert files_of(out) == ["docs/README.MD", "docs/a/b/deep.md", "docs/a/x.markdown", "docs/z.md"]


def test_folder_named_by_the_user_is_never_skipped():
    write(".hidden/a.md", "# a\n")
    write("node_modules/a.md", "# a\n")
    assert find_markdown_files(".hidden") == ([".hidden/a.md"], [])
    assert find_markdown_files("node_modules") == (["node_modules/a.md"], [])


def test_values_keep_their_order(capsys):
    for name in ["z.md", "docs/b.md", "docs/a.md"]:
        write(name, "# ok\n")
    _, out, _ = run(capsys, *PY, "--json", *md("z.md", "docs", "docs/b.md"))
    assert files_of(out) == ["z.md", "docs/a.md", "docs/b.md", "docs/b.md"]


def test_windows_junctions_are_not_followed(monkeypatch):
    write("docs/a.md", "# ok\n")
    write("docs/junction/secret.md", "# ok\n")
    monkeypatch.setattr(os.path, "isjunction", lambda path: os.path.basename(path) == "junction")
    assert find_markdown_files("docs") == ([os.path.join("docs", "a.md")], [])


def test_symbolic_links_are_not_followed(capsys):
    write("outside/secret.md", "# outside\n")
    write("docs/a.md", "# ok\n")
    write("docs/sub/b.md", "# ok\n")
    Path("docs/sub/up").symlink_to(Path("docs").resolve(), target_is_directory=True)
    Path("docs/out").symlink_to(Path("outside").resolve(), target_is_directory=True)
    Path("docs/link.md").symlink_to(Path("outside/secret.md").resolve())
    Path("docs/broken.md").symlink_to("nowhere.md")
    code, out, err = run(capsys, *PY, "--json", "--markdown", "docs")
    assert (code, err) == (0, "")
    assert files_of(out) == ["docs/a.md", "docs/sub/b.md"]


def test_folder_with_one_file_prints_the_single_file_report(capsys):
    write("docs/only.md", "# 安裝\n")
    for extra in ([], ["--json"]):
        folder = run(capsys, *PY, *extra, "--markdown", "docs")
        assert folder == run(capsys, *PY, *extra, "--markdown", "docs/only.md")
        assert "only.md" not in folder[1]


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="root can read every folder")
def test_unreadable_subfolder_is_named(capsys):
    write("docs/a.md", "# ok\n")
    write("docs/locked/b.md", "# ok\n")
    os.chmod("docs/locked", 0)
    try:
        code, out, err = run(capsys, *PY, "--markdown", "docs")
    finally:
        os.chmod("docs/locked", 0o755)
    assert code == 3 and "docs/locked" in err
    assert "1 file with no differences" in out and "cannot be read: docs/locked" in out


# --- line numbers -----------------------------------------------------------------------------


def test_line_numbers():
    text = "---\ntitle: x\n# not one\n---\n\n# One\n\n```\n# code\n```\n   ## Two ##\n"
    expected = [(6, "# One", "One"), (11, "## Two ##", "Two")]
    assert extract_numbered_headings(text) == expected
    assert extract_numbered_headings(text.replace("\n", "\r\n")) == expected
    assert extract_numbered_headings("﻿" + text) == expected


def test_line_numbers_in_both_outputs(capsys):
    write("a.md", "---\r\ntitle: x\r\n---\r\n\r\n```sh\r\n# code\r\n```\r\n\r\n## 安裝\r\n")
    write("b.md", "# ok\n")
    _, out, _ = run(capsys, *PY, *md("a.md", "b.md"))
    assert "DIFF  a.md:9  安裝  2" in out
    _, out, _ = run(capsys, *PY, "--json", *md("a.md", "b.md"))
    assert [[e["line"] for e in f["inputs"]] for f in json.loads(out)["files"]] == [[9], [1]]


# --- errors -------------------------------------------------------------------------------------


def test_bad_files_are_named_and_the_others_checked(capsys):
    write("good.md", "# 安裝\n")
    write("latin1.md", b"# caf\xe9\n")
    Path("empty").mkdir()
    code, out, err = run(capsys, *PY, *md("nope.md", "latin1.md", "empty", "good.md"))
    assert code == 3
    lines = err.splitlines()
    assert len(lines) == 3 and all(line.startswith("slug-twinread: error: cannot read --markdown ") for line in lines)
    assert "nope.md: " in lines[0] and "No such file" in lines[0]
    assert "latin1.md: " in lines[1] and "utf-8" in lines[1]
    assert "empty: no .md or .markdown files in this folder" in lines[2]
    assert "DIFF  good.md:1  安裝" in out
    assert "3 files that cannot be read: nope.md, latin1.md, empty\n" in out


def test_one_unusable_value_alone(capsys):
    Path("empty").mkdir()
    write("latin1.md", b"# caf\xe9\n")
    for name in ("empty", "nope.md", "latin1.md"):
        code, out, err = run(capsys, *PY, "--markdown", name)
        assert (code, out) == (3, "") and f"cannot read --markdown {name}: " in err


def test_nothing_to_compare_in_any_file(capsys):
    write("a.md", "text\n")
    write("b.md", "")
    code, out, err = run(capsys, *PY, *md("a.md", "b.md"))
    assert (code, out) == (3, "")
    assert err == "slug-twinread: error: no ATX headings found in --markdown a.md, b.md\n"
    code, out, err = run(capsys, *PY, *md("nope1.md", "nope2.md"))
    assert (code, out) == (3, "")
    assert "nope1.md" in err and "nope2.md" in err and len(err.splitlines()) == 2


def test_no_headings_is_not_an_error(capsys):
    write("a.md", "text\n")
    write("b.md", "# ok\n")
    code, out, err = run(capsys, *PY, *md("a.md", "b.md"))
    assert (code, err) == (0, "") and "1 file with no headings: a.md\n" in out


def test_stdin_only_once(capsys, monkeypatch):
    set_stdin(monkeypatch, "# ok\n")
    code, out, err = run(capsys, *PY, *md("-", "-"))
    assert (code, out) == (3, "") and "--markdown - (standard input) can be given only once" in err


def test_not_with_file_or_titles(capsys):
    write("a.md", "# ok\n")
    for extra in (["--file", "a.md"], ["Title"]):
        code, out, err = run(capsys, *extra, *md("a.md", "a.md"))
        assert (code, out) == (3, "")
        assert "--markdown cannot be combined with TITLE arguments or --file" in err


def test_fewer_than_two_libraries(capsys):
    write("a.md", "# ok\n")
    write("b.md", "# ok\n")
    code, out, err = run(capsys, "--libs", "python-markdown", *md("a.md", "b.md"))
    assert code == 2 and "fewer than 2 libraries are available for 2 of 2 files" in err
    assert "b.md: not compared" in out and "no differences" not in out
    code, _, _ = run(capsys, "--libs", "python-markdown", *md("a.md", "b.md", "nope.md"))
    assert code == 3  # the most severe one


def test_library_that_fails_on_one_file_is_reported_there(capsys, monkeypatch):
    write("a.md", "# ok\n")
    write("b.md", "# broken\n")
    real = libs._python_anchor

    def fake(name, document, *rest):
        if name == "pymdownx-lower" and "broken" in document:
            raise ValueError("boom")
        return real(name, document, *rest)

    monkeypatch.setattr(libs, "_python_anchor", fake)
    code, out, _ = run(capsys, "--libs", PY[1] + ",pymdownx-lower", *md("a.md", "b.md"))
    assert code == 0 and "skipped: none" in out
    assert "b.md: 0 of 1 titles slugged differently\n  skipped for this file: pymdownx-lower (failed: boom)\n" in out
    assert "1 file with no differences" in out


# --- file names that cannot be printed as they are ---------------------------------------------------


@pytest.mark.parametrize("name", ["a\x1b[2J\nslug-twinread: error: fake.md", "\u202egnp.md"])
def test_control_characters_in_file_names_do_not_reach_the_terminal(capsys, name):
    write(f"docs/{name}", b"\xff")
    write("docs/b.md", "# ok\n")
    write(f"empty/{name}", "text\n")
    for argv in (["--markdown", "docs"], ["--markdown", f"docs/{name}"], ["--markdown", "empty"]):
        code, out, err = run(capsys, *PY, *argv)
        assert code == 3 and err.count("\n") == 1
        assert not set("\x1b\u202e") & set(out + err)
    _, out, _ = run(capsys, *PY, "--json", "--markdown", "docs")
    assert f"docs/{name}" in files_of(out)


def test_a_file_name_that_is_not_utf8_does_not_stop_the_others():
    """On Linux such a name arrives as a lone surrogate, which UTF-8 output cannot encode."""
    write("docs/b.md", "# ok\n")
    try:
        write(os.fsdecode(b"docs/\xff.md"), "# ok\n")
    except OSError:  # macOS refuses the name: walk to one that does not exist instead
        listed = "import slug_twinread.cli as c; f = c.find_markdown_files; " \
                 "c.find_markdown_files = lambda d: (f(d)[0] + ['docs/\\udcff.md'], []); "
    else:
        listed = "import slug_twinread.cli as c; "
    for json_output in ([], ["--json"]):
        argv = [*PY, "--markdown", "docs", *json_output]
        proc = subprocess.run([sys.executable, "-c", f"{listed}raise SystemExit(c.main({argv!r}))"], capture_output=True)
        assert proc.returncode in (0, 3) and b"Traceback" not in proc.stderr
        out = proc.stdout.decode("utf-8")
        assert ("2 files, " in out) if not json_output else sorted(files_of(out)) == ["docs/b.md", "docs/\udcff.md"]


# --- one Node process ------------------------------------------------------------------------------


def test_fifty_files_start_node_once_and_are_quick(capsys, monkeypatch):
    for i in range(50):
        write(f"docs/p{i:02}.md", "".join(f"## Part {j} 章節 {i}\n\ntext\n\n" for j in range(20)))
    calls = []
    real = libs.subprocess.run
    monkeypatch.setattr(libs.subprocess, "run", lambda *a, **k: calls.append(a) or real(*a, **k))
    start = time.monotonic()
    _, out, _ = run(capsys, "--json", "--markdown", "docs")
    assert time.monotonic() - start < 60
    report = json.loads(out)
    assert report["summary"]["files"] == 50 and report["summary"]["titles"]["inputs"] == 1000
    require_node(report)
    assert len(calls) == 1
    assert [f["inputs"][3]["results"]["github-slugger"] for f in report["files"]] == [f"part-3-章節-{i}" for i in range(50)]


def test_node_runner_behind_a_symbolic_link(capsys, monkeypatch, tmp_path):
    link = tmp_path / "linked"
    link.symlink_to(libs.RUNNER.parent, target_is_directory=True)
    monkeypatch.setattr(libs, "RUNNER", link / "js_runner.js")
    for name in "abc":
        write(f"{name}.md", f"# {name}\n")
    _, out, _ = run(capsys, "--json", *md("a.md", "b.md", "c.md"))
    report = json.loads(out)
    require_node(report)
    assert [f["inputs"][0]["results"]["github-slugger"] for f in report["files"]] == ["a", "b", "c"]


@pytest.mark.parametrize("reason", ["node failed: crash", libs.NODE_TIMED_OUT])
def test_node_failure_costs_only_the_file_it_failed_on(monkeypatch, reason):
    """The process gives one answer, then dies whenever it reaches "bad"."""

    def fake(args, requests):
        out = ""
        for r in requests:
            if r["titles"] == ["bad"]:
                return out, reason
            out += json.dumps({"libraries": {"slugify": {"version": "1"}}, "results": {"slugify": r["titles"]}}) + "\n"
        return out, None

    monkeypatch.setattr(libs, "_call_node", fake)
    got = libs.run_many([([t], None) for t in ["a", "b", "bad", "c"]], "url", ["slugify"])
    assert [data["results"].get("slugify") for _, data in got] == [["a"], ["b"], None, ["c"]]
    assert got[2][0][0]["reason"] == reason


def test_node_that_never_answers_is_given_up_after_a_few_files(monkeypatch):
    calls = []
    monkeypatch.setattr(libs, "_call_node", lambda args, requests: calls.append(args) or ("", libs.NODE_TIMED_OUT))
    got = libs.run_many([([str(i)], None) for i in range(50)], "url", ["python-slugify", "slugify"])
    assert len(calls) == libs.NODE_HANG_LIMIT
    assert len(got) == 50 and all(data["results"] == {"python-slugify": [str(i)]} for i, (_, data) in enumerate(got))
    assert got[2][0][1]["reason"] == "node timed out" and got[3][0][1]["reason"] == "node timed out on 3 other files"


def test_node_timeout_keeps_the_answers_already_written(monkeypatch):
    def timeout(cmd, **kwargs):
        raise libs.subprocess.TimeoutExpired(cmd, 60, output='{"a": "é"}\n{"b"'.encode())

    monkeypatch.setattr(libs.shutil, "which", lambda name: "node")
    monkeypatch.setattr(libs.subprocess, "run", timeout)
    assert libs._call_node([], []) == ('{"a": "é"}\n{"b"', "node timed out")


# --- the README example -----------------------------------------------------------------------------


def test_readme_example_is_real_output(capsys):
    readme = (TESTS.parent / "README.md").read_text(encoding="utf-8")
    section = readme.split("## Check several files", 1)[1]
    block = re.search(r"```text\n\$ slug-twinread (.*?)\n(.*?)```", section, re.S)
    write("docs/index.md", "# Welcome\n\n## Getting Started\n")
    write("docs/install.md", "---\ntitle: Install guide\n---\n# 安裝與設定\n\n## Getting Started\n")
    write("docs/notes/draft.md", "Nothing here yet.\n")
    _, out, _ = run(capsys, *block.group(1).split())
    if "skipped: none" not in out:
        skip_or_fail("mdit-vue is not available")
    assert out == block.group(2)
