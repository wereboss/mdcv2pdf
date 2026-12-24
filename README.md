# `mdcv2pdf` (`cv2pdf`)

Offline Markdown CV and cover letter converter that transforms pure, structured Markdown into clean, printable HTML and deterministic offline PDF through configurable Jinja2 HTML templates.

---

## Project Overview & Philosophy

- **Single Source of Truth:** Your Markdown file owns 100% of your content. You never edit HTML to update dates, bullets, or wording.
- **Separation of Concerns:** Templates (`templates/<name>/`) govern visual layout; configuration files and CLI flags govern styling, section filtering, ordering, and print furniture.
- **100% Offline & Pinned:** Runs completely offline with pinned Python dependencies (`Jinja2`, `MarkupSafe`, `PyYAML`, `PyMuPDF`). No network calls, no remote fonts, no telemetry, and no OS/system library requirements.
- **Exact Text Fidelity & Zero Introduced Characters:**
  - Zero smart typography conversions (`--`, `---`, straight quotes `'..."`, and `...` are never rewritten).
  - Automatic hyphenation is disabled in every stylesheet (`hyphens: none; -webkit-hyphens: none; -moz-hyphens: none;`).
  - Templates never inject literal dashes, pipes, or decorative text punctuation between author fields in HTML `<body>`; visual separation relies purely on CSS layout, spacing, typography, and borders.
- **Deterministic Output:** Identical inputs produce byte-identical HTML and byte-identical PDFs (pinned metadata timestamps, stripped XMP metadata, and deterministic trailer `/ID` normalization) with identical page counts and extracted text.
- **Progressive Delivery (Current Baseline: MVP 3 / `v0.3.0` — Stage 3: Quick Batch Handling — Wildcards, Folders & Folder Output Routing):**
  - **Stage 1 (MVP 1, completed):** Full Markdown parser, strict `file:line` validator, 5-layer configuration cascade, section filtering & reordering, print furniture `@page` CSS margin boxes, Jinja2 HTML rendering, template collection, and `cv2pdf` CLI (`--check`, `--html-only`, `--list-templates`).
  - **Stage 2 (MVP 2 / MVP 2.1 / MVP 2.2, completed):** Offline PyMuPDF (`pymupdf.Story`) deterministic PDF rendering, co-emitted intermediate `.html` + `.pdf`, PDF margin-box print furniture, deterministic entry-boundary pagination (zero split entries, zero orphan section headings, bullet-boundary splits for oversized >1-page entries), inline Markdown in headlines & contact lines, single-line entry headings with dates, exact page-count reporting, non-blocking `page_count_target` warnings, bulletproof trailer `/ID` determinism, standalone template-bundled wheel & cross-platform portable packages, and pluggable `pdf_backend` config hook.
  - **Stage 3 (MVP 3, current):** Quick Batch Handling via `cv2pdf` CLI and shared `pipeline.py` batch engine (`resolve_input_paths`, `run_batch`) supporting multiple files, quoted/shell-expanded wildcards (`*.md`, `**/*.md`), directories, intuitive folder output routing (`--out <folder>`, `--out-dir <folder>`, source-folder default), continue-on-error isolation, duplicate output-path collision protection, and aggregate exit codes. Optional WeasyPrint fallback backend remains deferred unless a future template requires CSS3 beyond PyMuPDF.
  - **Stage 4 (Planned):** Interactive Textual TUI (`cv2pdf --tui`) with batch queue powered by the shared `pipeline.py` batch engine.

---

## Installation & Setup

Requires **Python 3.10+**. All dependencies (`Jinja2`, `MarkupSafe`, `PyYAML`, `PyMuPDF`) are pure Python or self-contained binary wheels—**zero OS/apt libraries** required.

### Option 1 — Install on Another Machine (Recommended: Release Wheel or `pipx`)

The release wheel (`mdcv2pdf-0.3.0-py3-none-any.whl`) bundles all built-in templates inside the package, so `cv2pdf` works from any folder on Linux, macOS, or Windows:

```bash
# Isolated global CLI via pipx (recommended on Linux/macOS/Windows)
pipx install https://github.com/wereboss/mdcv2pdf/releases/download/v0.3.0/mdcv2pdf-0.3.0-py3-none-any.whl

# Or install directly from GitHub tag via pipx / pip
pipx install git+https://github.com/wereboss/mdcv2pdf.git@v0.3.0

# Or into a standard virtual environment
python3 -m venv ~/.venvs/mdcv2pdf
source ~/.venvs/mdcv2pdf/bin/activate   # fish: source ~/.venvs/mdcv2pdf/bin/activate.fish
pip install https://github.com/wereboss/mdcv2pdf/releases/download/v0.3.0/mdcv2pdf-0.3.0-py3-none-any.whl

# Verify installation from any directory
cv2pdf --version
cv2pdf --list-templates
```

### Option 2 — Portable ZIP Bundle (Zero-Config Installers)

Download and unzip `mdcv2pdf-0.3.0-portable.zip` from the GitHub Releases page, then:

- **Linux / macOS:** Run `./install.sh` (provisions `.venv` and symlinks `~/.local/bin/cv2pdf`), or run `./launch.sh --list-templates` directly.
- **Windows:** Run `.\launch.ps1 --list-templates` (PowerShell) or `launch.bat --list-templates` (Command Prompt).

### Option 3 — Local Development / Editable Install

```bash
# 1. Create and activate a virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate

# 2. Install pinned offline dependencies (includes PyMuPDF — zero OS/apt libs required)
pip install -r requirements.txt

# 3. Install mdcv2pdf in editable mode (exposes the `cv2pdf` CLI)
pip install --no-build-isolation --no-deps -e .

# 4. Verify installation
cv2pdf --version
cv2pdf --list-templates
```

You can also invoke the CLI directly via `python3 -m mdcv2pdf`.

---

## Architecture Overview

`mdcv2pdf` executes a deterministic, strictly typed pipeline with zero regex string substitution over rendered HTML:

```text
Markdown File (+ optional YAML frontmatter)
  └─► parser.py & inline.py     # Typed dataclasses + single-pass inline tokenizer
        └─► config.py           # Two-phase 5-layer configuration cascade
              └─► validator.py  # Template-aware structural rules + section control
                    └─► renderer.py      # Jinja2 (autoescape=True) + @page print furniture CSS
                          └─► pdf_renderer.py  # PyMuPDF (Story) offline deterministic PDF + margin furniture
                                └─► Intermediate .html + deterministic .pdf (with page-count reporting)
```

### Core Modules (`src/mdcv2pdf/`)

| Module | Responsibility |
| --- | --- |
| `models.py` | Immutable typed dataclasses: `Document`, `Header` (with `headline_html` / `contact_line_htmls`), `Section` (with `blocks` and `grouped_blocks`), `EntryGroup`, `Entry`, `BulletList`, `BulletItem`, `Paragraph`, `MetadataBlock`, `MetadataItem`. |
| `inline.py` | Single-pass inline Markdown tokenizer (`code`, `links`, `***bold italic***`, `**bold**`, `*italic*`) with exact text fidelity and unclosed-marker validation. |
| `parser.py` | UTF-8 file loader, optional YAML frontmatter parser with 1-indexed physical line tracking, header parser (with inline Markdown validation/rendering on headline and contact lines), hybrid Form 1/Form 2 entry parser, bullet continuation parser, and `## Metadata` parser. |
| `templates.py` | Zero-code discovery of `templates/<name>/` and optional `--templates-dir` overrides. |
| `config.py` | Two-phase 5-layer configuration merge, schema validation (`pdf_backend`, local `.ttf`/`.otf` `@font-face` + `font_file_path`), and case-insensitive section filtering/ordering. |
| `validator.py` | Semantic & template-aware validation (e.g., letter `## Body` requirement, non-empty filtered section set). |
| `renderer.py` | Jinja2 `Environment(autoescape=True)` renderer and CSS-escaped `@page` print furniture builder. |
| `pdf_renderer.py` | Offline PyMuPDF (`pymupdf.Story`) PDF renderer with exact CSS-to-points page/margin geometry, in-memory deterministic entry-boundary pagination enforcement (without mutating intermediate `.html`), `Archive` font embedding, centred PDF margin-box print furniture, byte-identical determinism, and `pdf_backend` dispatch hook. |
| `pipeline.py` | Shared orchestration (`resolve_input_paths`, `check_document`, `render_document_html`, `render_document_pdf`, `run_batch`) used by CLI and future TUI, ensuring atomic-safe writes, continue-on-error batch isolation, and duplicate output-path collision protection. |
| `errors.py` | Structured located errors: `ValidationError` (exit `2`) and `RenderError` (exit `3`). |
| `cli.py` | `argparse` CLI entry point (`cv2pdf`) supporting single-file and quick batch (files, wildcards, directories) conversion with `--out` / `--out-dir` routing. |

