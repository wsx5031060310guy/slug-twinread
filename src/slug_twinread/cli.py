"""Command line: argparse, mode inference, text and JSON output, exit codes."""

import argparse
import io
import json
import os
import sys

from . import __version__
from .compare import build_file_entry, build_many_report, build_report, display
from .libs import ANCHOR_LIBS, URL_LIBS, install_js, mode_of, run, run_many
from .markdown_input import extract_numbered_headings, find_markdown_files

EXIT_SAME, EXIT_DIFFER, EXIT_TOO_FEW, EXIT_USAGE = 0, 1, 2, 3


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, f"{self.prog}: error: {message}\n")


def _parser():
    p = _Parser(
        prog="slug-twinread",
        description="Slugify titles with several libraries and list where the URL slugs or heading anchors differ.",
    )
    p.add_argument("titles", nargs="*", metavar="TITLE")
    p.add_argument("--mode", choices=["url", "anchor"], help="compare URL slugs (url) or Markdown heading anchors (anchor)")
    p.add_argument("--file", metavar="PATH", help="one title per line; - reads stdin")
    p.add_argument(
        "--markdown",
        metavar="PATH",
        action="append",
        help="use the ATX headings of a Markdown file, or of every .md and .markdown file in a folder; "
        "- reads stdin; repeat it to check several files, each as a page of its own",
    )
    p.add_argument(
        "--libs",
        metavar="LIST",
        help="comma-separated libraries to run; url: " + ",".join(URL_LIBS) + "; anchor: " + ",".join(ANCHOR_LIBS),
    )
    p.add_argument("--json", action="store_true", help="print the report as JSON")
    p.add_argument("--install-js", action="store_true", help="install the Node libraries into the cache folder")
    p.add_argument("--version", action="version", version=f"slug-twinread {__version__}")
    return p


def _read_text(path, option):
    try:
        if path == "-":
            buf = getattr(sys.stdin, "buffer", None)
            if buf is not None:
                return io.TextIOWrapper(buf, encoding="utf-8", newline="").read()
            return sys.stdin.read()
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise UsageError(f"cannot read {option} {display(path)}: {e}") from e


def read_file(path):
    """--file: one title per line; only the line ending (one \\n or \\r\\n) is removed, empty lines are skipped."""
    parts = _read_text(path, "--file").split("\n")
    out = []
    for k, line in enumerate(parts):
        if k < len(parts) - 1 and line.endswith("\r"):
            line = line[:-1]
        if line:
            out.append(line)
    return out


def _entry_error(path, message, error=None):
    """Report an unreadable --markdown path on stderr and return its entry."""
    print(f"slug-twinread: error: {message}", file=sys.stderr)
    return {"file": path, "status": "unreadable", "error": error or message}


def _os_reason(e):
    return (isinstance(e, OSError) and e.strerror) or str(e)


def expand_markdown(values):
    """Every --markdown value as file paths, folders replaced by the Markdown files in them.
    Returns a list of paths and, for what cannot be used, (path, message, reason)."""
    if values.count("-") > 1:
        raise UsageError("--markdown - (standard input) can be given only once")
    out = []
    for value in values:
        if value == "-" or not os.path.isdir(value):
            out.append(value)
            continue
        paths, errors = find_markdown_files(value)
        out += paths
        for e in errors:
            path = e.filename or value
            out.append((path, f"cannot read --markdown {display(path)}: {e}", _os_reason(e)))
        if not paths and not errors:
            reason = "no .md or .markdown files in this folder"
            out.append((value, f"cannot read --markdown {display(value)}: {reason}", reason))
    return out


def read_markdown_files(items):
    """[(path, headings, entry)] in order: `entry` is None for a file with headings to compare."""
    out = []
    for item in items:
        if not isinstance(item, str):
            out.append((item[0], [], _entry_error(*item)))
            continue
        try:
            headings = extract_numbered_headings(_read_text(item, "--markdown"))
        except UsageError as e:
            out.append((item, [], _entry_error(item, str(e), _os_reason(e.__cause__))))
            continue
        out.append((item, headings, None if headings else {"file": item, "status": "no_headings"}))
    return out


def parse_libs(value):
    if value is None:
        return None
    names = [n.strip() for n in value.split(",")]
    if not all(names):
        raise UsageError(f"empty name in --libs: {value!r} (every comma-separated name must be a library)")
    unknown = [n for n in names if mode_of(n) is None]
    if unknown:
        raise UsageError(
            f"unknown library in --libs: {', '.join(unknown) or repr(value)} "
            f"(url: {', '.join(URL_LIBS)}; anchor: {', '.join(ANCHOR_LIBS)})"
        )
    return names


