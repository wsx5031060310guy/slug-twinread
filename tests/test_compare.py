"""Grouping, empty slugs, collisions, notes and per-library counts on synthetic results."""

from slug_twinread import compare
from slug_twinread.compare import NUMBERED_TEXT, build_report, display, quote


def lib(name):
    return {"name": name, "status": "ok", "version": "1", "reason": None}


def url_report(titles, results, skipped=()):
    libraries = [lib(n) for n in results] + [
        {"name": n, "status": "skipped", "version": None, "reason": "x"} for n in skipped
    ]
    return build_report("0", "url", libraries, titles, {"results": results, "base": results})


def anchor_report(titles, results, base=None, heading_text=None, single=None):
    base = base or results
    data = {
        "results": results,
        "base": base,
        "single": single or base,
        "heading_text": heading_text if heading_text is not None else {},
    }
    return build_report("0", "anchor", [lib(n) for n in results], titles, data)


def codes(entry):
    return [n["code"] for n in entry["notes"]]


# --- grouping -----------------------------------------------------------------


def test_groups_in_standard_order_of_first_library():
    r = url_report(["X"], {"python-slugify": ["a"], "django": ["b"], "slugify": ["a"]})
    e = r["inputs"][0]
    assert e["status"] == "differ"
    assert e["groups"] == [{"value": "a", "libs": ["python-slugify", "slugify"]}, {"value": "b", "libs": ["django"]}]


def test_same_when_one_group_and_case_sensitive():
    r = url_report(["X"], {"python-slugify": ["a"], "django": ["a"]})
    assert r["inputs"][0]["status"] == "same"
    r = url_report(["X"], {"python-slugify": ["a"], "django": ["A"]})
    assert r["inputs"][0]["status"] == "differ"


def test_skipped_libraries_are_ignored():
    r = url_report(["X"], {"python-slugify": ["a"], "django": ["a"]}, skipped=["slugify"])
    assert r["inputs"][0]["status"] == "same"
    assert list(r["inputs"][0]["results"]) == ["python-slugify", "django"]


def test_percent_decoded_value_groups_with_unicode():
    r = anchor_report(["安裝"], {"github-slugger": ["安裝"], "markdown-it-anchor": ["%E5%AE%89%E8%A3%9D"]})
    e = r["inputs"][0]
    assert e["status"] == "same"
    assert e["decoded"] == {"markdown-it-anchor": "安裝"}
    assert e["results"]["markdown-it-anchor"] == "%E5%AE%89%E8%A3%9D"
    assert codes(e) == ["percent_encoded"]
    assert e["notes"][0]["text"] == "markdown-it-anchor writes this id percent-encoded: %E5%AE%89%E8%A3%9D"


def test_percent_encoded_plus_does_not_join_c_c():
    r = anchor_report(["C++"], {"github-slugger": ["c-c"], "markdown-it-anchor": ["c%2B%2B"]})
    e = r["inputs"][0]
    assert e["groups"] == [{"value": "c-c", "libs": ["github-slugger"]}, {"value": "c++", "libs": ["markdown-it-anchor"]}]


def test_no_percent_note_when_nothing_encoded():
    r = anchor_report(["abc"], {"github-slugger": ["abc"], "markdown-it-anchor": ["abc"]})
    assert r["inputs"][0]["decoded"] == {} and codes(r["inputs"][0]) == []


def test_invalid_percent_sequence_kept_raw():
    r = anchor_report(["x"], {"github-slugger": ["%ff"], "markdown-it-anchor": ["%ff"]})
    assert r["inputs"][0]["status"] == "same"


# --- empty --------------------------------------------------------------------


def test_url_empty():
    r = url_report(["日本"], {"python-slugify": ["ri-ben"], "django": [""], "slugify": [""]})
    e = r["inputs"][0]
    assert e["empty"] == ["django", "slugify"]
    assert e["notes"] == [{"code": "empty", "text": "empty slug in django, slugify"}]


def test_empty_even_when_all_agree():
    r = url_report(["🎉"], {"python-slugify": [""], "django": [""]})
    e = r["inputs"][0]
    assert e["status"] == "same" and codes(e) == ["empty"]
    assert r["summary"]["empty"] == 1


