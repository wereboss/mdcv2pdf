# `mdcv2pdf` (`cv2pdf`)

Offline Markdown CV and cover letter converter that transforms pure, structured Markdown into clean, printable HTML (and, in Stage 2, deterministic PDF) through configurable Jinja2 HTML templates.

---

## Project Overview & Philosophy

- **Single Source of Truth:** Your Markdown file owns 100% of your content. You never edit HTML to update dates, bullets, or wording.
- **Separation of Concerns:** Templates (`templates/<name>/`) govern visual layout; configuration files and CLI flags govern styling, section filtering, ordering, and print furniture.
- **100% Offline & Pinned:** Runs completely offline with pinned Python dependencies (`Jinja2`, `MarkupSafe`, `PyYAML`). No network calls, no remote fonts, no telemetry, and no OS/system library requirements.
- **Exact Text Fidelity & Zero Introduced Characters:**
  - Zero smart typography conversions (`--`, `---`, straight quotes `'..."`, and `...` are never rewritten).
  - Automatic hyphenation is disabled in every stylesheet (`hyphens: none; -webkit-hyphens: none; -moz-hyphens: none;`).
  - Templates never inject literal dashes, pipes, or decorative text punctuation between author fields in HTML `<body>`; visual separation relies purely on CSS layout, spacing, typography, and borders.
- **Progressive Delivery (Current Baseline: MVP 1 — Stage 1: HTML First):**
  - **Stage 1 (MVP 1, current):** Full Markdown parser, strict `file:line` validator, 5-layer configuration cascade, section filtering & reordering, print furniture `@page` CSS margin boxes, Jinja2 HTML rendering, template collection, and `cv2pdf` CLI (`--check`, `--html-only`, `--list-templates`).
  - **Stage 2 (Planned):** Offline PyMuPDF (`fitz.Story`) deterministic PDF rendering and page-count target warnings.
  - **Stage 3 (Planned):** Optional WeasyPrint fallback backend (declared per template) and CLI multi-file batch mode (`--out-dir`).
  - **Stage 4 (Planned):** Interactive Textual TUI (`cv2pdf --tui`) with batch queue and cross-platform packaging.

---

## Installation & Setup

Requires **Python 3.10+**.

```bash
# 1. Create and activate a virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate

# 2. Install pinned offline dependencies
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
                    └─► renderer.py  # Jinja2 (autoescape=True) + @page print furniture CSS
                          └─► Standalone deterministic HTML (Stage 1)
```

### Core Modules (`src/mdcv2pdf/`)

| Module | Responsibility |
| --- | --- |
| `models.py` | Immutable typed dataclasses: `Document`, `Header`, `Section`, `Entry`, `BulletList`, `BulletItem`, `Paragraph`, `MetadataBlock`, `MetadataItem`. |
| `inline.py` | Single-pass inline Markdown tokenizer (`code`, `links`, `***bold italic***`, `**bold**`, `*italic*`) with exact text fidelity and unclosed-marker validation. |
| `parser.py` | UTF-8 file loader, optional YAML frontmatter parser with 1-indexed physical line tracking, header parser, hybrid Form 1/Form 2 entry parser, bullet continuation parser, and `## Metadata` parser. |
| `templates.py` | Zero-code discovery of `templates/<name>/` and optional `--templates-dir` overrides. |
| `config.py` | Two-phase 5-layer configuration merge, schema validation, local `.ttf`/`.otf` `@font-face` support, and case-insensitive section filtering/ordering. |
| `validator.py` | Semantic & template-aware validation (e.g., letter `## Body` requirement, non-empty filtered section set). |
| `renderer.py` | Jinja2 `Environment(autoescape=True)` renderer and CSS-escaped `@page` print furniture builder. |
| `pipeline.py` | Shared orchestration (`check_document`, `render_document_html`) used by CLI and future TUI, ensuring atomic-safe writes (zero files written on any error). |
| `errors.py` | Structured located errors: `ValidationError` (exit `2`) and `RenderError` (exit `3`). |
| `cli.py` | `argparse` CLI entry point (`cv2pdf`). |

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

Supported inline syntax inside bullets and prose paragraphs:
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

### Print Furniture (`@page` CSS Margin Boxes)

Print headers and footers live exclusively inside `@page` `@top-center` / `@bottom-center` CSS margin boxes inside `<style>` — never injected into HTML `<body>`:
- `footer: name-and-page-numbers` → `"<Name> — page " counter(page) " of " counter(pages)`
- `footer: page-numbers` → `"page " counter(page) " of " counter(pages)`
- `footer: none` → `@bottom-center` omitted
- `header: "<text>"` → `"<text>"` in `@top-center`
- `header: none` → `@top-center` omitted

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
2. Add `template.html` (Jinja2 template using `document`, `config`, `spacing`, `css_page_size`, `css_font_family`, `font_face_css`, and `print_furniture`).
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

### Render Intermediate HTML (`--html-only`)

```bash
# Standard CV with variant config
cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml --html-only
# Wrote out/alex-morgan-cv.html

# Switch template, filter sections, and reorder
cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml \
  --template compact \
  --exclude Education \
  --section-order "Selected Achievements,Experience,Core Stack" \
  --html-only --out out/alex-morgan-compact.html

# Render cover letter
cv2pdf examples/alex-morgan-letter.md --template letter \
  --html-only --out out/alex-morgan-letter.html

# Override print furniture and styling on the fly
cv2pdf examples/alex-morgan-hybrid-cv.md --html-only \
  --accent-color "#0b5345" --margins 12mm \
  --header "Alex Morgan — Data Engineering" --footer page-numbers \
  --out out/alex-morgan-custom.html
```

### Exit Codes

| Exit Code | Meaning |
| --- | --- |
| `0` | Success (`--check` valid, `--html-only` wrote HTML, or `--list-templates`). |
| `2` | Validation or input error (malformed Markdown, invalid config, missing input/config/template/font, `--tui` unavailable in Stage 1). Prints plain-language `file:line: message` to `stderr`; **zero files written**. |
| `3` | Rendering error (template error, output write error, or PDF render requested without `--html-only`/`--check` in Stage 1). Prints diagnostic to `stderr`; **zero partial files written**. |
