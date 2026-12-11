# slug-twinread 第一版規格（2026-12-11）

## 一句話

把同一份標題清單交給前後端實際在用的 slugify，以及各文件工具的標題錨點產生器，各用預設設定處理一次，列出產生的網址片段或 `#錨點` 哪裡不同，特別標出「變成空字串」和「兩個不同標題撞成同一個」。

使用者：要把網站從 Django／WordPress 搬到 Next.js 等 JS 框架的團隊（中文、日文文章網址會整批改變）；要把文件從 MkDocs 搬到 Docusaurus 或 VitePress 的團隊（中文標題的 `#錨點` 會整批失效）；README 在 GitHub 上的錨點連結、到了文件網站就斷掉的專案；以及替他們寫程式的 coding agent。工具不判斷哪個結果「對」——要不要轉拼音、要不要保留中文都是設計選擇——只把差異攤開。

## 範圍

**做：**
- 指令 `slug-twinread TITLE [TITLE ...]`，選項：
  - `--mode url|anchor`：比網址 slug（`url`）或比 Markdown 標題錨點（`anchor`）。預設規則見下方「模式」。
  - `--file PATH`：每行一個標題，`-` 表示 stdin。每行只去掉一次行尾（`\n` 或 `\r\n`；最後一筆沒有行尾就原樣保留，資料裡的 `\r` 不刪），不去其他空白（頭尾空白本身就是要測的情況）；跳過空行（長度 0 的行；只有空白的行要保留）。可以和位置參數一起用（位置參數在前）。
  - `--markdown FILE`：讀一份 Markdown 檔，只抓 ATX 標題（`#` 開頭），依檔案順序當成標題清單（`-` 表示 stdin）。規則與限制見下方「`--markdown`」。不能和位置參數或 `--file` 一起用（一起用就是結束碼 3）。
  - `--libs LIST`：逗號分隔，只跑指定的函式庫（名稱前後空白會去掉；空的名稱，例如 `a,,b`、結尾逗號、只有空白的欄位，都是結束碼 3）。典型用法是只比搬遷前後的兩個，例如 `--libs python-markdown,github-slugger`。
  - `--json`
  - `--install-js`：把 Node 函式庫裝到快取資料夾（見下文）。
- 兩組函式庫，名稱和順序固定（下文稱「標準順序」）：
  - `url`：`python-slugify`、`django`、`django-unicode`、`slugify`、`slugify-strict`、`@sindresorhus/slugify`
  - `anchor`：`python-markdown`、`python-markdown-unicode`、`pymdownx`、`pymdownx-lower`、`github-slugger`、`markdown-it-anchor`、`mdit-vue`
- 要標出：空字串、同一個函式庫裡兩個不同標題產生相同結果（撞號）；會自動加 `-1`／`_1` 的錨點產生器照它在一份文件裡依序處理的真實結果呈現。
- 輸出要寫上當次各函式庫的版本，因為改版就可能改變結果。

**不做（第一版）：**
- 各函式庫的自訂選項（只比預設值，加上本規格列出的固定變體：Django `allow_unicode=True`、npm slugify `lower`+`strict`、pymdownx `case="lower"`）。
- 判斷轉拼音（`tai-wan`）或轉寫（`ellenika` 對 `ellinika`）的對錯。
- WordPress（PHP `sanitize_title`）、Hugo、Jekyll（kramdown）、Rails `parameterize`、Next.js 生態系的其他 slug 套件。
- 真的跑 MkDocs、Docusaurus、VitePress、GitHub 的完整建置（只跑它們用的錨點函式，見「錨點的近似方式」）。
- 自訂錨點語法（`## 標題 {#custom-id}`）、setext 標題、HTML 標題。
- MCP server、自動改網址、產生轉址表。

## 套件

- PyPI 名稱 `slug-twinread`；匯入名稱 `slug_twinread`；指令 `slug-twinread`。
- `src/` 版面，Python `>=3.12`（Django 6 需要 3.12 以上）。執行期相依只有 `python-slugify`、`django`、`markdown`、`pymdown-extensions`，其餘只用標準函式庫。
- 用 uv 管理：`uv run pytest` 要能直接跑。驗收值是用 `[tool.uv] constraint-dependencies` 釘住的版本實測的：`python-slugify==9.2.1`、`django==6.1.4`、`markdown==3.11.4`、`pymdown-extensions==13.1.2`。
- 版本號只寫在 `pyproject.toml`（`0.1.0`）。`__version__` 用 `importlib.metadata.version("slug-twinread")` 讀。
- 檔案（比照 email-twinread）：
  - `src/slug_twinread/libs.py`：十三個函式庫的轉接、可用性和版本偵測、`--install-js`。
  - `src/slug_twinread/js_runner.js`：Node 端腳本（以 package data 發布）。
  - `src/slug_twinread/markdown_input.py`：`--markdown` 抓標題、組合成文件。
  - `src/slug_twinread/compare.py`：分組、提示、撞號、每個函式庫的統計、報告資料結構。
  - `src/slug_twinread/cli.py`：argparse、文字與 JSON 輸出、結束碼。
  - `src/slug_twinread/__init__.py`
- 已備好的檔案（不要改）：
  - `tests/titles.txt`：34 行標題（33 個不同標題，`Getting Started` 出現兩次）。
  - `tests/expected.json`：2026-12-11 實測（Python 3.12.13 與 3.13.13 結果相同；Node v24.16.0），每個標題 × 每個函式庫的結果，錨點類有 `document`、`single`、`base`、`raw` 四種讀法（見「JSON 格式」後的 `expected.json` 說明）。
  - `measure/`：產生 `expected.json` 的腳本（`measure.py`、`measure.js`、`combine.py`）與 `package.json`。