def test_anchor_empty_uses_base_python_numbered_and_github_suffix():
    titles = ["中文", "日本"]
    results = {"python-markdown": ["_1", "_2"], "github-slugger": ["", "-1"], "mdit-vue": ["中文", "日本"]}
    base = {"python-markdown": ["", ""], "github-slugger": ["", ""], "mdit-vue": ["中文", "日本"]}
    r = anchor_report(titles, results, base)
    for e in r["inputs"]:
        assert e["empty"] == ["python-markdown", "github-slugger"]
        assert codes(e) == ["empty", "numbered"]
        assert e["collisions"] == []  # empty slugs never count as collisions
    assert r["inputs"][1]["notes"][1]["text"].startswith("Python-Markdown turns an empty slug into _1, _2")


def test_numbered_only_for_python_libraries():
    r = anchor_report(["!!"], {"python-markdown": ["x"], "github-slugger": [""]}, {"python-markdown": ["x"], "github-slugger": [""]})
    assert codes(r["inputs"][0]) == ["empty"]


# --- collisions ---------------------------------------------------------------


def test_url_collisions_are_symmetric():
    titles = ["Hello World!", "Hello, World", "hello world"]
    r = url_report(titles, {"python-slugify": ["hello-world"] * 3, "slugify": ["Hello-World!", "Hello-World", "hello-world"]})
    a, b, c = r["inputs"]
    assert a["collisions"] == [{"libs": ["python-slugify"], "with": ["Hello, World", "hello world"]}]
    assert b["collisions"] == [{"libs": ["python-slugify"], "with": ["Hello World!", "hello world"]}]
    assert c["collisions"] == [{"libs": ["python-slugify"], "with": ["Hello World!", "Hello, World"]}]
    assert a["notes"][0]["text"] == 'same slug as "Hello, World", "hello world" in python-slugify'


def test_url_collision_libraries_with_different_partners_get_separate_lines():
    titles = ["a b", "a-b", "a_b"]
    results = {"python-slugify": ["a-b", "a-b", "a-b"], "django": ["a-b", "a-b", "a_b"]}
    r = url_report(titles, results)
    first = r["inputs"][0]
    assert first["collisions"] == [
        {"libs": ["python-slugify"], "with": ["a-b", "a_b"]},
        {"libs": ["django"], "with": ["a-b"]},
    ]
    assert codes(first) == ["collision", "collision"]


def test_anchor_collision_only_on_later_title():
    titles = ["Hello World!", "Hello, World"]
    results = {"python-markdown": ["hello-world", "hello-world_1"], "markdown-it-anchor": ["hello-world!", "hello%2C-world"]}
    base = {"python-markdown": ["hello-world", "hello-world"], "markdown-it-anchor": ["hello-world!", "hello%2C-world"]}
    r = anchor_report(titles, results, base)
    a, b = r["inputs"]
    assert a["collisions"] == [] and "collision" not in codes(a)
    assert b["collisions"] == [{"libs": ["python-markdown"], "with": ["Hello World!"]}]
    assert b["notes"][0]["text"] == 'same slug as "Hello World!" in python-markdown: the anchor gets a suffix'


def test_anchor_collision_uses_decoded_base():
    titles = ["a,b", "a%2Cb"]
    base = {"markdown-it-anchor": ["a%2Cb", "a,b"], "github-slugger": ["ab", "a2cb"]}
    r = anchor_report(titles, base, base)
    assert r["inputs"][1]["collisions"] == [{"libs": ["markdown-it-anchor"], "with": ["a,b"]}]


def test_identical_titles_not_a_url_collision():
    r = url_report(["Getting Started", "Getting Started"], {"python-slugify": ["getting-started"] * 2, "django": ["getting-started"] * 2})
    assert all(e["collisions"] == [] and e["notes"] == [] for e in r["inputs"])


def test_identical_titles_are_repeat_in_anchor():
    titles = ["Getting Started", "Getting Started"]
    results = {"python-markdown": ["getting-started", "getting-started_1"], "github-slugger": ["getting-started", "getting-started-1"]}
    base = {"python-markdown": ["getting-started"] * 2, "github-slugger": ["getting-started"] * 2}
    r = anchor_report(titles, results, base)
    a, b = r["inputs"]
    assert codes(a) == [] and b["collisions"] == []
    assert b["notes"] == [
        {
            "code": "repeat",
            "text": "same title as an earlier heading: the anchor gets a suffix in python-markdown, github-slugger",
        }
    ]
    assert r["summary"]["collisions"] == 0


