"""Adapters for the thirteen slug and anchor libraries, availability and version detection, --install-js."""

import html
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

URL_LIBS = ["python-slugify", "django", "django-unicode", "slugify", "slugify-strict", "@sindresorhus/slugify"]
ANCHOR_LIBS = [
    "python-markdown",
    "python-markdown-unicode",
    "pymdownx",
    "pymdownx-lower",
    "github-slugger",
    "markdown-it-anchor",
    "mdit-vue",
]
LIBS = {"url": URL_LIBS, "anchor": ANCHOR_LIBS}
PY_URL = ["python-slugify", "django", "django-unicode"]
PY_ANCHOR = ["python-markdown", "python-markdown-unicode", "pymdownx", "pymdownx-lower"]
JS_LIBS = ["slugify", "slugify-strict", "@sindresorhus/slugify", "github-slugger", "markdown-it-anchor", "mdit-vue"]

# library name -> distribution whose version is reported
PY_DIST = {
    "python-slugify": "python-slugify",
    "django": "django",
    "django-unicode": "django",
    "python-markdown": "markdown",
    "python-markdown-unicode": "markdown",
    "pymdownx": "pymdown-extensions",
    "pymdownx-lower": "pymdown-extensions",
}

JS_PINS = [
    "slugify@1.6.9",
    "@sindresorhus/slugify@4.0.1",
    "github-slugger@2.0.0",
    "markdown-it@15.0.3",
    "markdown-it-anchor@10.1.0",
    "@mdit-vue/shared@4.0.0",
]
NODE_TIMEOUT = 60
NODE_TIMED_OUT = "node timed out"
NODE_HANG_LIMIT = 3  # files Node may hang on before the rest of a run is given up
NPM_TIMEOUT = 120
INSTALL_HINT = "run slug-twinread --install-js, or run from a project that has it"
NOT_INSTALLED = f"not installed ({INSTALL_HINT})"

RUNNER = Path(__file__).with_name("js_runner.js")
# Runs js_runner.js once per request inside one Node process: stdin is a list of requests, stdout has
# one line of JSON per answer, written as soon as it is ready. Loaded packages stay in Node's cache.
BATCH = """
const fs = require("fs");
const runner = require.resolve(process.argv[1]); // the real path, as in require.cache
const requests = JSON.parse(fs.readFileSync(0, "utf8"));
const read = fs.readFileSync;
const write = process.stdout.write.bind(process.stdout);
let current, done;
fs.readFileSync = (file, ...rest) => (file === 0 ? JSON.stringify(current) : read(file, ...rest));
process.stdout.write = (text) => {
  if (String(text).startsWith('{"libraries":')) done(text);
  else process.stderr.write(text);
  return true;
};
(async () => {
  for (current of requests) {
    delete require.cache[runner];
    write((await new Promise((resolve) => { done = resolve; require(runner); })) + "\\n");
  }
})();
"""


def cache_dir():
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return Path(base) / "slug-twinread" / "node"


def first_line(msg):
    lines = str(msg).splitlines()
    return (lines[0] if lines else "")[:200]


def mode_of(name):
    if name in URL_LIBS:
        return "url"
    if name in ANCHOR_LIBS:
        return "anchor"
    return None


def heading_document(titles):
    """The Markdown document used in anchor mode for plain titles: one `# title` per title."""
    return "\n\n".join("# " + t for t in titles) + "\n"


def join_document(lines):
    return "\n\n".join(lines) + "\n"


def _ok(name, version):
    return {"name": name, "status": "ok", "version": version, "reason": None}


def _skipped(name, reason):
    return {"name": name, "status": "skipped", "version": None, "reason": reason}


# --- Python: URL slugs --------------------------------------------------------


def _load_url(name):
    if name == "python-slugify":
        from slugify import slugify

        return lambda s: slugify(s)
    from django.utils.text import slugify

    if name == "django":
        return lambda s: slugify(s)
    return lambda s: slugify(s, allow_unicode=True)


# --- Python: heading anchors (Python-Markdown toc) ------------------------------


def _load_anchor_slugify(name):
    if name == "python-markdown":
        from markdown.extensions.toc import slugify

        return slugify
    if name == "python-markdown-unicode":
        from markdown.extensions.toc import slugify_unicode

        return slugify_unicode
    from pymdownx.slugs import slugify

    return slugify() if name == "pymdownx" else slugify(case="lower")