- 要新增（實作時）：`tests/package.json`、`tests/package-lock.json`，把測試用 Node 函式庫固定在下面 `--install-js` 那組版本，用 `npm ci --prefix tests --ignore-scripts` 安裝；`.github/workflows/test.yml`、`publish.yml`、`LICENSE`、`.gitignore` 照範本。

## 模式

- 有給 `--mode` 就照用。
- 沒給 `--mode`：
  1. 有給 `--libs`，而且名稱全部屬於同一組 → 用那一組。名稱分屬兩組 → 結束碼 3，訊息 `--libs mixes url and anchor libraries; run them separately`。
  2. 否則有 `--markdown` → `anchor`。
  3. 否則 → `url`。
- 給了 `--mode` 而 `--libs` 有另一組的名稱 → 結束碼 3，訊息逐字是 `<name> is a url library; use --mode url` 或 `<name> is an anchor library; use --mode anchor`。
- `anchor` 模式下，位置參數或 `--file` 的標題含換行（`\n` 或 `\r`）→ 結束碼 3，訊息 `title <N> contains a line break; anchor mode needs single-line titles`（N 從 1 起算）。標題會寫成一行 `# 標題`，換行會把它切成段落或另一個標題。`url` 模式照原字串處理。

**為什麼預設 `url`：** 實測裡，網址 slug 函式拿到的就是原字串，輸入和函式庫收到的東西一對一；錨點產生器拿到的是「Markdown 解析後的標題文字」，同一行字在不同解析器裡就可能不同（34 個標題裡有 5 個，Python-Markdown 和 markdown-it 讀到的標題文字不一樣，例如 `C++ vs C#` 在 Python-Markdown 變成 `C++ vs C`），而且錨點和標題順序有關（重複標題會被加號碼）。使用者只丟一個標題時，最不意外的是 `url`；讀 Markdown 檔時自然是 `anchor`。

## 函式庫

每個函式庫對每個標題得出一個**結果**（字串，可以是空字串）。每個函式庫先判斷可不可用：可用時附 `version`；不可用就是 `skipped` 並附 `reason`。Python 的四個是必要相依，只有 import 失敗時才 skipped。

### `url`（網址 slug）：原字串直接交給函式

| 名稱 | 怎麼算 | 版本 |
|---|---|---|
| `python-slugify` | `slugify.slugify(s)` | `importlib.metadata.version("python-slugify")` |
| `django` | `django.utils.text.slugify(s)`（不需要 `settings.configure`） | `importlib.metadata.version("django")` |
| `django-unicode` | `django.utils.text.slugify(s, allow_unicode=True)` | 同上 |
| `slugify` | Node：`require("slugify")(s)`（simov/slugify，預設不轉小寫、保留 `'`、`!`、`+`） | 函式庫的 `package.json` |
| `slugify-strict` | Node：`require("slugify")(s, {lower: true, strict: true})` | 同上 |
| `@sindresorhus/slugify` | Node：ESM，`(await import(pathToFileURL(resolved))).default(s)` | 同上 |

### `anchor`（標題錨點）：整份清單當成一份 Markdown 文件

先把標題組成一份文件：每個標題寫成 `# ` + 標題（`--markdown` 時保留原本的 `#` 數量），之間用一個空行（`"\n\n".join(...) + "\n"`）。每個產生器把**整份文件**依序處理一次，取每個標題的 `id`，這就是比對用的結果（重複標題的 `_1`、`-1` 是真實行為）。同時也對每個標題單獨組一份只有它的文件再算一次（`single`），放進 JSON 供參考。

| 名稱 | 實際用在 | 怎麼算 | 版本 |
|---|---|---|---|
| `python-markdown` | MkDocs 預設 | `markdown.Markdown(extensions=["toc"])`，`convert(文件)` 後依序攤平 `md.toc_tokens`（含 `children`）取 `id` | `markdown` 的版本 |
| `python-markdown-unicode` | MkDocs 設 `slugify: markdown.extensions.toc.slugify_unicode` | 同上，`extension_configs={"toc": {"slugify": slugify_unicode}}` | 同上 |
| `pymdownx` | MkDocs 設 `pymdownx.slugs.slugify` | 同上，`slugify=pymdownx.slugs.slugify()`（預設 `case="none"`，**不轉小寫**） | `pymdown-extensions` 的版本 |
| `pymdownx-lower` | Material for MkDocs 文件建議的寫法 | 同上，`slugify=pymdownx.slugs.slugify(case="lower")` | 同上 |
| `github-slugger` | GitHub README、Docusaurus | Node：`new MarkdownIt()` 解析文件，每個 `heading_open` 後面那個 `inline` token 的 children 裡，`text` 和 `code_inline` 的 `content` 串起來當標題文字；整份文件共用一個 `new GithubSlugger()`，依序 `slug(文字)` | `github-slugger` 的版本 |
| `markdown-it-anchor` | 直接用 markdown-it 的網站 | Node：`new MarkdownIt().use(anchor)`（全預設），`parse` 後讀每個 `heading_open` 的 `id` 屬性 | `markdown-it-anchor` 的版本 |
| `mdit-vue` | VitePress 預設 | Node：`new MarkdownIt().use(anchor, {slugify})`，`slugify` 來自 `@mdit-vue/shared`（ESM） | `@mdit-vue/shared` 的版本 |

`github-slugger`、`markdown-it-anchor`、`mdit-vue` 都還需要 `markdown-it`；找不到 `markdown-it` 時這三個 skipped，reason `not installed: markdown-it (run slug-twinread --install-js, or run from a project that has it)`。

**每個標題的 `base`（判斷空字串和撞號用）：**
- Python 四個：`slugify函式(html.unescape(token["name"]), "-")`，`token` 是 `toc_tokens` 裡對應的項目。Python-Markdown 的 `unique()` 會把空字串改成 `_1`、`_2`…，所以 `id` 看不出是空的，要看 `base`。
- Node 三個：單獨算（`single`）的結果。

