"""README, SKILL.md and sdist contents: what the docs promise matches what the tool prints.

`python tests/test_docs.py --update` reruns the README console examples and pastes the real output.
"""

import contextlib
import io
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest
import yaml

from slug_twinread import cli
from slug_twinread.libs import cache_dir

TESTS = Path(__file__).parent
ROOT = TESTS.parent
README = ROOT / "README.md"
SKILL = ROOT / "skills" / "slug-twinread" / "SKILL.md"
CONSOLE = re.compile(r"^(`{3,})console\n(.*?)^\1$", re.M | re.S)


def console_examples(text):
    """[(start, end, files, argv, output)] for every `$ slug-twinread ...` with output in a console block."""
    out = []
    for block in CONSOLE.finditer(text):
        body_start = block.start(2)
        files, cmd = {}, None
        pos = body_start
        for chunk in re.split(r"(?m)^(?=\$ )", block.group(2)):
            if chunk.startswith("$ "):
                first, _, rest = chunk.partition("\n")
                argv = shlex.split(first[2:])
                if argv[0] == "cat":
                    files[argv[1]] = rest
                elif argv[0] == "slug-twinread" and rest:
                    out.append((pos + len(first) + 1, pos + len(chunk), dict(files), argv[1:], rest))
            pos += len(chunk)
    return out


def run_example(workdir, files, argv):
    """Run the CLI in `workdir` with the Node libraries of tests/ as the cache folder."""
    for name, content in files.items():
        p = workdir / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    old_cwd, old_cache = os.getcwd(), os.environ.get("XDG_CACHE_HOME")
    os.environ["XDG_CACHE_HOME"] = str(workdir / ".cache")
    cache_dir().parent.mkdir(parents=True, exist_ok=True)
    if not cache_dir().exists():
        cache_dir().symlink_to(TESTS, target_is_directory=True)
    os.chdir(workdir)
    buf = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            cli.main(argv)
            buf.flush()
    finally:
        os.chdir(old_cwd)
        if old_cache is None:
            del os.environ["XDG_CACHE_HOME"]
        else:
            os.environ["XDG_CACHE_HOME"] = old_cache
    return buf.buffer.getvalue().decode("utf-8")


def test_readme_examples_are_real_output(tmp_path):
    examples = console_examples(README.read_text(encoding="utf-8"))
    assert len(examples) == 3
    for _, _, files, argv, expected in examples:
        got = run_example(tmp_path, files, argv)
        if "skipped: none" not in got:
            from conftest import skip_or_fail

            skip_or_fail(next(line for line in got.splitlines() if line.startswith("skipped:")))
        assert got == expected, argv


# --- 12: extracted headings only approximate the page ---------------------------------------------


def test_reference_link_heading_differs_from_full_page(tmp_path):
    import markdown

    page = "# [Go][r]\n\n[r]: /path\n"
    assert 'id="go"' in markdown.markdown(page, extensions=["toc"])
    got = run_example(tmp_path, {"p.md": page}, ["--markdown", "p.md", "--libs", "python-markdown,python-markdown-unicode"])
    assert "SAME  [Go][r]  gor from all 2" in got


def test_docs_do_not_promise_the_real_page_ids():
    readme, skill = README.read_text(encoding="utf-8"), SKILL.read_text(encoding="utf-8")
    assert "the anchors are the ones the page really gets" not in readme
    assert "so the ids are the ones the page gets" not in skill
    for text in (readme, skill):
        assert "`# [Go][r]`" in text and "`gor`" in text and "approximat" in text


# --- 13: the skill's YAML description is complete --------------------------------------------------


def test_skill_front_matter_description_is_complete():
    front = SKILL.read_text(encoding="utf-8").split("---\n")[1]
    meta = yaml.safe_load(front)
    assert meta["name"] == "slug-twinread"
    assert "#anchors differ, come out empty, or collide" in meta["description"]
    assert meta["description"].endswith("before switching or upgrading a slug library.")


# --- 14: Django keeps the ASCII it can decompose --------------------------------------------------


def test_readme_does_not_claim_django_empties_every_non_ascii_title(tmp_path):
    readme = README.read_text(encoding="utf-8")
    assert "Django drops every non-ASCII title" not in readme
    assert "Every article URL changes" not in readme
    got = run_example(tmp_path, {}, ["--libs", "python-slugify,django", "café", "2026"])
    assert "SAME  café  cafe from all 2" in got
    assert "`café` becomes `cafe`" in readme


# --- 15, 16: the skill explains empty anchors and _N correctly -------------------------------------


def test_skill_explains_empty_anchor_base_and_numbering():
    skill = SKILL.read_text(encoding="utf-8")
    assert "the title produces no usable URL or anchor" not in skill
    assert "the heading still gets a linkable id" in skill
    assert "changes when a heading is added above it" not in skill
    assert "a heading that also gets a number" in skill


def test_readme_numbering_text():
    readme = README.read_text(encoding="utf-8")
    assert "so a heading added above changes it" not in readme
    assert "a heading that also gets a number is added above it" in readme


# --- 17: percent-decoding is for grouping; links need the real id -----------------------------------


def test_readme_does_not_say_browsers_match_the_decoded_id():
    readme = README.read_text(encoding="utf-8")
    assert "browsers also match a fragment against the decoded id" not in readme
    assert "`#c++` does not reach `id=\"c%2B%2B\"`" in readme
    assert "use the real ids in `results`" in readme


# --- 19: the sdist carries what the tests need ------------------------------------------------------


def test_sdist_contains_test_data(tmp_path):
    uv = shutil.which("uv")
    if uv is None:
        from conftest import skip_or_fail

        skip_or_fail("uv not found")
    src = tmp_path / "src-copy"
    shutil.copytree(ROOT, src, ignore=shutil.ignore_patterns("node_modules", ".venv", "dist", "*.egg-info", "__pycache__", ".pytest_cache"))
    proc = subprocess.run([uv, "build", "--sdist", "-q", "-o", str(tmp_path / "dist")], cwd=src, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    (sdist,) = (tmp_path / "dist").glob("*.tar.gz")
    with tarfile.open(sdist) as tar:
        names = {Path(n).relative_to(Path(n).parts[0]).as_posix() for n in tar.getnames() if len(Path(n).parts) > 1}
    for f in ["expected.json", "titles.txt", "package.json", "package-lock.json", "test_libs.py"]:
        assert f"tests/{f}" in names, f


if __name__ == "__main__" and sys.argv[1:] == ["--update"]:
    import tempfile

    text = README.read_text(encoding="utf-8")
    for start, end, files, argv, _ in reversed(console_examples(text)):
        with tempfile.TemporaryDirectory() as d:
            text = text[:start] + run_example(Path(d), files, argv) + text[end:]
    README.write_text(text, encoding="utf-8")
