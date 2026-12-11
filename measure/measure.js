"use strict";
// Measure Node slug and heading-anchor generators on tests/titles.txt.
// Usage: node measure.js TITLES_FILE > js.json
//
// URL slugs: each library's slug function on the raw title.
// Anchors (three readings per title, see measure.py):
//   github-slugger     - GitHub / Docusaurus. The heading is rendered with
//                        markdown-it and its text content (text + code_inline
//                        tokens) is passed to Slugger#slug; one Slugger per
//                        document, so repeats get -1, -2.
//   markdown-it-anchor - the real plugin with default options.
//   mdit-vue           - markdown-it-anchor with slugify from @mdit-vue/shared
//                        (the combination VitePress uses).

const fs = require("fs");
const path = require("path");
const MarkdownIt = require("markdown-it");
const anchorMod = require("markdown-it-anchor");
const simovSlugify = require("slugify");

const anchor = anchorMod.default || anchorMod;

function version(name) {
  return JSON.parse(fs.readFileSync(path.join(__dirname, "node_modules", name, "package.json"), "utf8")).version;
}

function readTitles(file) {
  return fs
    .readFileSync(file, "utf8")
    .split("\n")
    .map((l) => l.replace(/\r$/, ""))
    .filter((l) => l !== "");
}

function documentOf(titles) {
  return titles.map((t) => "# " + t).join("\n\n") + "\n";
}

function headingText(inline) {
  return inline.children
    .filter((t) => t.type === "text" || t.type === "code_inline")
    .map((t) => t.content)
    .join("");
}

function anchorIds(src, opts) {
  const md = new MarkdownIt().use(anchor, opts);
  const tokens = md.parse(src, {});
  const ids = [];
  tokens.forEach((t, i) => {
    if (t.type === "heading_open") ids.push(t.attrGet("id"));
  });
  return ids;
}

function headingTexts(src) {
  const tokens = new MarkdownIt().parse(src, {});
  const out = [];
  tokens.forEach((t, i) => {
    if (t.type === "heading_open") out.push(headingText(tokens[i + 1]));
  });
  return out;
}

async function main() {
  const titles = readTitles(process.argv[2]);
  const sindre = (await import("@sindresorhus/slugify")).default;
  const { default: GithubSlugger, slug: ghSlug } = await import("github-slugger");
  const mditVue = await import("@mdit-vue/shared");
  const src = documentOf(titles);
  const texts = headingTexts(src);
  if (texts.length !== titles.length) throw new Error("heading count mismatch");

  const out = {
    versions: Object.fromEntries(
      ["slugify", "@sindresorhus/slugify", "github-slugger", "markdown-it", "markdown-it-anchor", "@mdit-vue/shared"].map(
        (n) => [n, version(n)],
      ),
    ),
    node: process.version,
    titles,
    heading_text: texts,
    url: {
      slugify: titles.map((t) => simovSlugify(t)),
      "slugify-strict": titles.map((t) => simovSlugify(t, { lower: true, strict: true })),
      "@sindresorhus/slugify": titles.map((t) => sindre(t)),
    },
    anchor: {},
  };

  const doc = new GithubSlugger();
  out.anchor["github-slugger"] = {
    document: texts.map((t) => doc.slug(t)),
    single: texts.map((t) => ghSlug(t)),
    raw: titles.map((t) => ghSlug(t)),
  };

  const variants = {
    "markdown-it-anchor": {},
    "mdit-vue": { slugify: mditVue.slugify },
  };
  for (const [name, opts] of Object.entries(variants)) {
    const fn = opts.slugify || anchor.defaults.slugify;
    out.anchor[name] = {
      document: anchorIds(src, opts),
      single: titles.map((t) => anchorIds(documentOf([t]), opts)[0]),
      raw: titles.map((t) => fn(t)),
    };
  }
  process.stdout.write(JSON.stringify(out, null, 1));
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