### `@mdit-vue/shared` 收不收：收，名稱 `mdit-vue`

理由（12-11 實測，34 個標題、整份文件）：
1. 它是 VitePress 預設的錨點 slugify，是「文件從 MkDocs 搬到 VitePress」情境的另一端，不收就答不了「搬到 VitePress 會斷幾個錨點」。
2. 結果和其他產生器差很多，不能用別的代替：和 `markdown-it-anchor` 預設只有 14 個相同（解碼後），和 `github-slugger` 16 個，和 `python-markdown-unicode` 16 個。它的特殊行為包括：NFKD 後去掉重音但保留中日韓文字（`C'est déjà l'été` → `c-est-deja-l-ete`）、保留 emoji（`🎉🚀✨` → `🎉🚀✨`）、數字開頭加底線（`2026` → `_2026`）、全形英數轉半形（`ＡＰＩ　設定１２３` → `api-設定123`）、括號變成連字號（`API 參考（v2）` → `api-參考-v2`）。
3. 成本小：多一個 npm 套件（加上它帶的 `@mdit-vue/types`），而且本來就要裝 `markdown-it`。

限制（寫進 README）：工具不裝 VitePress，只重現「markdown-it 預設 + markdown-it-anchor + @mdit-vue/shared slugify」這個組合；VitePress 另外開了 `html: true` 和其他外掛（emoji 短碼等），標題裡有 HTML 或 `:emoji:` 短碼時結果可能不同。版本欄顯示的是 `@mdit-vue/shared` 的版本，不是 VitePress 的。

### 錨點的近似方式與限制

| 產生器 | 工具做法 | 和真實環境一致嗎 |
|---|---|---|
| Python 四個 | 真的跑 Python-Markdown 的 `toc` 擴充（它先把標題渲染成 HTML、去掉標籤、還原實體，再 slugify，再 `unique()`） | 和只開 `toc` 的 Python-Markdown 一致。MkDocs 預設還開了 `attr_list` 等擴充，`{#id}` 這類寫法不在範圍內 |
| `github-slugger` | 用 markdown-it 預設設定（CommonMark，`html: false`）渲染，取 `text` 和 `code_inline` 文字，再交給 github-slugger | **近似**。GitHub 用 cmark-gfm 渲染後取標題文字。已知會不同：行內 HTML（工具當成純文字，GitHub 會去掉標籤，例如 `<kbd>Ctrl</kbd>`）、`:emoji:` 短碼（GitHub 先換成 emoji）、GFM 自動連結。GitHub 的 HTML `id` 有 `user-content-` 前綴，但網址片段不用寫前綴，工具比的是片段。Docusaurus 用 MDX 解析，同樣是近似 |
| `markdown-it-anchor` | 真的跑 markdown-it + 外掛，全預設 | 和全預設的 markdown-it 一致 |
| `mdit-vue` | 見上一節 | 近似 VitePress |

實測裡 Markdown 解析造成的差別（12-11）：
- 行內語法：`Use \`npm install\` first`、`**粗體** 標題`、`[連結](x) 說明` 三個標題，各產生器拿到的是解析後的文字（`Use npm install first`、`粗體 標題`、`連結 說明`）。如果把原字串直接交給 slug 函式（`raw`），`[連結](x) 說明` 在 7 個產生器裡都會不同（例如 `github-slugger` 會是 `連結x-說明`，實際是 `連結-說明`）。這就是為什麼工具在 `anchor` 模式一定先組成 Markdown 文件再算。
- Python-Markdown 和 markdown-it 讀到的標題文字有 5 個不同：Python-Markdown 會把行尾的 `#` 一律當成結尾符號（`C++ vs C#` → `C++ vs C`；CommonMark 規定前面要有空白才算），會把連續空白和全形空白 U+3000 變成一個半形空白（`ＡＰＩ　設定１２３`、`  spaces  and--dashes  `），`&` 在 toc 的 `name` 裡是 `&amp;`（slugify 前會還原，不影響結果）。

## 比對

每個標題分開比，只看可用的函式庫（skipped 的不算）。

1. **比對值**：`url` 模式是函式的結果字串。`anchor` 模式是整份文件裡的 `id`；`markdown-it-anchor` 的值先做百分比解碼（`urllib.parse.unquote(v, errors="strict")`，UTF-8），其他函式庫的值不解碼（它們不會輸出百分比編碼）。
2. **分組**：比對值完全相同（區分大小寫、逐字元比較，不做 Unicode 正規化）的函式庫一組。只有一組是 `same`，兩組以上是 `differ`。
3. **空字串**：`url` 模式是結果為 `""`；`anchor` 模式是 `base` 為 `""`（Python-Markdown 會顯示成 `_N`，github-slugger 第二個空的會顯示成 `-1`，都算空）。
4. **撞號**：同一個函式庫裡，兩個**不同**的輸入（字串不相等）得到相同的非空比對值（`anchor` 模式用 `base` 比，`markdown-it-anchor` 一樣先解碼）。
   - `url` 模式是對稱的：每個標題都列出和它撞號的其他標題（依輸入順序，不重複）。
   - `anchor` 模式只標在後出現的那個（先出現的拿到乾淨的 id，後面的被加號碼）。
   - 完全相同的標題重複出現：`url` 模式不標；`anchor` 模式標 `repeat`（產生器會加號碼）。
   - 空字串不算撞號（所有空字串本來就互撞，已經用「空字串」標出）。