---

## Markdown Convention

### CV Convention (Hybrid Form 1 & Form 2)

Documents begin with optional YAML frontmatter (`--- ... ---`), followed by a single `# Full Name` heading, optional headline, verbatim contact line(s), and one or more `## Section` headings.

Both structured entry forms parse into the exact same `Entry` dataclass and can be mixed freely within a single document:

- **Form 1 (Pipe-delimited `###` heading):**
  - 2 fields: `### Title | Dates`
  - 3 fields: `### Title | Organisation | Dates`
  - 4 fields: `### Title | Organisation | Dates | Location`
- **Form 2 (Bold entry line):**
  - `**Organisation — Role Title** — Dates` (or `**Organisation — Role Title** — Dates | Location`)
  - `**Organisation — Role Title**` (when no trailing dates apply)
  - If separator splitting inside the bold span is ambiguous (0 or >1 separators), the entire bold span is preserved verbatim as `title` with zero characters altered.

```markdown
---
template: modern
page_count_target: 2
accent_color: "#1f4e79"
---
# Alex Morgan
Data Engineer

alex@example.com | +65 9000 0000 | Singapore

## Experience
### Data Engineering Lead | Example Bank | 2025 to Present
- Lead engineers and analysts delivering **regulated** data pipelines using `PySpark`.

**Example Fintech, Singapore — Senior Data Engineer** — 2021 to 2025
- Designed automated monitoring and lineage tests ([docs](https://example.com/docs)).

## Education
### Bachelor of Engineering | Example University | 2015 to 2019
```

### Cover Letter Convention

Cover letters flow through the exact same parser and pipeline using `--template letter`:

```markdown
# Alex Morgan
Data Engineer

alex@example.com | +65 9000 0000 | Singapore

## Metadata
Date: 13 December 2026
Recipient: Hiring Manager
Organisation: Example Bank
Subject: Application for Senior Data Engineer

## Salutation
Dear Hiring Manager,

## Body
Opening paragraph written exactly as intended.

Second paragraph addressing role alignment.

## Closing
Yours faithfully,
Alex Morgan
```

Recognised letter metadata keys (`date`, `recipient`, `organisation`, `address`, `subject`) can be supplied in YAML frontmatter, in `## Metadata`, or both (`## Metadata` overrides matching frontmatter keys case-insensitively). Line breaks in `## Closing` are preserved with `<br>`.

### Inline Formatting Rules

Supported inline syntax inside bullets, prose paragraphs, document headlines, and contact lines:
- Inline code: `` `code` `` (inner contents are never re-parsed for `*`, `**`, or links)
- Links: `[label](https://example.com)` (`http://`, `https://`, `mailto:`, or relative paths; unsafe schemes such as `javascript:` fail validation)
- Bold + italic: `***text***`
- Bold: `**text**`
- Italic: `*text*`