def choose_mode(mode, libs, markdown):
    if mode is not None:
        for n in libs or []:
            other = mode_of(n)
            if other != mode:
                raise UsageError(f"{n} is {'an' if other == 'anchor' else 'a'} {other} library; use --mode {other}")
        return mode
    if libs:
        modes = {mode_of(n) for n in libs}
        if len(modes) > 1:
            raise UsageError("--libs mixes url and anchor libraries; run them separately")
        return modes.pop()
    return "anchor" if markdown is not None else "url"


def check_single_line(titles):
    """Anchor mode writes each title as one `# title` line; a line break would split it."""
    for k, t in enumerate(titles, 1):
        if "\n" in t or "\r" in t:
            raise UsageError(f"title {k} contains a line break; anchor mode needs single-line titles")


def check_argv(argv):
    """Arguments that were not valid UTF-8 arrive as lone surrogates; they cannot be reported."""
    for k, a in enumerate(argv, 1):
        try:
            a.encode("utf-8")
        except UnicodeEncodeError as e:
            raise UsageError(f"argument {k} is not valid UTF-8") from e


def write_out(text, json_output=False):
    """JSON is always written as UTF-8; text uses the stdout encoding, with \\x/\\u escapes where it cannot."""
    buf = getattr(sys.stdout, "buffer", None)
    if buf is None:
        sys.stdout.write(text)
        return
    encoding = "utf-8" if json_output else (sys.stdout.encoding or "utf-8")
    sys.stdout.flush()
    buf.write(text.encode(encoding, "backslashreplace"))
    buf.flush()


def header_lines(report):
    libs = report["libraries"]
    ok = [lib for lib in libs if lib["status"] == "ok"]
    skipped = [lib for lib in libs if lib["status"] != "ok"]
    return [
        f"slug-twinread {report['version']}",
        f"mode: {report['mode']}",
        "checked by: " + (", ".join(f"{lib['name']} {lib['version']}" for lib in ok) or "none"),
        "skipped: " + (", ".join(f"{lib['name']} ({lib['reason']})" for lib in skipped) or "none"),
    ]


def title_lines(e, n, where=""):
    """One title of the text report; `where` goes before the title."""
    title = where + display(e["input"])
    if e["status"] == "same":
        lines = [f"SAME  {title}  {display(e['groups'][0]['value'])} from all {n}"]
    else:
        lines = [f"DIFF  {title}  {len(e['groups'])} different results from {n}"]
        lines += [f"  {display(g['value'])}  <- {', '.join(g['libs'])}" for g in e["groups"]]
    return lines + [f"  note: {note['text']}" for note in e["notes"]]


def render_text(report):
    lines = header_lines(report)
    n = sum(lib["status"] == "ok" for lib in report["libraries"])
    for e in report["inputs"]:
        lines.append("")
        lines += title_lines(e, n)

    summary = report["summary"]
    flagged = [p for p in report["per_library"] if p["empty"] or p["collisions"]]
    if summary["inputs"] >= 2 and flagged:
        width = max(len(p["name"]) for p in flagged)
        lines += ["", "per library:"]
        lines += [f"  {p['name']:<{width}}  {p['empty']} empty, {p['collisions']} in collisions" for p in flagged]
    lines += ["", f"{summary['differ']} of {summary['inputs']} titles slugged differently."]
    return "\n".join(lines) + "\n"


def _skips(libraries):
    return {lib["name"]: lib["reason"] for lib in libraries if lib["status"] != "ok"}


def render_many_text(report):
    """Several files: one section per file with something to report, then counts."""
    files = report["files"]
    compared = [f for f in files if "libraries" in f]
    # A library is in the header as checked when it ran for any file; a file it failed on says so itself.
    libraries = [
        next((lib for lib in column if lib["status"] == "ok"), column[0])
        for column in zip(*(f["libraries"] for f in compared))
    ]
    skipped = _skips(libraries)
    lines = header_lines({**report, "libraries": libraries})
    same = 0
    for f in compared:
        name = display(f["file"])
        n = sum(lib["status"] == "ok" for lib in f["libraries"])
        s = f["summary"]
        own_skips = [f"{k} ({v})" for k, v in _skips(f["libraries"]).items() if k not in skipped]
        if f["status"] == "same" and not own_skips:
            same += 1
            continue
        lines.append("")
        if f["status"] == "not_compared":
            lines.append(f"{name}: not compared, fewer than 2 libraries are available")
        else:
            lines.append(f"{name}: {s['differ']} of {s['inputs']} titles slugged differently")
        if own_skips:
            lines.append(f"  skipped for this file: {', '.join(own_skips)}")
        for e in f["inputs"]:
            if e["status"] == "differ" or (e["status"] == "same" and (e["empty"] or e["collisions"])):
                lines += title_lines(e, n, f"{name}:{e['line']}  ")
    lines.append("")
    if same:
        lines.append(f"{same} {'file' if same == 1 else 'files'} with no differences")
    for status, label in (("no_headings", "with no headings"), ("unreadable", "that cannot be read")):
        names = [display(f["file"]) for f in files if f["status"] == status]
        if names:
            lines.append(f"{len(names)} {'file' if len(names) == 1 else 'files'} {label}: {', '.join(names)}")
    s = report["summary"]
    lines.append(
        f"{s['files']} files, {s['differ']} with differences; "
        f"{s['titles']['differ']} of {s['titles']['inputs']} titles slugged differently."
    )
    return "\n".join(lines) + "\n"