# --- heading text notes ---------------------------------------------------------


def test_heading_text_note_when_parsers_disagree():
    ht = {"python-markdown": ["C++ vs C"], "markdown-it": ["C++ vs C#"]}
    r = anchor_report(["C++ vs C#"], {"python-markdown": ["c-vs-c"], "github-slugger": ["c-vs-c"]}, heading_text=ht)
    e = r["inputs"][0]
    assert codes(e) == ["heading_text"]
    assert e["notes"][0]["text"] == 'Python-Markdown reads the heading text as "C++ vs C", markdown-it as "C++ vs C#"'
    assert e["heading_text"] == {"python-markdown": "C++ vs C", "markdown-it": "C++ vs C#"}


def test_markdown_text_note_when_markdown_changes_the_text():
    ht = {"python-markdown": ["粗體 標題"], "markdown-it": ["粗體 標題"]}
    r = anchor_report(["**粗體** 標題"], {"python-markdown": ["_1"], "github-slugger": ["粗體-標題"]}, {"python-markdown": ["x"], "github-slugger": ["粗體-標題"]}, ht)
    e = r["inputs"][0]
    assert codes(e) == ["markdown_text"]
    assert e["notes"][0]["text"] == 'heading text after Markdown: "粗體 標題"'


def test_no_text_note_when_only_surrounding_spaces_differ():
    ht = {"python-markdown": ["標題"], "markdown-it": ["標題"]}
    r = anchor_report(["  標題"], {"python-markdown": ["x"], "github-slugger": ["x"]}, heading_text=ht)
    assert codes(r["inputs"][0]) == []


def test_url_mode_has_no_anchor_keys():
    e = url_report(["a"], {"python-slugify": ["a"], "django": ["a"]})["inputs"][0]
    assert "single" not in e and "heading_text" not in e


def test_note_order():
    titles = ["x", "!!"]
    results = {"python-markdown": ["x", "_1"], "github-slugger": ["x", "x-1"], "markdown-it-anchor": ["x", "%21%21"]}
    base = {"python-markdown": ["x", ""], "github-slugger": ["x", "x"], "markdown-it-anchor": ["x", "%21%21"]}
    ht = {"python-markdown": ["x", "!"], "markdown-it": ["x", "!!"]}
    r = anchor_report(titles, results, base, ht)
    assert codes(r["inputs"][1]) == ["empty", "numbered", "collision", "percent_encoded", "heading_text"]


# --- per library and summary ----------------------------------------------------------


def test_per_library_counts_and_summary():
    titles = ["Hello World!", "Hello, World", "日本", "ok"]
    results = {
        "python-slugify": ["hello-world", "hello-world", "ri-ben", "ok"],
        "django": ["hello-world", "hello-world", "", "ok"],
        "slugify": ["Hello-World!", "Hello-World", "", "ok"],
    }
    r = url_report(titles, results)
    assert r["per_library"] == [
        {"name": "python-slugify", "empty": 0, "collisions": 2},
        {"name": "django", "empty": 1, "collisions": 2},
        {"name": "slugify", "empty": 1, "collisions": 0},
    ]
    assert r["summary"] == {"inputs": 4, "differ": 3, "empty": 1, "collisions": 2}


def test_per_library_anchor_counts_only_later_title():
    titles = ["a b", "a-b"]
    base = {"python-markdown": ["a-b", "a-b"], "github-slugger": ["a-b", "ab"]}
    r = anchor_report(titles, base, base)
    assert r["per_library"][0] == {"name": "python-markdown", "empty": 0, "collisions": 1}


# --- display ----------------------------------------------------------------------------


def test_display_rules():
    assert display("plain title") == "plain title"
    assert display("") == '""'
    assert display("  spaces") == '"  spaces"'
    assert display("trail ") == '"trail "'
    assert display("zero​width") == '"zero\\u200bwidth"'
    assert display("tab\there") == '"tab\\u0009here"'
    assert display('say "hi"') == 'say "hi"'  # quotes alone do not trigger quoting
    assert display(' say "hi" \\') == '" say \\"hi\\" \\\\"'
    assert quote('a"b\\c') == '"a\\"b\\\\c"'
    assert quote("x") == '"x"'