5. **百分比編碼的呈現**：分組和文字輸出都用解碼後的值，另外加一行提示寫出原始的編碼值。理由：解碼只為了分組，不代表連結一定有效。HTML 規格找片段目標時，先用原始片段比 `id`，找不到再用百分比解碼後的**片段**比（`id` 本身不解碼）；`#安裝與設定` 這種連結會被瀏覽器編碼成 `%E5...`，所以找得到 `id="%E5%AE%89%E8%A3%9D%E8%88%87%E8%A8%AD%E5%AE%9A"`，但 `#c++` 找不到 `id="c%2B%2B"`（只有 `#c%2B%2B` 找得到）。README 要說明：建立對照表時用 JSON `results` 裡的真正 id。但 `+`、`,`、`&` 這類符號不同：`markdown-it-anchor` 把 `C++` 編成 `c%2B%2B`，解碼後是 `c++`，和其他產生器的 `c-c` 仍然不同，照樣分到不同組。JSON 同時保留原始值和解碼值。

### 提示

成立的依下表順序全部列出（`same` 時也要列，空字串的標題常常所有函式庫都同意是空的）。

| 代碼 | 模式 | 條件 | 說明文字 |
|---|---|---|---|
| `empty` | 兩種 | 有函式庫是空字串 | `empty slug in <函式庫，標準順序>` |
| `numbered` | anchor | `empty` 的函式庫裡有 Python 四個之一 | `Python-Markdown turns an empty slug into _1, _2, ... by position in the document, so this anchor changes when a heading that also gets a number is added above it` |
| `collision` | 兩種 | 撞號；和同一組其他標題撞號的函式庫合成一行，依第一個函式庫的標準順序排 | url：`same slug as "<標題>", "<標題>" in <函式庫>`；anchor：同上再加 `: the anchor gets a suffix` |
| `repeat` | anchor | 前面有完全相同的標題，而且至少一個函式庫在整份文件裡的 id 和單獨算的 `single` 不同 | `same title as an earlier heading: the anchor gets a suffix in <id 和 single 不同的函式庫，標準順序>`（同樣顯示成 `Foo` 的 `## Foo ##  ` 和 `## Foo`，Python-Markdown 讀成不同文字，不會加號碼，就不列） |
| `percent_encoded` | anchor | `markdown-it-anchor` 的原始值和解碼值不同 | `markdown-it-anchor writes this id percent-encoded: <原始值>` |
| `heading_text` | anchor | Python-Markdown（`html.unescape(token["name"])`）和 markdown-it 讀到的標題文字不同 | `Python-Markdown reads the heading text as "<文字>", markdown-it as "<文字>"` |
| `markdown_text` | anchor | 上一條不成立，且 markdown-it 有跑（有它的標題文字）而且和 `title.strip()` 不同；只跑 Python 產生器時不出現 | `heading text after Markdown: "<文字>"` |

### 每個函式庫的統計

至少 2 個標題、而且有任何空字串或撞號時才印。每個有空字串或撞號的函式庫一行（標準順序）：空字串的標題數、捲入撞號的標題數（`url` 模式兩邊都算；`anchor` 模式只算後出現的那個）。

## 結束碼

| 碼 | 意思 |
|---|---|
| 0 | 至少 2 個函式庫可用，每個標題都是 `same`，而且沒有空字串、沒有撞號（`repeat` 不算問題） |
| 1 | 至少 2 個函式庫可用，而且至少一個標題是 `differ`、或有空字串、或有撞號 |
| 2 | 可用的函式庫少於 2 個，無法比對 |
| 3 | 參數錯誤：沒有標題（而且沒有 `--install-js`）、`anchor` 模式的標題含換行、命令列參數不是合法 UTF-8、`--libs` 有空的名稱、`--file` 或 `--markdown` 讀不到、`--markdown` 檔裡沒有任何 ATX 標題、`--markdown` 和位置參數或 `--file` 一起用、`--libs` 有不認得的名稱或和模式不符或混了兩組、`--install-js` 失敗。argparse 的錯誤也要回 3，不是 2 |

## `--markdown`

- 檔案用 UTF-8 讀（有 BOM 就去掉），`\r\n` 當成 `\n`。
- 第一行是 `---` 時，到下一個 `---` 或 `...` 為止是 front matter，跳過。
- 圍欄程式碼區塊：行首 0–3 個空白後接 3 個以上的 `` ` `` 或 `~` 開始，遇到同一種字元、長度不少於開頭的行結束（檔案結尾也算結束）。區塊內不抓。
- 標題：符合 `^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$` 的行。組文件時用原本的 `#` 數量和去掉前導空白的整行；顯示用的標題是第二組，去掉 CommonMark 的結尾序列（`[ \t]+#+$`，或整段只有 `#`）。
- 只抓頂層的標題：清單項目（含項目內縮排的續行）、HTML 區塊（CommonMark 第 1–6 種，含 `<!-- -->` 註解）裡的行不抓；引言區塊的行以 `>` 開頭，本來就不符合。
- 抽出標題後再組文件，所以 id 是近似值：依賴頁面其他部分的東西會遺失，例如 `# [Go][r]` 加上 `[r]: /path`，完整頁面是 `go`，工具是 `gor`（寫進 README 和 SKILL）。
- 限制（寫進 README）：不抓 setext 標題（`===`／`---` 底線）、HTML 標題（`<h2>`）、在清單或引言區塊裡的標題、HTML 區塊裡的行、MDX 元件；不認得自訂 id（`{#custom-id}`，會被當成標題文字的一部分）；Docusaurus 的 `toc_max_heading_level` 這類設定不影響 id，所以不處理。

## 輸出

### 標題與值的寫法

