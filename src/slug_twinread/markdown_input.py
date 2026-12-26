"""--markdown: find the Markdown files of a folder, and pick the top-level ATX headings out of a file, in order."""

import os
import re
import stat

MARKDOWN_SUFFIXES = (".md", ".markdown")
SKIPPED_FOLDER = "node_modules"

HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")
FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})")
CLOSING_SEQUENCE = re.compile(r"[ \t]+#+$")
LIST_ITEM = re.compile(r"^( {0,3})([-+*]|\d{1,9}[.)])(?=[ \t]|$)([ \t]*)")
THEMATIC_BREAK = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
BLOCK_QUOTE = re.compile(r"^ {0,3}>")
BLOCK_TAGS = (
    "address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir|div|"
    "dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|header|hr|html|iframe|legend|li|"
    "link|main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|summary|table|tbody|td|"
    "tfoot|th|thead|title|tr|track|ul"
)
BLANK = "blank"
# CommonMark HTML blocks 1-6: (start, end). End None means the block ends at a blank line.
HTML_BLOCKS = [
    (re.compile(r"^ {0,3}<(?:script|pre|style|textarea)(?=[ \t>]|$)", re.I), re.compile(r"</(?:script|pre|style|textarea)>", re.I)),
    (re.compile(r"^ {0,3}<!--"), re.compile(r"-->")),
    (re.compile(r"^ {0,3}<\?"), re.compile(r"\?>")),
    (re.compile(r"^ {0,3}<![A-Za-z]"), re.compile(r">")),
    (re.compile(r"^ {0,3}<!\[CDATA\["), re.compile(r"\]\]>")),
    (re.compile(r"^ {0,3}</?(?:" + BLOCK_TAGS + r")(?=[ \t/>]|$)", re.I), None),
]


def _closes(line, char, length):
    m = re.match(r"^ {0,3}(" + re.escape(char) + r"+)[ \t]*$", line)
    return bool(m) and len(m.group(1)) >= length


def _indent(line):
    return len(line) - len(line.lstrip(" "))


def _html_start(line):
    """None, or what ends the HTML block that starts on this line (BLANK, a regex, or "" if it ends here)."""
    for start, end in HTML_BLOCKS:
        m = start.match(line)
        if m:
            if end is None:
                return BLANK
            return "" if end.search(line, m.end()) else end
    return None


def _starts_block(line):
    return bool(
        HEADING.match(line)
        or FENCE_OPEN.match(line)
        or LIST_ITEM.match(line)
        or THEMATIC_BREAK.match(line)
        or BLOCK_QUOTE.match(line)
        or _html_start(line) is not None
    )


def _list_item(line, in_paragraph):
    """The content column of the list item starting on this line, or None."""
    if THEMATIC_BREAK.match(line):
        return None
    m = LIST_ITEM.match(line)
    if not m:
        return None
    rest = line[m.end():]
    if in_paragraph and (rest.strip() == "" or (m.group(2)[0].isdigit() and int(m.group(2)[:-1]) != 1)):
        return None  # an empty item or an ordered list not starting at 1 cannot interrupt a paragraph
    width = len(m.group(1)) + len(m.group(2))
    column = width
    for ch in m.group(3):  # a tab advances to the next multiple of 4 (CommonMark tab stops)
        column = column + 1 if ch == " " else (column // 4 + 1) * 4
    spaces = column - width
    return width + 1 if rest.strip() == "" or spaces > 4 else width + spaces


def find_markdown_files(folder):
    """Return (paths, errors): the regular .md and .markdown files below `folder` (any letter case),
    sorted by path, and an OSError for each folder or file that cannot be looked at.

    Folders starting with a dot, node_modules and symbolic links (to files or folders) are
    skipped, and so are Windows junctions; `folder` itself may be any of these, because the user named it."""
    paths, errors = [], []
    for root, dirs, files in os.walk(folder, onerror=errors.append):
        dirs[:] = [
            d for d in dirs
            if not d.startswith(".") and d != SKIPPED_FOLDER
            and not os.path.isjunction(os.path.join(root, d))  # Windows: os.walk() follows junctions
        ]
        for name in files:
            if not name.lower().endswith(MARKDOWN_SUFFIXES):
                continue
            path = os.path.join(root, name)
            try:
                if stat.S_ISREG(os.lstat(path).st_mode):
                    paths.append(path)
            except OSError as e:
                errors.append(e)
    return sorted(paths), errors


def extract_headings(text):
    """extract_numbered_headings() without the line numbers."""
    return [(line, title) for _, line, title in extract_numbered_headings(text)]


def extract_numbered_headings(text):
    """Return [(number, line, title)]: the 1-based line number in the file, the heading line used to
    build the document (leading spaces removed, `#` count kept) and the title shown in the report
    (closing sequence removed).

    Only top-level headings count: lines inside fenced code, HTML blocks (comments included)
    and list items are skipped. Headings in block quotes never match (they start with `>`)."""
    if text.startswith("﻿"):
        text = text[1:]
    lines = text.replace("\r\n", "\n").split("\n")
    start = 0
    if lines and lines[0] == "---":
        for i in range(1, len(lines)):
            if lines[i] in ("---", "..."):
                start = i + 1
                break
    out = []
    fence = None  # (char, length, column) while inside a fenced code block
    html_end = None  # BLANK or a regex while inside an HTML block
    item = None  # content column while inside a list item
    paragraph = False  # the previous line continues a paragraph
    for number, line in enumerate(lines[start:], start + 1):
        blank = line.strip() == ""
        if html_end is not None:
            if (blank if html_end == BLANK else html_end.search(line)):
                html_end = None
            continue
        if item is not None and not blank and _indent(line) < item:
            if paragraph and fence is None and not _starts_block(line):
                continue  # lazy continuation line of the item's paragraph
            item = None
            if fence is not None and fence[2] > 0:
                fence = None
        if fence is not None:
            if _closes(line[min(fence[2], _indent(line)):], fence[0], fence[1]):
                fence = None
            continue
        column = 0
        body = line
        if item is not None:
            if blank:
                paragraph = False
                continue
            column = item
            body = line[item:]
        elif blank:
            paragraph = False
            continue
        else:
            new_item = _list_item(line, paragraph)
            if new_item is not None:
                item = new_item
                column = new_item
                body = line[new_item:] if len(line) > new_item else ""
        m = FENCE_OPEN.match(body)
        if m:
            fence = (m.group(1)[0], len(m.group(1)), column)
            paragraph = False
            continue
        end = _html_start(body)
        if end is not None:
            html_end = end or None
            paragraph = False
            continue
        if item is not None:
            paragraph = body.strip() != "" and not THEMATIC_BREAK.match(body)
            continue
        m = HEADING.match(line)
        if not m:
            paragraph = not THEMATIC_BREAK.match(line)
            continue
        paragraph = False
        title = m.group(2) or ""
        if re.fullmatch(r"#+", title):
            title = ""
        else:
            title = CLOSING_SEQUENCE.sub("", title)
        out.append((number, line.lstrip(" "), title))
    return out