def _flatten(tokens):
    out = []
    for t in tokens:
        out.append(t)
        out.extend(_flatten(t["children"]))
    return out


def toc_tokens(src, slugify):
    import markdown

    md = markdown.Markdown(extensions=["toc"], extension_configs={"toc": {"slugify": slugify}})
    md.convert(src)
    return _flatten(md.toc_tokens)


def _python_anchor(name, document, singles, count):
    """Return (document ids, single ids, base values, heading texts) for one Python-Markdown slugify."""
    slugify = _load_anchor_slugify(name)
    tokens = toc_tokens(document, slugify)
    if len(tokens) != count:
        raise ValueError(f"found {len(tokens)} headings for {count} titles")
    texts = [html.unescape(t["name"]) for t in tokens]
    single = []
    for src in singles:
        t = toc_tokens(src, slugify)
        single.append(t[0]["id"] if t else "")
    return [t["id"] for t in tokens], single, [slugify(x, "-") for x in texts], texts


# --- Node ----------------------------------------------------------------------------


def _js_reason(error):
    if error == "not installed":
        return NOT_INSTALLED
    if error.startswith("not installed: "):
        return f"{error} ({INSTALL_HINT})"
    return first_line(error)


def _call_node(args, payload):
    """Run node with `payload` as JSON on stdin. Returns (stdout, reason); reason is None on success."""
    node = shutil.which("node")
    if node is None:
        return "", "node not found"
    try:
        proc = subprocess.run(
            [node, *args],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=dict(os.environ),
            timeout=NODE_TIMEOUT,
        )
    except subprocess.TimeoutExpired as e:
        out = e.stdout or ""  # bytes on POSIX even in text mode
        return out.decode("utf-8", "ignore") if isinstance(out, bytes) else out, NODE_TIMED_OUT
    except OSError as e:
        return "", f"node failed to start: {first_line(e)}"
    if proc.returncode != 0:
        return proc.stdout, f"node failed: {first_line(proc.stderr.strip()) or f'exit code {proc.returncode}'}"
    return proc.stdout, None


def _node_answer(text, reason, names):
    """(libraries, data) from one answer of js_runner.js, or every library skipped with `reason`."""
    if reason is None:
        try:
            data = json.loads(text)
        except ValueError as e:
            reason = f"node failed: {first_line(e)}"
    if reason is not None:
        return {n: _skipped(n, reason) for n in names}, None
    libraries = {}
    for n in names:
        info = data["libraries"].get(n, {"error": "no result from node"})
        if "error" in info:
            libraries[n] = _skipped(n, _js_reason(info["error"]))
        else:
            libraries[n] = _ok(n, info.get("version"))
    return libraries, data


def _run_node(request, names):
    """Return (libraries, data) for the JS libraries in `names`; data is None when Node did not run."""
    return _node_answer(*_call_node([str(RUNNER)], request), names)


def _run_node_many(requests, names):
    """_run_node() for several requests in one Node process. When the process fails or times out, the
    finished answers are kept, the request it failed on is skipped and the rest go to a new process,
    until Node hung on NODE_HANG_LIMIT requests: a Node that never answers must not cost a timeout per file."""
    answers = []
    hangs = 0
    while len(answers) < len(requests):
        if hangs == NODE_HANG_LIMIT:
            reason = f"{NODE_TIMED_OUT} on {hangs} other files"
            answers += [_node_answer("", reason, names) for _ in requests[len(answers):]]
            break
        rest = requests[len(answers):]
        out, reason = _call_node(["--input-type=commonjs", "-e", BATCH, str(RUNNER)], rest)
        finished = out.split("\n")[:-1]
        answers += [_node_answer(line, None, names) for line in finished]
        if len(finished) < len(rest) and not (finished and reason == NODE_TIMED_OUT):
            # After a timeout with progress, the next request gets a full NODE_TIMEOUT of its own first.
            answers.append(_node_answer("", reason or "node failed: no result", names))
            hangs += reason == NODE_TIMED_OUT
    return answers


# --- public API ------------------------------------------------------------------------


def _documents(titles, lines):
    """Anchor mode: (the whole document, one document per title)."""
    if lines is None:
        lines = ["# " + t for t in titles]
    return join_document(lines), [join_document([line]) for line in lines]


def _node_request(titles, mode, js_names, js_paths, lines):
    if js_paths is None:
        js_paths = [os.getcwd(), cache_dir()]
    document, singles = _documents(titles, lines) if mode == "anchor" else (None, None)
    return {
        "mode": mode,
        "titles": titles,
        "document": document,
        "singles": singles,
        "libs": js_names,
        "paths": [str(p) for p in js_paths],
    }