Unknown YAML frontmatter keys are preserved in `document.frontmatter` for custom templates and never cause errors.

---

## Configuration Schema & 5-Layer Cascade

Configuration resolves in **two phases** across **five layers** (lowest → highest priority):

1. **Built-in application defaults**
2. **Selected template defaults** (`templates/<effective_template>/defaults.yaml`)
3. **Document YAML frontmatter** (recognised config keys only)
4. **Variant configuration file** (`--config variant.yaml` / `.yml` / `.json`)
5. **Explicit CLI flags** (highest priority — always wins for a single run)

Phase 1 resolves the effective `template` name (`built-in < frontmatter < config file < CLI`), then Phase 2 loads that template's `defaults.yaml` and merges all 5 layers (including deep-merging partial `margins` dicts onto inherited margin sides).

### Recognised Configuration Keys

| Key | Type | Built-In Default | Notes |
| --- | --- | --- | --- |
| `template` | `str` | `"classic"` | Discovered template folder name |
| `page_size` | `str` | `"A4"` | `"A4"`, `"Letter"`, or `"<W><unit> x <H><unit>"` (`mm`, `cm`, `in`, `pt`, `px`) |
| `margins` | `str \| dict` | `15mm` all sides | Scalar length or `{top, right, bottom, left}` |
| `font` | `str` | `"DejaVu Sans"` | System font stack or path to local `.ttf`/`.otf` file (`@font-face`) |
| `font_size` | `str` | `"10pt"` | Positive CSS length (`pt`, `px`, `mm`, `em`, `rem`) |
| `line_height` | `float` | `1.35` | Range `[0.8, 3.5]` |
| `spacing` | `str` | `"normal"` | `"compact"`, `"normal"`, `"relaxed"`, or positive CSS length |
| `accent_color` | `str` | `"#1f4e79"` | CSS hex `#RGB` or `#RRGGBB` |
| `section_order` | `list[str]` | `[]` | Deterministic case-insensitive section ordering |
| `include_sections` | `list[str]` | `[]` | Case-insensitive allow-list (empty = all sections) |
| `exclude_sections` | `list[str]` | `[]` | Case-insensitive omit-list |
| `page_count_target` | `int \| None` | `2` | Positive integer (or `null` to disable) |
| `output` | `str \| None` | `None` | Output path (in `--html-only`, `.pdf` suffix becomes `.html`) |
| `footer` | `str` | `"name-and-page-numbers"` | `"name-and-page-numbers"`, `"page-numbers"`, or `"none"` |
| `header` | `str` | `"none"` | `"none"` or running header string rendered in `@top-center` |
| `document_type` | `str` | `"cv"` | Template hint in `defaults.yaml`: `"cv"` or `"letter"` |
| `pdf_backend` | `str` | `"pymupdf"` | Offline PDF backend (`"pymupdf"` built-in; `"weasyprint"` reserved for Stage 3 optional fallback) |

### Print Furniture (`@page` CSS & PDF Margin Boxes) & Entry-Boundary Pagination

Print headers and footers live exclusively inside page margins — in `@page` `@top-center` / `@bottom-center` CSS margin boxes inside `<style>` for HTML, and drawn inside the PDF top/bottom margin bands (`8pt`, `#666666`, centred, Unicode-capable font) during PyMuPDF rendering — never injected into HTML `<body>`:
- `footer: name-and-page-numbers` → `"<Name> — page " counter(page) " of " counter(pages)` (`<Name> — page 1 of N`)
- `footer: page-numbers` → `"page " counter(page) " of " counter(pages)` (`page 1 of N`)
- `footer: none` → footer omitted
- `header: "<text>"` → `"<text>"` in top margin box
- `header: none` → header omitted