文字輸出裡，標題和結果原樣印出；但如果頭尾有空白，或含 Unicode 類別 `Cc`、`Cf` 的字元，就改成用雙引號包起來：`Cc`、`Cf` 字元寫成 `\uXXXX`（小寫 4 位十六進位；U+FFFF 以上的字元寫成兩個 UTF-16 surrogate，例如 U+E0001 是 `\udb40\udc01`），`"` 和 `\` 前面加 `\`。空字串印成 `""`。提示文字裡引用的標題一律用雙引號包（同樣的跳脫規則）。JSON 輸出一律是原值。

### 文字（預設）

格式：
- 第 1 行 `slug-twinread <版本>`，第 2 行 `mode: url` 或 `mode: anchor`，第 3 行 `checked by:`（每個函式庫 `名稱 版本`，標準順序，變體也各寫一次），第 4 行 `skipped:`（`名稱 (reason)`，逗號分隔；沒有就 `none`），空一行。
- 每個標題一段，段與段之間空一行：
  - `differ`：`DIFF  <標題>  <組數> different results from <N>`，接著每組一行 `  <值>  <- <函式庫，標準順序>`；組的順序依各組第一個函式庫的標準順序。
  - `same`：`SAME  <標題>  <值> from all <N>`。
  - 然後每個提示一行 `  note: <說明文字>`。
  - N 是可用的函式庫數。
- 每個函式庫的統計（若有）：`per library:`，每行 `  <名稱靠左補到最長名稱的寬度>  <E> empty, <C> in collisions`，之後空一行。
- 最後一行 `K of M titles slugged differently.`（K 是 `differ` 的標題數，M 是標題數，含重複的）。

完整範例一（2026-12-11 實測值；所有函式庫都可用）：

`slug-twinread "台灣 AI 工具 2026" "C'est déjà l'été" "Hello World!" "Hello, World" "日本語のタイトル" 2026`

```
slug-twinread 0.1.0
mode: url
checked by: python-slugify 9.2.1, django 6.1.4, django-unicode 6.1.4, slugify 1.6.9, slugify-strict 1.6.9, @sindresorhus/slugify 4.0.1
skipped: none

DIFF  台灣 AI 工具 2026  4 different results from 6
  tai-wan-ai-gong-ju-2026  <- python-slugify
  ai-2026  <- django, slugify-strict, @sindresorhus/slugify
  台灣-ai-工具-2026  <- django-unicode
  AI-2026  <- slugify

DIFF  C'est déjà l'été  4 different results from 6
  c-est-deja-l-ete  <- python-slugify, @sindresorhus/slugify
  cest-deja-lete  <- django, slugify-strict
  cest-déjà-lété  <- django-unicode
  C'est-deja-l'ete  <- slugify

DIFF  Hello World!  2 different results from 6
  hello-world  <- python-slugify, django, django-unicode, slugify-strict, @sindresorhus/slugify
  Hello-World!  <- slugify
  note: same slug as "Hello, World" in python-slugify, django, django-unicode, slugify-strict, @sindresorhus/slugify

DIFF  Hello, World  2 different results from 6
  hello-world  <- python-slugify, django, django-unicode, slugify-strict, @sindresorhus/slugify
  Hello-World  <- slugify
  note: same slug as "Hello World!" in python-slugify, django, django-unicode, slugify-strict, @sindresorhus/slugify

DIFF  日本語のタイトル  3 different results from 6
  ri-ben-yu-notaitoru  <- python-slugify
  ""  <- django, slugify, slugify-strict, @sindresorhus/slugify
  日本語のタイトル  <- django-unicode
  note: empty slug in django, slugify, slugify-strict, @sindresorhus/slugify

SAME  2026  2026 from all 6

per library:
  python-slugify         0 empty, 2 in collisions
  django                 1 empty, 2 in collisions
  django-unicode         0 empty, 2 in collisions
  slugify                1 empty, 0 in collisions
  slugify-strict         1 empty, 2 in collisions
  @sindresorhus/slugify  1 empty, 2 in collisions

5 of 6 titles slugged differently.
```

結束碼 1。

完整範例二（`anchor`，實測值）：

`slug-twinread --mode anchor 安裝與設定 "API 參考（v2）" "C++ / C# 範例" "Getting Started" "Getting Started" "Hello World!" "Hello, World"`

```
slug-twinread 0.1.0
mode: anchor
checked by: python-markdown 3.11.4, python-markdown-unicode 3.11.4, pymdownx 13.1.2, pymdownx-lower 13.1.2, github-slugger 2.0.0, markdown-it-anchor 10.1.0, mdit-vue 4.0.0
skipped: none

DIFF  安裝與設定  2 different results from 7
  _1  <- python-markdown
  安裝與設定  <- python-markdown-unicode, pymdownx, pymdownx-lower, github-slugger, markdown-it-anchor, mdit-vue
  note: empty slug in python-markdown
  note: Python-Markdown turns an empty slug into _1, _2, ... by position in the document, so this anchor changes when a heading that also gets a number is added above it
  note: markdown-it-anchor writes this id percent-encoded: %E5%AE%89%E8%A3%9D%E8%88%87%E8%A8%AD%E5%AE%9A

DIFF  API 參考（v2）  5 different results from 7
  api-v2  <- python-markdown
  api-參考v2  <- python-markdown-unicode, pymdownx-lower, github-slugger
  API-參考v2  <- pymdownx
  api-參考（v2）  <- markdown-it-anchor
  api-參考-v2  <- mdit-vue
  note: markdown-it-anchor writes this id percent-encoded: api-%E5%8F%83%E8%80%83%EF%BC%88v2%EF%BC%89

DIFF  C++ / C# 範例  5 different results from 7
  c-c  <- python-markdown
  c-c-範例  <- python-markdown-unicode, mdit-vue
  C--C-範例  <- pymdownx
  c--c-範例  <- pymdownx-lower, github-slugger
  c++-/-c#-範例  <- markdown-it-anchor
  note: markdown-it-anchor writes this id percent-encoded: c%2B%2B-%2F-c%23-%E7%AF%84%E4%BE%8B

