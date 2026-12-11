"""--markdown: which lines are taken as headings."""

from slug_twinread import cli
from slug_twinread.markdown_input import extract_headings


def titles(text):
    return [t for _, t in extract_headings(text)]


def test_atx_levels_1_to_6():
    text = "\n".join("#" * n + f" H{n}" for n in range(1, 8))
    got = extract_headings(text)
    assert [t for _, t in got] == ["H1", "H2", "H3", "H4", "H5", "H6"]
    assert got[2][0] == "### H3"


def test_needs_space_after_hashes():
    assert titles("#nospace\n# yes") == ["yes"]


def test_up_to_three_leading_spaces():
    got = extract_headings("   ## three\n    ## four")
    assert got == [("## three", "three")]


def test_fenced_code_is_skipped():
    text = "\n".join(
        [
            "# before",
            "```",
            "# in backticks",
            "```",
            "~~~~",
            "# in tildes",
            "~~~",
            "# still in tildes (closing fence too short)",
            "~~~~~",
            "````md",
            "```",
            "# inside a longer fence",
            "````",
            "# after",
        ]
    )
    assert titles(text) == ["before", "after"]


def test_unclosed_fence_runs_to_end():
    assert titles("# a\n```\n# b\n") == ["a"]


def test_front_matter_skipped():
    assert titles("---\ntitle: x\n# not a heading\n---\n# real") == ["real"]
    assert titles("---\n# fm\n...\n# real") == ["real"]


def test_setext_not_taken():
    assert titles("Title\n=====\n\nOther\n-----\n# atx") == ["atx"]


def test_closing_sequence():
    assert titles("## Foo ##") == ["Foo"]
    assert titles("# C#") == ["C#"]
    assert titles("# ###") == [""]
    assert titles("#") == [""]
    assert extract_headings("## Foo ##   ")[0] == ("## Foo ##   ", "Foo")


def test_bom_and_crlf():
    assert titles("﻿# One\r\n# Two\r\n") == ["One", "Two"]


def test_no_headings_exit_3(tmp_path, capsys):
    f = tmp_path / "page.md"
    f.write_text("no headings here\n\n```\n# fenced\n```\n", encoding="utf-8")
    assert cli.main(["--markdown", str(f)]) == 3
    out, err = capsys.readouterr()
    assert out == "" and "no ATX headings" in err


# --- 2: only top-level headings ------------------------------------------------------------


def test_list_continuation_heading_is_skipped():
    assert titles("- item\n  ## Install\n\n# Install") == ["Install"]
    assert titles("1. item\n\n   ## In item\n\n## Top") == ["Top"]
    assert titles("- item\nlazy text\n  ## still in item\n\n# Top") == ["Top"]


def test_heading_after_list_is_kept():
    assert titles("- a\n- b\n# After") == ["After"]
    assert titles("- a\n\nparagraph\n\n## After") == ["After"]
    assert titles("* * *\n## After break") == ["After break"]


def test_fence_inside_list_item():
    assert titles("- a\n  ```\n  # code\n  ```\n# Top") == ["Top"]
    assert titles("- a\n  ```\n# Closes item\n") == ["Closes item"]


def test_html_comment_and_blocks_are_skipped():
    assert titles("<!--\n# Install\n-->\n\n# Install") == ["Install"]
    assert titles("<!-- one line -->\n# Kept") == ["Kept"]
    assert titles("<div>\n# raw html\n</div>\n\n# Kept") == ["Kept"]
    assert titles("<pre>\n# raw\n\n# still raw\n</pre>\n# Kept") == ["Kept"]


def test_ordered_list_not_starting_at_1_does_not_interrupt_paragraph():
    assert titles("text\n2026. not a list\n  ## H") == ["H"]


def test_tab_after_list_marker_uses_tab_stop_for_content_column():
    # "-\t" puts the item's content at column 4, so a 2-space-indented heading is outside the item
    assert [t for _, t in extract_headings("-\titem\n  ## Visible\n# End\n")] == ["Visible", "End"]
