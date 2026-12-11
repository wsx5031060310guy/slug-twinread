"use strict";
// Reads {"mode", "titles", "document", "singles", "libs", "paths"} as JSON on stdin and writes
// {"libraries": {name: {version, path} | {error}}, "results": {name: [...]},
//  "single": {name: [...]}, "heading_text": [...] | null} as JSON on stdout.
// Used by slug_twinread.libs; not meant to be run by hand.

const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");

// library name -> npm package
const PACKAGE = {
  slugify: "slugify",
  "slugify-strict": "slugify",
  "@sindresorhus/slugify": "@sindresorhus/slugify",
  "github-slugger": "github-slugger",
  "markdown-it-anchor": "markdown-it-anchor",
  "mdit-vue": "@mdit-vue/shared",
};
const NEEDS_MARKDOWN_IT = new Set(["github-slugger", "markdown-it-anchor", "mdit-vue"]);
const ESM = new Set(["@sindresorhus/slugify", "github-slugger", "@mdit-vue/shared"]);

function readStdin() {
  return fs.readFileSync(0, "utf8");
}

function message(e) {
  if (e && typeof e.message === "string") return e.message;
  return String(e);
}

function findVersion(resolved, name) {
  let dir = path.dirname(resolved);
  for (;;) {
    const candidate = path.join(dir, "package.json");
    if (fs.existsSync(candidate)) {
      try {
        const pkg = JSON.parse(fs.readFileSync(candidate, "utf8"));
        if (pkg.name === name) return pkg.version || null;
      } catch (e) {
        // not a readable package.json; keep walking up
      }
    }
    const parent = path.dirname(dir);
    if (parent === dir) return null;
    dir = parent;
  }
}

const loaded = {};

// Returns {mod, version, path} or {error}. Each package is resolved and loaded once.
async function load(pkg, paths) {
  if (loaded[pkg]) return loaded[pkg];
  let resolved;
  try {
    resolved = require.resolve(pkg, { paths });
  } catch (e) {
    return (loaded[pkg] = { error: "not installed" });
  }
  try {
    let mod;
    if (ESM.has(pkg)) {
      mod = await import(pathToFileURL(resolved).href);
    } else {
      try {
        mod = require(resolved);
      } catch (e) {
        mod = await import(pathToFileURL(resolved).href);
      }
    }
    return (loaded[pkg] = { mod, version: findVersion(resolved, pkg), path: resolved });
  } catch (e) {
    return (loaded[pkg] = { error: "failed to load: " + message(e) });
  }
}

function asFunction(mod) {
  if (typeof mod === "function") return mod;
  if (mod && typeof mod.default === "function") return mod.default;
  throw new Error("module does not export a function");
}

function headingTexts(MarkdownIt, src) {
  const tokens = new MarkdownIt().parse(src, {});
  const out = [];
  tokens.forEach((t, i) => {
    if (t.type !== "heading_open") return;
    const inline = tokens[i + 1];
    const children = (inline && inline.children) || [];
    out.push(
      children
        .filter((c) => c.type === "text" || c.type === "code_inline")
        .map((c) => c.content)
        .join(""),
    );
  });
  return out;
}

function anchorIds(MarkdownIt, anchor, opts, src) {
  const md = new MarkdownIt().use(anchor, opts);
  return md
    .parse(src, {})
    .filter((t) => t.type === "heading_open")
    .map((t) => t.attrGet("id"));
}

function first(list) {
  return list.length ? (list[0] == null ? "" : list[0]) : "";
}

async function main() {
  const req = JSON.parse(readStdin());
  const libraries = {};
  const results = {};
  const single = {};
  let headingText = null;

  let MarkdownIt = null;
  let markdownItError = null;
  if (req.mode === "anchor" && req.libs.some((n) => NEEDS_MARKDOWN_IT.has(n))) {
    const m = await load("markdown-it", req.paths);
    if (m.error) {
      markdownItError = m.error === "not installed" ? "not installed: markdown-it" : "markdown-it " + m.error;
    } else {
      try {
        MarkdownIt = asFunction(m.mod);
        headingText = headingTexts(MarkdownIt, req.document);
      } catch (e) {
        markdownItError = "markdown-it failed: " + message(e);
        MarkdownIt = null;
      }
    }
  }

  for (const name of req.libs) {
    if (NEEDS_MARKDOWN_IT.has(name) && markdownItError) {
      libraries[name] = { error: markdownItError };
      continue;
    }
    const pkg = PACKAGE[name];
    const m = await load(pkg, req.paths);
    if (m.error) {
      libraries[name] = { error: m.error };
      continue;
    }
    try {
      if (req.mode === "url") {
        let fn;
        if (name === "slugify") {
          const slugify = asFunction(m.mod);
          fn = (s) => slugify(s);
        } else if (name === "slugify-strict") {
          const slugify = asFunction(m.mod);
          fn = (s) => slugify(s, { lower: true, strict: true });
        } else {
          const slugify = asFunction(m.mod);
          fn = (s) => slugify(s);
        }
        results[name] = req.titles.map((s) => fn(s));
      } else if (name === "github-slugger") {
        const Slugger = m.mod.default;
        const slug = m.mod.slug;
        const doc = new Slugger();
        results[name] = headingText.map((t) => doc.slug(t));
        single[name] = req.singles.map((src) => slug(first(headingTexts(MarkdownIt, src))));
      } else {
        const anchorMod = m.mod;
        const opts = {};
        if (name === "mdit-vue") {
          if (typeof anchorMod.slugify !== "function") throw new Error("@mdit-vue/shared has no slugify export");
          opts.slugify = anchorMod.slugify;
        }
        const a = await load("markdown-it-anchor", req.paths);
        if (a.error) {
          libraries[name] = { error: a.error === "not installed" ? "not installed: markdown-it-anchor" : a.error };
          continue;
        }
        const anchor = asFunction(a.mod);
        results[name] = anchorIds(MarkdownIt, anchor, opts, req.document);
        single[name] = req.singles.map((src) => first(anchorIds(MarkdownIt, anchor, opts, src)));
      }
      libraries[name] = { version: m.version, path: m.path };
    } catch (e) {
      delete results[name];
      delete single[name];
      libraries[name] = { error: "failed: " + message(e) };
    }
  }
  process.stdout.write(JSON.stringify({ libraries, results, single, heading_text: headingText }));
}

main().catch((e) => {
  process.stderr.write(message(e) + "\n");
  process.exit(1);
});