def _select(mode, libs):
    return [n for n in LIBS[mode] if libs is None or n in libs]


def run_many(documents, mode, libs=None, js_paths=None):
    """run() for several independent documents, [(titles, lines)], starting Node once for all of them."""
    js_names = [n for n in _select(mode, libs) if n in JS_LIBS]
    answers = [None] * len(documents)
    if js_names:
        requests = [_node_request(titles, mode, js_names, js_paths, lines) for titles, lines in documents]
        answers = _run_node_many(requests, js_names)
    return [run(titles, mode, libs, js_paths, lines, answer) for (titles, lines), answer in zip(documents, answers)]


def run(titles, mode, libs=None, js_paths=None, lines=None, node_answer=None):
    """Slugify every title with every selected library of `mode` ("url" or "anchor").

    `lines` (anchor mode only) are the Markdown heading lines, one per title; by default
    each title becomes `# title`. `node_answer` is what _run_node() returned for these titles
    when run_many() already asked; by default Node is started here.

    Returns (libraries, data). `libraries` is a list of {"name", "status", "version", "reason"}
    in standard order. `data` has "results" (library -> one value per title) and "base"
    (the value used to find empty slugs and collisions); in anchor mode also "single"
    (each title in a document of its own) and "heading_text" ("python-markdown" and/or
    "markdown-it" -> heading text per title, only for parsers that ran).
    """
    titles = list(titles)
    selected = _select(mode, libs)
    info = {}
    data = {"results": {}, "base": {}}
    if mode == "anchor":
        document, singles = _documents(titles, lines)
        data["single"] = {}
        data["heading_text"] = {}

    for n in selected:
        if n not in PY_DIST:
            continue
        try:
            version = importlib.metadata.version(PY_DIST[n])
            if mode == "url":
                fn = _load_url(n)
                values = [fn(s) for s in titles]
                data["results"][n] = values
                data["base"][n] = values
            else:
                ids, single, base, texts = _python_anchor(n, document, singles, len(titles))
                data["results"][n] = ids
                data["single"][n] = single
                data["base"][n] = base
                data["heading_text"].setdefault("python-markdown", texts)
            info[n] = _ok(n, version)
        except ImportError as e:
            info[n] = _skipped(n, f"import failed: {first_line(e)}")
        except Exception as e:  # noqa: BLE001 - a library that fails is reported, not fatal
            info[n] = _skipped(n, f"failed: {first_line(e)}")

    js_names = [n for n in selected if n in JS_LIBS]
    if js_names:
        js_info, js_data = node_answer or _run_node(_node_request(titles, mode, js_names, js_paths, lines), js_names)
        for n in js_names:
            lib = js_info[n]
            if lib["status"] == "ok":
                values = js_data["results"].get(n) or []
                if len(values) != len(titles):
                    lib = _skipped(n, f"failed: found {len(values)} headings for {len(titles)} titles")
                else:
                    data["results"][n] = values
                    if mode == "anchor":
                        data["single"][n] = js_data["single"][n]
                        data["base"][n] = js_data["single"][n]
                    else:
                        data["base"][n] = values
            info[n] = lib
        if mode == "anchor" and js_data and js_data.get("heading_text") is not None:
            if len(js_data["heading_text"]) == len(titles):
                data["heading_text"]["markdown-it"] = js_data["heading_text"]
    return [info[n] for n in selected], data


def install_js(log=None):
    """Install the pinned Node libraries into the cache folder. Returns True on success."""
    log = log or sys.stderr
    target = cache_dir()
    cmd = ["npm", "install", "--prefix", str(target), "--ignore-scripts", "--no-audit", "--no-fund", *JS_PINS]
    print(" ".join(cmd), file=log, flush=True)
    npm = shutil.which("npm")
    if npm is None:
        print("slug-twinread: npm not found", file=log)
        return False
    try:
        target.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [npm, *cmd[1:]],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=NPM_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        print(f"slug-twinread: npm install timed out after {NPM_TIMEOUT} seconds", file=log)
        return False
    except OSError as e:
        print(f"slug-twinread: npm install failed: {e}", file=log)
        return False
    if proc.stdout:
        log.write(proc.stdout)
    if proc.returncode != 0:
        print(f"slug-twinread: npm install failed with exit code {proc.returncode}", file=log)
        return False
    return True
