"""Command line: argparse, mode inference, text and JSON output, exit codes."""

import argparse
import io
import json
import sys

from . import __version__
from .compare import build_report, display
from .libs import ANCHOR_LIBS, URL_LIBS, install_js, mode_of, run
from .markdown_input import extract_headings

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
    p.add_argument("--markdown", metavar="FILE", help="use the ATX headings of a Markdown file; - reads stdin")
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
        raise UsageError(f"cannot read {option} {path}: {e}") from e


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


def render_text(report):
    lines = header_lines(report)
    n = sum(lib["status"] == "ok" for lib in report["libraries"])
    for e in report["inputs"]:
        lines.append("")
        title = display(e["input"])
        if e["status"] == "same":
            lines.append(f"SAME  {title}  {display(e['groups'][0]['value'])} from all {n}")
        else:
            lines.append(f"DIFF  {title}  {len(e['groups'])} different results from {n}")
            lines += [f"  {display(g['value'])}  <- {', '.join(g['libs'])}" for g in e["groups"]]
        lines += [f"  note: {note['text']}" for note in e["notes"]]

    summary = report["summary"]
    flagged = [p for p in report["per_library"] if p["empty"] or p["collisions"]]
    if summary["inputs"] >= 2 and flagged:
        width = max(len(p["name"]) for p in flagged)
        lines += ["", "per library:"]
        lines += [f"  {p['name']:<{width}}  {p['empty']} empty, {p['collisions']} in collisions" for p in flagged]
    lines += ["", f"{summary['differ']} of {summary['inputs']} titles slugged differently."]
    return "\n".join(lines) + "\n"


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
        if args.markdown is not None:
            headings = extract_headings(_read_text(args.markdown, "--markdown"))
            if not headings:
                raise UsageError(f"no ATX headings found in --markdown {args.markdown}")
            titles = [t for _, t in headings]
            if mode == "anchor":
                lines = [line for line, _ in headings]
        if args.file is not None:
            titles += read_file(args.file)
        if not titles and not args.install_js:
            raise UsageError("no titles given (pass TITLE arguments, --file or --markdown)")
        if mode == "anchor" and lines is None:
            check_single_line(titles)
    except UsageError as e:
        print(f"slug-twinread: error: {e}", file=sys.stderr)
        return EXIT_USAGE

    if args.install_js:
        if not install_js(sys.stderr):
            return EXIT_USAGE
        if not titles:
            return EXIT_SAME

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