def compare_files(files, mode, libs, json_output):
    """Several --markdown files, each compared as a document of its own."""
    documents = [
        ([t for _, _, t in headings], [line for _, line, _ in headings] if mode == "anchor" else None)
        for _, headings, entry in files
        if entry is None
    ]
    results = iter(run_many(documents, mode, libs))
    entries = []
    for path, headings, entry in files:
        if entry is None:
            libraries, data = next(results)
            single = build_report(__version__, mode, libraries, [t for _, _, t in headings], data)
            entry = build_file_entry(path, single, [number for number, _, _ in headings])
        entries.append(entry)
    report = build_many_report(__version__, mode, entries)
    if json_output:
        write_out(json.dumps(report, ensure_ascii=False, indent=2) + "\n", json_output=True)
    else:
        write_out(render_many_text(report))
    s = report["summary"]
    if s["not_compared"]:
        print(
            f"slug-twinread: error: fewer than 2 libraries are available for {s['not_compared']} "
            f"of {s['files']} files, nothing to compare in them",
            file=sys.stderr,
        )
    return s["exit_code"]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    try:
        check_argv(argv)
    except UsageError as e:
        print(f"slug-twinread: error: {e}", file=sys.stderr)
        return EXIT_USAGE
    args = _parser().parse_args(argv)
    try:
        libs = parse_libs(args.libs)
        if args.markdown is not None and (args.titles or args.file is not None):
            raise UsageError("--markdown cannot be combined with TITLE arguments or --file")
        mode = choose_mode(args.mode, libs, args.markdown)
        titles = list(args.titles)
        lines = None
        files = None  # several --markdown files
        if args.markdown is not None:
            items = expand_markdown(args.markdown)
            if len(items) > 1:
                files = read_markdown_files(items)
                if all(entry is not None for _, _, entry in files):
                    empty = [path for path, _, entry in files if entry["status"] == "no_headings"]
                    if not empty:
                        return EXIT_USAGE  # each file already has its own error line
                    raise UsageError(f"no ATX headings found in --markdown {', '.join(map(display, empty))}")
                titles = [t for _, headings, _ in files for _, _, t in headings]
            else:
                if not isinstance(items[0], str):
                    raise UsageError(items[0][1])
                headings = extract_numbered_headings(_read_text(items[0], "--markdown"))
                if not headings:
                    raise UsageError(f"no ATX headings found in --markdown {display(items[0])}")
                titles = [t for _, _, t in headings]
                if mode == "anchor":
                    lines = [line for _, line, _ in headings]
        if args.file is not None:
            titles += read_file(args.file)
        if not titles and not args.install_js:
            raise UsageError("no titles given (pass TITLE arguments, --file or --markdown)")
        if mode == "anchor" and args.markdown is None:
            check_single_line(titles)
    except UsageError as e:
        print(f"slug-twinread: error: {e}", file=sys.stderr)
        return EXIT_USAGE

    if args.install_js:
        if not install_js(sys.stderr):
            return EXIT_USAGE
        if not titles:
            return EXIT_SAME

    if files is not None:
        return compare_files(files, mode, libs, args.json)

    libraries, data = run(titles, mode, libs, lines=lines)
    available = sum(lib["status"] == "ok" for lib in libraries)
    report = build_report(__version__, mode, libraries, titles, data)
    if available < 2:
        # Keep every input and what the available library produced; nothing is compared.
        if args.json:
            write_out(json.dumps(report, ensure_ascii=False, indent=2) + "\n", json_output=True)
        else:
            write_out("\n".join(header_lines(report)) + "\n")
        print("slug-twinread: error: fewer than 2 libraries are available, nothing to compare", file=sys.stderr)
        return EXIT_TOO_FEW

    if args.json:
        write_out(json.dumps(report, ensure_ascii=False, indent=2) + "\n", json_output=True)
    else:
        write_out(render_text(report))
    s = report["summary"]
    return EXIT_DIFFER if s["differ"] or s["empty"] or s["collisions"] else EXIT_SAME


if __name__ == "__main__":
    sys.exit(main())