DIFF  Getting Started  2 different results from 7
  getting-started  <- python-markdown, python-markdown-unicode, pymdownx-lower, github-slugger, markdown-it-anchor, mdit-vue
  Getting-Started  <- pymdownx

DIFF  Getting Started  3 different results from 7
  getting-started_1  <- python-markdown, python-markdown-unicode, pymdownx-lower
  Getting-Started_1  <- pymdownx
  getting-started-1  <- github-slugger, markdown-it-anchor, mdit-vue
  note: same title as an earlier heading: the anchor gets a suffix in python-markdown, python-markdown-unicode, pymdownx, pymdownx-lower, github-slugger, markdown-it-anchor, mdit-vue

DIFF  Hello World!  3 different results from 7
  hello-world  <- python-markdown, python-markdown-unicode, pymdownx-lower, github-slugger, mdit-vue
  Hello-World  <- pymdownx
  hello-world!  <- markdown-it-anchor

DIFF  Hello, World  4 different results from 7
  hello-world_1  <- python-markdown, python-markdown-unicode, pymdownx-lower
  Hello-World_1  <- pymdownx
  hello-world-1  <- github-slugger, mdit-vue
  hello,-world  <- markdown-it-anchor
  note: same slug as "Hello World!" in python-markdown, python-markdown-unicode, pymdownx, pymdownx-lower, github-slugger, mdit-vue: the anchor gets a suffix
  note: markdown-it-anchor writes this id percent-encoded: hello%2C-world

per library:
  python-markdown          1 empty, 1 in collisions
  python-markdown-unicode  0 empty, 1 in collisions
  pymdownx                 0 empty, 1 in collisions
  pymdownx-lower           0 empty, 1 in collisions
  github-slugger           0 empty, 1 in collisions
  mdit-vue                 0 empty, 1 in collisions

7 of 7 titles slugged differently.
```

（上面兩段是用 `measure/render_example.py` 從實測值產生的；測試要逐字比對，`checked by:` 那行除外。）

### JSON（`--json`）

```json
{
  "tool": "slug-twinread", "version": "0.1.0", "mode": "anchor",
  "libraries": [{"name": "python-markdown", "status": "ok", "version": "3.11.4", "reason": null}],
  "inputs": [{
    "input": "安裝與設定", "status": "differ",
    "results": {"python-markdown": "_1", "markdown-it-anchor": "%E5%AE%89%E8%A3%9D%E8%88%87%E8%A8%AD%E5%AE%9A"},
    "decoded": {"markdown-it-anchor": "安裝與設定"},
    "groups": [{"value": "_1", "libs": ["python-markdown"]}, {"value": "安裝與設定", "libs": ["python-markdown-unicode", "..."]}],
    "empty": ["python-markdown"],
    "collisions": [{"libs": ["python-markdown"], "with": ["..."]}],
    "single": {"python-markdown": "_1"},
    "heading_text": {"python-markdown": "安裝與設定", "markdown-it": "安裝與設定"},
    "notes": [{"code": "empty", "text": "empty slug in python-markdown"}]
  }],
  "per_library": [{"name": "python-markdown", "empty": 1, "collisions": 1}],
  "summary": {"inputs": 7, "differ": 7, "empty": 1, "collisions": 1}
}
```

- 一律以 UTF-8 寫到 stdout（不受 `PYTHONIOENCODING`、locale 影響）。不是合法 UTF-8 的命令列參數在入口就回結束碼 3。
- `libraries` 照標準順序（只列該模式的），`status` 是 `ok` 或 `skipped`。
- 可用的函式庫少於 2 個（結束碼 2）時，`inputs` 仍列出每一個輸入和可用函式庫的結果、空字串與撞號，`status` 一律是 `not_compared`（0 個可用時 `results`、`groups` 是空的）；`summary.inputs` 是實際的輸入數，`summary.differ` 是 0。文字輸出只印前 4 行。
- `results`：每個可用函式庫的原始結果（`anchor` 是整份文件裡的 `id`）。`decoded`：只有解碼後不同的才列。`groups[].value` 是比對值（解碼後）。
- `empty`、`collisions[].libs` 照標準順序；`collisions[].with` 照輸入順序。沒有時是空陣列。
- `single`、`heading_text` 只在 `anchor` 模式出現（`url` 模式不寫這兩個鍵）。
- `per_library` 每個可用函式庫都列（含 0）。`summary.empty` 是至少一個函式庫為空字串的標題數；`summary.collisions` 是有 `collision` 提示的標題數。

### `tests/expected.json` 的結構（已備好）

`versions`、`python`、`node`、`titles`（34 個，依 `tests/titles.txt` 順序）、`heading_text`（`python-markdown` 與 `markdown-it` 各一個陣列）、`url`（每個函式庫一個陣列）、`anchor`（每個函式庫有四個陣列：`document` 是整份文件依序處理的 id；`single` 是單獨一份文件的 id；`base` 是判斷空字串用的值；`raw` 是把原字串直接交給 slug 函式的結果，只供說明 Markdown 解析的影響，工具不輸出）。

## Node 端

- 開一個 `node js_runner.js` 子行程（不要用 shell），環境變數照抄目前的環境。從 stdin 傳 JSON：模式、標題清單、組好的 Markdown 文件、要跑的 JS 函式庫、搜尋路徑。從 stdout 讀 JSON：每個函式庫的版本與路徑（或找不到的原因），以及結果（`anchor` 模式含 `document`、`single`、`heading_text`）。
- 找函式庫：`require.resolve(name, {paths: [process.cwd(), 快取資料夾]})`。**目前資料夾優先**，因為使用者專案裡裝的版本才是他們實際在跑的。ESM 套件（`@sindresorhus/slugify`、`github-slugger`、`@mdit-vue/shared`）解析到路徑後用 `import(pathToFileURL(resolved).href)` 載入（12-11 確認三個都能被 `require.resolve` 找到）。版本從解析到的檔案往上找，第一個 `name` 等於函式庫名稱的 `package.json`。`slugify` 和 `slugify-strict` 是同一個套件；`markdown-it` 只解析一次，三個錨點產生器共用。測試要能把搜尋路徑指到 `tests/`。
- 找不到 `node`：JS 函式庫都 skipped，reason `node not found`。找不到某個套件：reason `not installed (run slug-twinread --install-js, or run from a project that has it)`。
- 子行程逾時 60 秒，逾時就 JS 函式庫都 skipped，reason `node timed out`。

### `--install-js`

- 快取資料夾：`$XDG_CACHE_HOME/slug-twinread/node`，沒設就 `~/.cache/slug-twinread/node`。
- 先印出要執行的指令，再執行（不用 shell）：`npm install --prefix <快取資料夾> --ignore-scripts --no-audit --no-fund slugify@1.6.9 @sindresorhus/slugify@4.0.1 github-slugger@2.0.0 markdown-it@15.0.3 markdown-it-anchor@10.1.0 @mdit-vue/shared@4.0.0`。
- 指令和 npm 的輸出都走 stderr，stdout 只留報告。
- 成功時，沒有給標題就結束碼 0；有給就接著比對。找不到 `npm`、逾時（120 秒）或安裝失敗就結束碼 3。

## 12-11 實測摘要（`tests/titles.txt`，34 個標題）

版本：python-slugify 9.2.1、Django 6.1.4、Markdown 3.11.4、pymdown-extensions 13.1.2（Python 3.12.13，3.13.13 結果相同）；Node v24.16.0：slugify 1.6.9、@sindresorhus/slugify 4.0.1、github-slugger 2.0.0、markdown-it 15.0.3、markdown-it-anchor 10.1.0、@mdit-vue/shared 4.0.0。

**`url`（6 個函式庫）：**
- 34 個裡 28 個結果不同；6 個全部一致（`  spaces  and--dashes  `、`emoji 🎉 party`、`🎉🚀✨`（全部是空字串）、`2026`、`hello world`、`foo-bar baz`）。
- 空字串：`django` 11 個（所有中日韓、希臘、俄、阿拉伯文標題，加上 emoji 和純符號）、`slugify-strict` 8 個、`slugify` 7 個、`@sindresorhus/slugify` 7 個、`python-slugify` 2 個、`django-unicode` 2 個。`🎉🚀✨` 在六個裡都是空字串。
- 撞號：`Hello World!`、`Hello, World`、`hello world` 三個在 `python-slugify`、`django`、`django-unicode`、`slugify-strict`、`@sindresorhus/slugify` 都變成 `hello-world`（`slugify` 預設保留大小寫和 `!`，反而沒撞）；`foo_bar baz` 和 `foo-bar baz` 在 `python-slugify`、`@sindresorhus/slugify` 撞成 `foo-bar-baz`。
- 兩兩相同的標題數（滿分 34）：`django` 對 `slugify-strict` 26、`slugify-strict` 對 `@sindresorhus/slugify` 25、`python-slugify` 對 `django` 16、`slugify`（預設）對 `python-slugify` 只有 6。
- 其他值得注意：`ＡＰＩ　設定１２３` 在 npm `slugify` 兩種設定都是空字串（全形字不在它的對照表裡），其他函式庫會轉成半形；`!@#$%^&*()` 在 npm `slugify` 變成 `!@dollarpercentand*()`、`@sindresorhus/slugify` 變成 `and`。

