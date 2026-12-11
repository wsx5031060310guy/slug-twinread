"""Every title x every library against the values measured on 2026-12-11 (tests/expected.json)."""

import json
from pathlib import Path

import pytest

from conftest import skip_or_fail
from slug_twinread import libs

TESTS = Path(__file__).parent
EXPECTED = json.loads((TESTS / "expected.json").read_text(encoding="utf-8"))
TITLES = EXPECTED["titles"]


def require_ok(libraries):
    """Node libraries come from tests/node_modules; skip when missing, but fail on CI."""
    missing = [f"{lib['name']}: {lib['reason']}" for lib in libraries if lib["status"] != "ok"]
    if missing:
        skip_or_fail("; ".join(missing))


@pytest.fixture(scope="module")
def url_run():
    return libs.run(TITLES, "url", js_paths=[TESTS])


@pytest.fixture(scope="module")
def anchor_run():
    return libs.run(TITLES, "anchor", js_paths=[TESTS])


def test_titles_file_matches_expected():
    lines = [line.rstrip("\r") for line in (TESTS / "titles.txt").read_text(encoding="utf-8").split("\n")]
    assert [line for line in lines if line] == TITLES
    assert len(TITLES) == 34 and len(set(TITLES)) == 33


def test_python_url_libraries_need_no_node():
    libraries, data = libs.run(TITLES, "url", libs=libs.PY_URL, js_paths=[TESTS])
    assert [lib["status"] for lib in libraries] == ["ok"] * 3
    for name in libs.PY_URL:
        assert data["results"][name] == EXPECTED["url"][name], name


@pytest.mark.parametrize("name", libs.URL_LIBS)
def test_url(url_run, name):
    libraries, data = url_run
    lib = next(lib for lib in libraries if lib["name"] == name)
    require_ok([lib])
    for i, title in enumerate(TITLES):
        assert data["results"][name][i] == EXPECTED["url"][name][i], (name, title)


def test_url_versions(url_run):
    libraries, _ = url_run
    require_ok(libraries)
    versions = {lib["name"]: lib["version"] for lib in libraries}
    v = EXPECTED["versions"]
    assert versions == {
        "python-slugify": v["python-slugify"],
        "django": v["django"],
        "django-unicode": v["django"],
        "slugify": v["slugify"],
        "slugify-strict": v["slugify"],
        "@sindresorhus/slugify": v["@sindresorhus/slugify"],
    }


@pytest.mark.parametrize("reading", ["document", "single", "base"])
@pytest.mark.parametrize("name", libs.ANCHOR_LIBS)
def test_anchor(anchor_run, name, reading):
    libraries, data = anchor_run
    lib = next(lib for lib in libraries if lib["name"] == name)
    require_ok([lib])
    got = data["results" if reading == "document" else reading][name]
    for i, title in enumerate(TITLES):
        assert got[i] == EXPECTED["anchor"][name][reading][i], (name, reading, title)


def test_anchor_heading_text(anchor_run):
    libraries, data = anchor_run
    require_ok(libraries)
    assert data["heading_text"]["python-markdown"] == EXPECTED["heading_text"]["python-markdown"]
    assert data["heading_text"]["markdown-it"] == EXPECTED["heading_text"]["markdown-it"]


def test_anchor_versions(anchor_run):
    libraries, _ = anchor_run
    require_ok(libraries)
    v = EXPECTED["versions"]
    assert {lib["name"]: lib["version"] for lib in libraries} == {
        "python-markdown": v["markdown"],
        "python-markdown-unicode": v["markdown"],
        "pymdownx": v["pymdown-extensions"],
        "pymdownx-lower": v["pymdown-extensions"],
        "github-slugger": v["github-slugger"],
        "markdown-it-anchor": v["markdown-it-anchor"],
        "mdit-vue": v["@mdit-vue/shared"],
    }


def test_document_shape():
    assert libs.heading_document(["a", "b"]) == "# a\n\n# b\n"


def test_missing_node_skips_js(monkeypatch):
    monkeypatch.setattr(libs.shutil, "which", lambda name: None)
    libraries, data = libs.run(["Hello"], "url", js_paths=[TESTS])
    reasons = {lib["name"]: lib["reason"] for lib in libraries if lib["status"] != "ok"}
    assert reasons == {n: "node not found" for n in ["slugify", "slugify-strict", "@sindresorhus/slugify"]}
    assert set(data["results"]) == set(libs.PY_URL)


def test_missing_package_reason(tmp_path):
    libraries, _ = libs.run(["Hello"], "url", libs=["slugify", "django"], js_paths=[tmp_path])
    lib = libraries[1]
    if lib["reason"] == "node not found":
        skip_or_fail("node not found")
    assert lib == {"name": "slugify", "status": "skipped", "version": None, "reason": libs.NOT_INSTALLED}


def test_missing_markdown_it_reason(tmp_path):
    libraries, _ = libs.run(["Hello"], "anchor", libs=["github-slugger", "mdit-vue"], js_paths=[tmp_path])
    if libraries[0]["reason"] == "node not found":
        skip_or_fail("node not found")
    expected = "not installed: markdown-it (run slug-twinread --install-js, or run from a project that has it)"
    assert [lib["reason"] for lib in libraries] == [expected, expected]


# --- 20: CI being set (even empty) turns a skip into a failure -----------------------------------


@pytest.mark.parametrize("value", ["", "true", "1"])
def test_skip_or_fail_fails_when_ci_is_set(monkeypatch, value):
    monkeypatch.setenv("CI", value)
    with pytest.raises(pytest.fail.Exception):
        skip_or_fail("node not found")


def test_skip_or_fail_skips_without_ci(monkeypatch):
    monkeypatch.delenv("CI", raising=False)
    with pytest.raises(pytest.skip.Exception):
        skip_or_fail("node not found")


def test_missing_package_tests_fail_on_ci_without_node(monkeypatch, tmp_path):
    monkeypatch.setenv("CI", "")
    monkeypatch.setattr(libs.shutil, "which", lambda name: None)
    with pytest.raises(pytest.fail.Exception):
        test_missing_package_reason(tmp_path)
    with pytest.raises(pytest.fail.Exception):
        test_missing_markdown_it_reason(tmp_path)