All built-in templates wrap each entry and its following child blocks in `<div class="entry-group">` (via `section.grouped_blocks`), declare CSS Paged Media break rules (`h2`, `.entry-group`, `.entry-heading`, `li`), and benefit from deterministic in-memory pagination enforcement during PyMuPDF rendering so entries never split across pages, section headings are never orphaned, and oversized (>1-page) entries break cleanly between bullets without repeating headings.

---

## Templates Collection & Adding Custom Templates

### Generic Starter Templates

| Template | Type | Style Summary |
| --- | --- | --- |
| `classic` | `cv` | Traditional centered single-column serif layout (`Georgia`, `10pt`, `15mm` margins). |
| `modern` | `cv` | Contemporary left-aligned sans-serif layout with accent rules (`DejaVu Sans`, `#1f4e79`). |
| `compact` | `cv` | High-density single-column CV (`9pt`, `1.2` line height, `11mm` margins, 1-page target). |
| `letter` | `letter` | Formal cover letter layout with sender header, structured metadata block, salutation, body, and closing. |

### Zero-Code Template Extension Contract

Adding a new template requires **zero Python code changes**:

1. Create a directory `templates/<my_template>/` (or pass `--templates-dir /path/to/custom_templates`).
2. Add `template.html` (Jinja2 template using `document`, `config`, `spacing`, `css_page_size`, `css_font_family`, `font_face_css`, and `print_furniture`). Use CSS 2.1 layout rules (such as HTML `<table>` for single-line two-column entry headings and `<div class="entry-group">` via `section.grouped_blocks`) for crisp rendering and entry-boundary pagination in both browsers and PyMuPDF `Story`.
3. Optionally add `defaults.yaml` with any configuration defaults for that template.
4. Run `cv2pdf --list-templates` to confirm automatic discovery, then render with `--template <my_template>`.

Custom directories passed via `--templates-dir` are searched first, allowing custom templates to add new names or override built-in templates without modifying package code.

---

## CLI Usage & Worked Examples

### List Discovered Templates

```bash
cv2pdf --list-templates
```

### Validate Without Writing Files (`--check`)

```bash
cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml --check
# Valid. Template: modern. Sections: Selected Achievements, Core Stack, Experience, Education. No files written.
```

### Render Offline PDF + Intermediate HTML (Default)

```bash
# Standard CV conversion (always writes intermediate .html alongside .pdf and reports page count)
cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml
# Wrote out/alex-morgan-cv.html
# Wrote out/alex-morgan-cv.pdf (1 page)

# Switch template, filter sections, and reorder
cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml \
  --template compact \
  --exclude Education \
  --section-order "Selected Achievements,Experience,Core Stack" \
  --out out/alex-morgan-compact.pdf

# Render cover letter (1 page)
cv2pdf examples/alex-morgan-letter.md --template letter --out out/alex-morgan-letter.pdf
# Wrote out/alex-morgan-letter.html
# Wrote out/alex-morgan-letter.pdf (1 page)

# Long content exceeding page_count_target emits a non-blocking warning (exit code 0, zero truncation)
cv2pdf long-cv.md --config examples/variant.yaml --page-target 2
# Wrote out/long-cv.html
# Wrote out/long-cv.pdf (3 pages)
# Warning: page count 3 exceeds target 2. Full content rendered.
```

### Render Intermediate HTML Only (`--html-only`)

```bash
# Standard CV HTML-only preview
cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml --html-only
# Wrote out/alex-morgan-cv.html

# Override print furniture and styling on the fly
cv2pdf examples/alex-morgan-hybrid-cv.md --html-only \
  --accent-color "#0b5345" --margins 12mm \
  --header "Alex Morgan — Data Engineering" --footer page-numbers \
  --out out/alex-morgan-custom.html
```

### Batch Conversion (Folders, Wildcards & Output Folder Routing)

`cv2pdf` accepts single files, multiple explicit files, shell-expanded or quoted wildcard patterns (`*.md`, `**/*.md`), entire folders, or mixed combinations:

```bash
# Convert every non-hidden .md file in a folder (writes .html + .pdf alongside each .md in applications/)
cv2pdf applications/

# Quoted single-level and recursive wildcards (or shell-expanded wildcards)
cv2pdf "applications/*.md"
cv2pdf "docs/**/*.md"
cv2pdf applications/*.md

# Route all batch outputs into one destination folder (created automatically if missing)
cv2pdf applications/ --out exported/
cv2pdf applications/ --out exported
cv2pdf applications/ --out-dir exported

# Route even a single file into a folder
cv2pdf examples/alex-morgan-cv.md --out exported/
cv2pdf examples/alex-morgan-cv.md --out-dir exported

# Batch validation (--check) and HTML-only batch preview (--html-only)
cv2pdf applications/ --check
cv2pdf applications/ --html-only --out exported/
```

**Batch Routing, Safety & Shared `--config` Rules:**
- **Default source-folder routing:** In batch mode (directories, wildcards, or 2+ files) with no `--out` / `--out-dir`, each document writes `<input.parent>/<input.stem>.{html,pdf}` into its own source folder—overriding any single-file `output:` key in frontmatter or a shared `--config` so documents never collide.
- **Folder-only `--out` in batch mode:** Passing an explicit file path such as `--out combined.pdf` in batch mode fails immediately with exit code `2` and zero files written; `--out` and `--out-dir` are mutually exclusive.
- **Continue-on-error & collision protection:** Each document runs in isolation—one invalid Markdown file never aborts valid siblings. If two batch inputs resolve to the same output path (e.g. `dir1/cv.md` and `dir2/cv.md` into `--out exported/`), the first file succeeds untouched and the colliding file fails cleanly with exit code `2`.
- **Tip — Mixing CVs and Cover Letters with a Shared `--config`:** Because `--config` overrides document YAML frontmatter in the 5-layer cascade, omit `template:` from a shared `--config` file when batch-converting mixed document types (for example, CVs declaring `template: modern` alongside cover letters declaring `template: letter`). Each document then keeps its own frontmatter `template:` while sharing typography, margins, accent colour, and print furniture.

### Changing Fonts via CLI

Override the template's default typeface for any run using `--font` (takes highest precedence over template defaults, frontmatter, and `--config`):

```bash
# Switch to an installed system font
cv2pdf examples/alex-morgan-cv.md --font "DejaVu Serif"
cv2pdf examples/alex-morgan-cv.md --font "DejaVu Sans"

# Use a CSS font fallback stack
cv2pdf examples/alex-morgan-cv.md --template modern \
  --font "Georgia, 'DejaVu Serif', serif"

# Embed a local .ttf or .otf font file completely offline
cv2pdf examples/alex-morgan-cv.md \
  --font ./fonts/CustomFont.ttf \
  --out out/custom-font.pdf

# Pair --font with --font-size and --line-height to tune typography & density
cv2pdf examples/alex-morgan-cv.md --template classic \
  --font "DejaVu Sans" --font-size 9.5pt --line-height 1.25
```

To see installed system font families available on Linux:

```bash
fc-list : family | sort -u
```

### Exit Codes

| Exit Code | Meaning |
| --- | --- |
| `0` | Success (`--check` valid, `--html-only` wrote HTML, PDF + HTML written including non-blocking page-target or pagination warnings, batch run with 0 failures, or `--list-templates`). |
| `2` | Validation or input error (malformed Markdown, invalid config, degenerate margins exceeding page size, empty directory or unmatched glob, invalid `--out`/`--out-dir` combination, batch output-path collision, missing input/config/template/font, `--tui` unavailable in MVP 3). Prints plain-language `file:line: message` to `stderr`; **zero files written** for failing inputs (in batch mode, valid siblings still render). |
| `3` | Rendering error (template error, PDF engine failure, unavailable optional `pdf_backend`, or output write error). Prints diagnostic to `stderr`; **zero partial files written** for failing inputs. In batch runs containing both exit-`2` and exit-`3` failures, aggregate exit code `3` takes precedence. |