# --- review fixes ----------------------------------------------------------------------------


def test_collisions_do_not_scan_every_pair(monkeypatch):
    # 5: with no collisions, decoding is linear in the number of titles, not quadratic.
    calls = []
    real = compare.decode
    monkeypatch.setattr(compare, "decode", lambda lib, v: calls.append(1) or real(lib, v))
    n = 400
    titles = [str(i) for i in range(n)]
    r = url_report(titles, {"django": titles, "django-unicode": titles})
    assert r["summary"]["collisions"] == 0
    assert len(calls) <= 10 * n


def test_collision_partners_in_input_order_without_duplicates():
    titles = ["c", "a", "b", "a", "x"]
    results = {"python-slugify": ["k", "k", "k", "k", "x"], "django": ["c", "a", "b", "a", "x"]}
    r = url_report(titles, results)
    assert r["inputs"][0]["collisions"] == [{"libs": ["python-slugify"], "with": ["a", "b"]}]
    assert r["inputs"][2]["collisions"] == [{"libs": ["python-slugify"], "with": ["c", "a"]}]


def test_repeat_lists_only_libraries_whose_id_changed():
    # 6: pymdownx read the two lines differently and kept its id.
    titles = ["Foo", "Foo"]
    results = {"pymdownx": ["Foo-", "Foo"], "github-slugger": ["foo", "foo-1"]}
    single = {"pymdownx": ["Foo-", "Foo"], "github-slugger": ["foo", "foo"]}
    e = anchor_report(titles, results, single=single)["inputs"][1]
    assert e["notes"] == [
        {"code": "repeat", "text": "same title as an earlier heading: the anchor gets a suffix in github-slugger"}
    ]


def test_no_repeat_note_when_no_library_adds_a_suffix():
    titles = ["Foo", "Foo"]
    results = {"pymdownx": ["Foo-", "Foo"], "pymdownx-lower": ["foo-", "foo"]}
    assert codes(anchor_report(titles, results)["inputs"][1]) == []


def test_no_markdown_text_note_with_python_only():
    # 8: SPEC asks for markdown-it's text; Python-Markdown alone does not trigger it.
    ht = {"python-markdown": ["C"]}
    r = anchor_report(["C#"], {"python-markdown": ["c"], "pymdownx-lower": ["c"]}, heading_text=ht)
    assert codes(r["inputs"][0]) == []


def test_supplementary_format_character_as_surrogate_pair():
    # 9: U+E0001 LANGUAGE TAG (Cf) is written as two 4-digit escapes.
    assert display("a\U000e0001b") == '"a\\udb40\\udc01b"'
    assert quote("\U000e007f") == '"\\udb40\\udc7f"'


def test_numbered_text():
    # 16: only a heading that also gets a number shifts _N.
    assert NUMBERED_TEXT == (
        "Python-Markdown turns an empty slug into _1, _2, ... by position in the document, "
        "so this anchor changes when a heading that also gets a number is added above it"
    )


def test_fewer_than_two_libraries_not_compared():
    # 3: inputs and the available library's results are kept.
    r = url_report(["台灣", "b"], {"django": ["", "b"]})
    assert [e["status"] for e in r["inputs"]] == ["not_compared"] * 2
    assert r["summary"] == {"inputs": 2, "differ": 0, "empty": 1, "collisions": 0}


def test_many_identical_titles_stay_linear():
    import time

    n = 20000
    titles = ["Home"] * n + ["home!"]
    libs = [{"name": "python-slugify", "status": "ok"}, {"name": "django", "status": "ok"}]
    slugs = ["home"] * (n + 1)
    data = {"results": {"python-slugify": slugs, "django": slugs}, "base": {"python-slugify": slugs, "django": slugs}}
    start = time.perf_counter()
    report = build_report("0.1.0", "url", libs, titles, data)
    assert time.perf_counter() - start < 5
    last = report["inputs"][-1]
    assert any(note["code"] == "collision" and "Home" in note["text"] for note in last["notes"])