**`anchor`（7 個產生器，整份文件）：**
- 34 個裡 34 個至少有一個產生器不同（解碼後比也是 34）；單獨算（`single`）是 32 個。主因是 `pymdownx` 預設不轉小寫、`markdown-it-anchor` 不刪標點。只看 `python-markdown-unicode`、`pymdownx-lower`、`github-slugger` 三個時，34 個裡 10 個不同。
- 空字串（`base`）：`python-markdown` 12 個（所有非拉丁字母的標題，加上 emoji、純符號、`**粗體** 標題`、`[連結](x) 說明`），在文件裡變成 `_1` 到 `_12`，依出現順序編號——在前面插一個中文標題，後面所有中文標題的錨點都會改變；`python-markdown-unicode`、`pymdownx`、`pymdownx-lower` 各 2 個（`🎉🚀✨`、`!@#$%^&*()`，變成 `_1`、`_2`）；`github-slugger` 2 個（變成 `""` 和 `-1`）；`mdit-vue` 1 個（`!@#$%^&*()` → `""`）；`markdown-it-anchor` 0 個（它只做百分比編碼，什麼都不刪）。
- 撞號：`Hello World!`、`Hello, World`、`hello world` 在 `python-markdown`、`python-markdown-unicode`、`pymdownx-lower`、`github-slugger`、`mdit-vue` 撞號，後兩個被改成 `hello-world_1`／`hello-world_2`（Python 系）或 `hello-world-1`／`hello-world-2`（JS 系）；`pymdownx` 區分大小寫，只有前兩個撞；`markdown-it-anchor` 都沒撞（`hello-world!`、`hello%2C-world`、`hello-world`）；`mdit-vue` 另外把 `foo_bar baz`、`foo-bar baz` 撞成 `foo-bar-baz`／`foo-bar-baz-1`。
- 重複標題 `Getting Started`：Python 系加 `_1`，JS 系加 `-1`——就算兩邊 slug 規則一樣，重複標題的錨點也一定不同。
- 兩兩相同的標題數（整份文件，滿分 34）：`python-markdown-unicode` 對 `pymdownx-lower` 30、`pymdownx-lower` 對 `github-slugger` 27、`python-markdown-unicode` 對 `github-slugger` 24、`github-slugger` 對 `markdown-it-anchor`（解碼後）20、`github-slugger` 對 `mdit-vue` 16、**`python-markdown`（MkDocs 預設）對 `github-slugger` 只有 9**。
- 百分比編碼：`markdown-it-anchor` 的結果有 24 個含百分比編碼（所有非 ASCII 字元，加上 `&`、`,`、`+`、`#`、`?` 等符號）。

## 測試（驗收條件）

全部用 `uv run pytest` 執行；JS 部分先 `npm ci --prefix tests --ignore-scripts`。

- `tests/test_libs.py`
  - `url`：`expected.json` 的每個標題 × 6 個函式庫，結果和 `url[lib][i]` 完全相同。
  - `anchor`：把 34 個標題組成一份文件跑一次，7 個產生器的 id 和 `anchor[lib]["document"]` 完全相同；每個標題單獨跑，和 `single` 相同；`base` 也相同；`heading_text` 兩個陣列相同。
  - Node 函式庫從 `tests/` 找，找不到 `node` 或函式庫時 skip 並寫原因；**環境變數 `CI` 有設時，skip 改成 fail**。
- `tests/test_compare.py`（合成資料）：分組；百分比解碼後相同要分到同一組、`c%2B%2B` 不能和 `c-c` 同組；空字串（含 Python 的 `_N` 與 github-slugger 的 `-1` 都算空）；`url` 撞號是對稱的、`anchor` 撞號只標後面那個；完全相同的標題在 `url` 不算撞號、在 `anchor` 是 `repeat`；每一種提示成立和不成立各一個例子；每個函式庫的統計；標題與值的寫法（頭尾空白、零寬空白、空字串、引號和反斜線）。
- `tests/test_markdown_input.py`：清單項目（含續行、項目內圍欄）與 HTML 區塊（含註解）裡的標題不抓；ATX 標題 1–6 級；行首 4 個空白不算；圍欄（`` ``` `` 和 `~~~`，含長度較長的開頭）內的 `#` 不抓；front matter 跳過；setext 不抓；結尾序列 `## Foo ##` 顯示成 `Foo`、`# C#` 顯示成 `C#`；沒有標題時結束碼 3。
- `tests/test_cli.py`：
  - 結束碼 0（例如 `slug-twinread 2026 getting-started`：兩個標題在 6 個 url 函式庫全部相同、沒空字串、沒撞號）、1、2（`--libs django`）、3。
  - 上面兩個文字範例逐字比對（`checked by:` 那行除外）。
  - 模式推斷：沒給 `--mode` 是 `url`；`--markdown` 是 `anchor`；`--libs python-markdown,github-slugger` 是 `anchor`；`--libs django,github-slugger` 回 3；`--mode url --libs github-slugger` 回 3。
  - JSON 結構（`url` 模式沒有 `single`、`heading_text`）；`--file -` 從 stdin 讀（含頭尾空白的行要原樣保留，只有空白的行不跳過）；`--libs` 名稱錯誤、`--file` 或 `--markdown` 不存在都回 3；`--markdown` 和位置參數一起用回 3；`--install-js` 失敗時 stdout 是空的。
- `tests/test_docs.py`：README 的三段 console 範例逐字等於實際輸出（`python tests/test_docs.py --update` 重跑貼上）；SKILL.md front matter 用 YAML 解析後 `description` 完整；sdist 內含 `tests/expected.json`、`titles.txt`、`package.json`、`package-lock.json`、`conftest.py`（`MANIFEST.in`）。
- `tests/test_cli.py` 另含：Node 搜尋順序（專案版優先於快取版）、Node 逾時 60 秒、npm 逾時／非零結束／成功路徑（無標題回 0、有標題接著比對且 `--json` 可解析）。
- 判斷 CI 用 `"CI" in os.environ`（有設就算，空字串也算），所有 skip 共用 `tests/conftest.py` 的 `skip_or_fail`。
- CI 和發布的 workflow 照範本，測試要能在那個環境全部通過、沒有 skip。

## Agent skill

`skills/slug-twinread/SKILL.md`（英文），frontmatter 有 `name` 和 `description`。內容：
- 什麼時候用：網站搬遷（Django、WordPress → Next.js 等）前確認網址會不會變；文件從 MkDocs 搬到 Docusaurus 或 VitePress；README 錨點連結在文件網站失效；標題是中文、日文、韓文等非拉丁文字；換 slug 套件或升版。
- 怎麼跑：`uvx slug-twinread '<title>'`；要比 JS 函式庫先跑一次 `uvx slug-twinread --install-js`，或在已經裝了那些套件的專案資料夾裡執行。搬遷時只比前後兩個用 `--libs`。整份文件用 `--markdown docs/page.md`。
- 怎麼讀結果、空字串與撞號的提示、結束碼。
- 修正原則（不判斷誰對）：搬遷前先產生新舊對照表並加轉址；文件網站明確設定 slugify（例如 MkDocs 改用 `slugify_unicode` 或 `pymdownx.slugs.slugify(case="lower")`），不要靠預設值；重要標題加自訂 id；避免同一頁有只差標點或大小寫的標題；MkDocs 預設的 `_N` 錨點不要拿來外部連結。

## README

英文。開頭一句話說明，接著用實際執行的輸出示範一個 `url` 例子、一個 `anchor` 例子、一個 `--markdown` 例子（**輸出要貼實際跑出來的，不可以手寫**）；再寫安裝、選項、模式推斷、結束碼、`--install-js`、每個錨點產生器的近似方式與限制（上面「錨點的近似方式與限制」那張表）、`--markdown` 的限制、不支援的東西和原因、版本會影響結果、以及「差異多半是設計選擇，工具不判斷誰對」。
