# Requirement Directive: Markdown CV to PDF Converter (`mdcv2pdf` / `cv2pdf`)

## 1. Purpose

A simple, generic, offline utility that converts a Markdown CV (or cover letter) into a polished, printable PDF through configurable HTML templates.

- **Single source of truth:** The Markdown file owns all content.
- **Separation of concerns:** Templates govern layout; configuration governs variant choices and styling.
- **Strict genericity:** Nothing in the utility—code, templates, configuration defaults, documentation, or test fixtures—is specific to any person, employer, or application.

---

## 2. Inputs

### 2.1 Markdown Source (CV or Cover Letter)

A documented, minimal, pure-Markdown convention that any person's CV or cover letter can follow without custom extensions or code changes.

#### CV Convention

```markdown
# Full Name
Optional Headline or Role Summary

email@example.com  |  +1 555 0100  |  City, Country  |  example.com

## Summary
Optional concise overview paragraph written exactly as intended.

## Experience

### Role Title | Organisation Name | 2022 to Present
- Accomplishment written exactly as intended.
- Second bullet with **bold** or *italic* inline emphasis.

### Earlier Role | Previous Organisation | 2019 to 2022 | City
- Optional 4th field (Location) supported when present.

## Projects

### Open Source Utility | 2024
- Optional 2-part entry (Title | Dates) supported when no organisation applies.

## Skills
- **Languages:** Python, SQL, Bash
- **Systems:** Linux, Containers, Git

## Education

### Degree Title | Institution Name | 2015 to 2019
- Optional honours or thesis line.
```

**CV Structural Rules:**
1. **Header block (required):** Must begin with a single `# Full Name` (H1).
   - An optional plain paragraph line immediately beneath H1 is parsed as the `headline`.
   - Subsequent non-heading line(s) before the first `##` heading are parsed as `contact` line(s), preserved verbatim (no separator characters injected or altered).
2. **Sections (at least one required):** Defined by `## Section Title` (H2). Any section name is accepted generically (e.g., `Experience`, `Education`, `Skills`, `Publications`, `Patents`, `Certifications`, `Volunteer Work`).
3. **Section contents:** Each section may contain any combination of:
   - **Structured entries** introduced by `### ...` (H3), with pipe-delimited fields:
     - 3 fields: `### Title | Organisation | Dates`
     - 4 fields: `### Title | Organisation | Dates | Location`
     - 2 fields: `### Title | Dates`
     - Followed by optional summary paragraph(s) and/or `- ` bullet points.
   - **Bullet lists** (`- ` or `* ` items, supporting inline `**bold**`, `*italic*`, `` `code` ``, and `[label](url)` links without altering text).
   - **Prose paragraphs** (plain text blocks).
4. **Validation errors:** Malformed Markdown breaks validation with an explicit `file:line: message` error and writes no output. Examples:
   - Missing `# Name` H1 or multiple H1 headings.
   - Empty heading (`#`, `##`, `###` with no text).
   - Missing sections (no `##` headings at all).
   - Unexpected heading depth (e.g., `####` or skipping from `#` directly to `###` before any `##`).
   - Malformed entry header (e.g., empty pipe segment like `### Role | | 2022`, fewer than 2 fields, or more than 4 fields).
   - Unclosed inline formatting markers where detectable or invalid UTF-8 / unreadable file.

#### Cover Letter Convention (Same Pipeline, `letter` Template)

```markdown
# Sender Name
Optional Headline

sender@example.com  |  +1 555 0100  |  City, Country

## Metadata
Date: 15 January 2026
Recipient: Hiring Manager
Organisation: Example Organisation
Subject: Application for Role Title

## Salutation
Dear Hiring Manager,

## Body
Opening paragraph written exactly as intended.

Second paragraph addressing role alignment.

## Closing
Sincerely,
Sender Name
```

**Letter Structural Rules:**
- Uses the exact same `# Name`, optional headline, contact line, and `## Section` parser.
- `## Metadata` lines formatted as `Key: Value` populate structured letter metadata (`Date`, `Recipient`, `Organisation`, `Address`, `Subject`, etc. — extensible to arbitrary keys).
- `## Salutation`, `## Body`, and `## Closing` are parsed as structured sections rendered by the `letter` template.
- If a document rendered with the `letter` template lacks `## Body`, validation reports a clear `file:line` error.

---

### 2.2 Configuration File (YAML or JSON)

One configuration file per output variant (`.yaml`, `.yml`, or `.json`). All keys are optional and participate in the configuration cascade.

```yaml
template: modern
page_size: A4                # A4, Letter, or custom "210mm x 297mm"
margins:
  top: 15mm
  right: 15mm
  bottom: 15mm
  left: 15mm                 # Also accepts shorthand scalar e.g. "15mm"
font: DejaVu Sans            # Installed/system font name or local .ttf/.otf path
font_size: 10pt
line_height: 1.35
spacing: normal              # compact | normal | relaxed (or explicit pt/mm value)
accent_color: "#1f4e79"
section_order:
  - Summary
  - Experience
  - Skills
  - Education
include_sections: []         # Optional allow-list (empty = all sections)
exclude_sections: []         # Optional omit-list
page_count_target: 2         # Integer; warns (non-blocking) if exceeded
output: out/cv-modern.pdf    # Intermediate HTML written alongside as out/cv-modern.html
```

---

### 2.3 HTML Templates Collection

Templates live in `templates/<template_name>/` (with optional custom directory override via `--templates-dir`). Each template folder contains:
- `template.html` — Jinja2 HTML template with embedded `@page` and print CSS driven exclusively by configuration styling variables.
- `defaults.yaml` — Template-specific default configuration values (margins, font, font size, spacing, accent color, document type hint).

**Extensibility:** Dropping a new folder into `templates/` requires **zero code changes**; it is immediately discovered by both CLI and TUI.

**Starter Template Collection (4 built-in templates):**
1. `classic` — Clean, traditional single-column CV layout.
2. `modern` — Contemporary single-column CV layout with accent rules and clear typographic hierarchy.
3. `compact` — Space-efficient CV layout tuned for fitting dense content into fewer pages.
4. `letter` — Formal cover letter layout using the same configuration styling variables.

---

## 3. Core Behaviour & Technical Design

1. **Structured Parsing (No String Substitution):** Parse Markdown into typed Python `dataclass` models (`Document`, `Header`, `Section`, `Entry`, `BulletItem`, `Paragraph`, `MetadataItem`).
2. **Configuration Cascade (Lowest → Highest Priority):**
   1. Built-in application defaults
   2. Selected template defaults (`templates/<name>/defaults.yaml`)
   3. Variant configuration file (`--config variant.yaml` / `.json`)
   4. Explicit CLI flags or TUI session overrides
3. **Section Control:**
   - `include_sections` and `exclude_sections` cleanly filter sections (case-insensitive matching against section headings).
   - Omitted sections produce no orphan headings, dividers, or leftover whitespace.
   - `section_order` reorders sections deterministically; any included sections not listed in `section_order` follow in their original document order.
4. **Template Rendering & Intermediate HTML:**
   - Render the selected Jinja2 template with the structured model and resolved configuration.
   - Always write the intermediate `.html` file alongside the PDF output (e.g., `out/cv.pdf` → `out/cv.html`) for inspection, or only `.html` when `--html-only` is set.
5. **Offline PDF Engine (`PyMuPDF` / `fitz.Story`):**
   - Renders HTML + embedded CSS directly to PDF via a single pinned Python wheel (`PyMuPDF`), requiring **zero OS/apt system libraries** and **zero network access**.
   - Used both to generate the PDF and to inspect the exact rendered page count.
6. **Exact Text Fidelity & Zero Introduced Characters:**
   - Disable all smart typography conversions (no `--` → `–`, no `---` → `—`, no straight-to-curly quotes, no `...` → `…`).
   - Disable automatic hyphenation across line breaks in all template stylesheets (`hyphens: none`, `-webkit-hyphens: none`, no soft hyphens inserted).
   - Templates must **not** inject literal dashes, hyphens, pipes, or decorative text punctuation between author fields; visual separation uses CSS layout, alignment, spacing, and borders.
7. **Deterministic Output:**
   - Identical inputs produce identical layout (identical page count, element placement, and text extraction) on every run.
   - Normalize/pin PDF metadata timestamps and document IDs so repeated runs are byte-stable as well as layout-identical.
8. **Page Count Reporting & Target Warning:**
   - Always print the rendered page count upon PDF generation.
   - When `page_count > page_count_target`, emit a clear non-blocking warning (exit code remains `0`, full content is preserved with zero silent truncation).
9. **Fully Offline & Pinned:**
   - Python-only runtime with pinned dependencies in `requirements.txt`.
   - No network calls at runtime, no telemetry, no external services, no remote web fonts.

---

## 4. Interface: CLI & Textual TUI

Both CLI and TUI invoke the **exact same core pipeline** (parser, validator, config resolver, renderer).

### 4.1 Command-Line Interface (`cv2pdf`)

**Primary command:**
```bash
cv2pdf cv.md --config variant.yaml
```

**Required Flags:**
- `--config PATH` — Variant configuration file (YAML or JSON).
- `--template NAME` — Override the template name from the collection.
- `--out PATH` — Set output PDF path (or HTML path when `--html-only` is used).
- `--html-only` — Write intermediate HTML without generating a PDF.
- `--check` — Validate Markdown, configuration, and template without writing any files; report validity, resolved template, and active ordered sections.

**Additional Override & Utility Flags:**
- `--tui` — Launch the interactive Textual TUI (also launched when `cv2pdf` is invoked with no arguments).
- `--templates-dir PATH` — Specify an additional or custom templates directory.
- `--page-size VALUE` — Override page size (e.g., `A4`, `Letter`).
- `--margins VALUE` — Override margins (e.g., `15mm`).
- `--font VALUE` — Override font family or local font file path.
- `--font-size VALUE` — Override base font size (e.g., `10pt`).
- `--spacing VALUE` — Override spacing preset (`compact`, `normal`, `relaxed`).
- `--accent-color HEX` — Override accent hex colour (e.g., `#1f4e79`).
- `--section-order LIST` — Comma-separated section order override.
- `--include LIST` — Comma-separated sections to include.
- `--exclude LIST` — Comma-separated sections to omit.
- `--page-target INT` — Override target page count for warning threshold.
- `--list-templates` — List discovered templates and exit.

### 4.2 Interactive Terminal UI (`Textual`)

- Launched via `cv2pdf --tui` (or running `cv2pdf` with no arguments), optionally pre-populated with any passed CLI arguments (e.g., `cv2pdf cv.md --config variant.yaml --tui`).
- **Capabilities:**
  - Select Markdown input file and optional YAML/JSON config file.
  - Pick from discovered templates (showing template defaults).
  - Toggle section inclusion/exclusion and reorder sections interactively.
  - Adjust styling overrides (page size, margins, font, font size, spacing, accent color, page count target) and output path.
  - Trigger **Check / Validate** with inline plain-language `file:line` diagnostics and active section preview.
  - Trigger **Render HTML Only** or **Render PDF** with live output paths, page count, and page-target warnings.
- **Boundary:** Strictly a build & configuration workspace—**not** a Markdown or graphical text editor.

### 4.3 Exit Codes & Error Reporting

| Exit Code | Meaning |
| --- | --- |
| `0` | Success (including `--check` valid, `--html-only`, and non-blocking page-target warnings) |
| `2` | Validation or input error (malformed Markdown, invalid config, missing input/config/template file) — **no output files written** |
| `3` | Rendering error (template render exception, PDF engine failure, output write failure) |

Every error message names the **file**, **line number** (where applicable), and **problem** in plain language.

---

## 5. Required Scenarios

1. **Standard conversion:** Valid Markdown CV + config produce a PDF (and intermediate HTML) in the selected template, reporting page count.
2. **Template switch:** Same Markdown + config with a different `--template` produce identical content in the new layout—no content lost, duplicated, or unintentionally reordered.
3. **Section control:** Omitting a section removes it cleanly with no orphan heading or excess whitespace; reordering sections changes their order in output.
4. **Styling change:** Changing font, accent colour, spacing, or margins in config or CLI changes output accordingly with zero template edits.
5. **Cover letter:** A Markdown letter renders through the exact same pipeline using the `letter` template.
6. **Long content:** Content exceeding `page_count_target` still renders completely with a non-blocking warning and zero silent truncation.
7. **Malformed Markdown:** Input violating the convention fails validation with a located (`file:line`) error, exit code `2`, and writes no HTML/PDF.
8. **Missing template or configuration:** Fails with exit code `2`, a clear plain-language message naming what is missing, and writes no partial output.
9. **Validation only (`--check`):** Reports validity, resolved template, and resolved section list without creating or modifying any files.
10. **Unfamiliar content:** A CV for an unseen person, profession, or section set renders cleanly with zero code changes provided it follows the convention.
11. **TUI parity:** Configuring and triggering check/render from the Textual TUI produces the exact same validation results and output artifacts as equivalent CLI parameters.

---

## 6. Acceptance Criteria

- All 11 scenarios above pass automated `pytest` verification.
- Rendered HTML and PDF text contain **no hyphenated line breaks** and **no utility-introduced characters**.
- Repeated runs on identical inputs produce identical layout and deterministic PDF output.
- Adding a new template folder under `templates/` works immediately with no code changes.
- Zero person-specific, employer-specific, or application-specific logic, names, or content exist anywhere in the repository.
- Runs 100% offline with pinned Python dependencies.

---

## 7. Out of Scope

- No graphical or in-app Markdown text editor.
- No cloud service, remote fonts, network calls at runtime, or telemetry.
- No content rewriting, summarising, grammar-checking, or AI generation. The utility formats; it does not write.

---

## 8. Repository, Documentation & Delivery Plan

- **Repository:** Local Git repo synced to **private** GitHub repository `wereboss/mdcv2pdf` (`main` branch, semantic version tags, GitHub Releases per verified MVP via local `GITHUB_TOKEN` / GitHub REST API; credentials never written into `.git/config` or tracked files).
- **Version control hygiene:** Retain all project documentation (including this directive, `spec.md`, `README.md`, `FAQ.md`, `RELEASE_NOTES.md`, and generic samples) in Git; strictly `.gitignore` secrets (`.env*`, `*.env`), agent/runtime directories (`.gemini/`, `global_agents/`, `.agents/`, `.agent/`, `.agy/`), caches, virtualenvs, and local temp artifacts.
- **Agent Delivery Workflow (Analyst → Coder → Tester):**
  - **MVP 1 (`v0.1.0`):** Structured Markdown CV & Letter parser, strict `file:line` validator, 4-layer config cascade, template discovery, `cv2pdf --check` CLI, unit test suite, repo initialization & release.
  - **MVP 2 (`v0.2.0`):** Jinja2 renderer, 4 starter templates (`classic`, `modern`, `compact`, `letter`), `PyMuPDF` (`fitz.Story`) deterministic offline PDF renderer, intermediate `.html`, page-count reporting & warnings, full CLI flags, end-to-end tests for Scenarios 1–10.
  - **MVP 3 (`v0.3.0`):** Textual TUI (`cv2pdf --tui` / no-arg launch), TUI automated pilot tests (Scenario 11), cross-platform distribution packaging (`dist/`, launchers, wheel/sdist/zip), full docs & final release.

---

## 9. Worked Examples

Generic examples only. No real person, employer or application appears in
any example, sample, template or test fixture.

### Example A: Standard conversion, modern template

Input `cv.md`:

```markdown
# Alex Morgan
Data Engineer

alex@example.com | +65 9000 0000 | Singapore

## Selected Achievements
- Migrated regulatory reporting tables to a lakehouse platform in two
  months against an eight-month estimate, an 88% expense saving.
- Established automated monitoring across bronze, silver and gold
  layers, with proactive action for time-critical pipelines.

## Core Stack
PySpark, SQL, medallion modelling, Databricks, Unity Catalog, Git, CI/CD

## Experience
### Data Engineering Lead | Example Bank | 2025 to Present
- Lead engineers and analysts delivering regulated data pipelines.
- Mentor young engineers through small, measured improvements.

### Product Owner | Example Bank | 2021 to 2025
- Led cross-functional product teams across several markets.

## Education
### Postgraduate Diploma in Data Science | Example Institute | 2020
### Bachelor of Engineering | Example University | 2003
```

Configuration `variant.yaml`:

```yaml
template: modern
page_size: A4
margins: 12.7mm
font_size: 10pt
line_height: 1.25
accent_color: "#1f4e79"
page_count_target: 2
output: out/alex-morgan-cv.pdf
```

Command and expected result:

```bash
cv2pdf cv.md --config variant.yaml
# Wrote out/alex-morgan-cv.html
# Wrote out/alex-morgan-cv.pdf (2 pages)
```

### Example B: Template switch and section control

Same Markdown, compact template, education omitted, achievements first:

```bash
cv2pdf cv.md --config variant.yaml --template compact \
  --exclude Education \
  --section-order "Selected Achievements,Experience,Core Stack"
```

Expected: identical remaining content, compact layout, no orphan
Education heading, no excess whitespace where the section was removed.

### Example C: Cover letter through the same pipeline

Input `letter.md`:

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
I am applying for the Senior Data Engineer role. My work centres on
reliable, well-governed data, with monitoring, testing and lineage
maintained to banking standards.

I intend to relocate, and I would welcome a discussion.

## Closing
Yours faithfully,
Alex Morgan
```

```bash
cv2pdf letter.md --template letter --out out/alex-morgan-letter.pdf
# Wrote out/alex-morgan-letter.html
# Wrote out/alex-morgan-letter.pdf (1 page)
```

### Example D: Validation only, and a malformed input

```bash
cv2pdf cv.md --config variant.yaml --check
# Valid. Template: modern. Sections: Selected Achievements, Core Stack,
# Experience, Education. No files written.
```

Malformed entry header:

```markdown
### Data Engineering Lead | | 2025 to Present
```

```bash
cv2pdf cv.md --config variant.yaml
# cv.md:14: entry header has an empty organisation field
# Exit code 2. No HTML or PDF written.
```

### Example E: Long content warning

```bash
cv2pdf long-cv.md --config variant.yaml --page-target 2
# Wrote out/long-cv.pdf (3 pages)
# Warning: page count 3 exceeds target 2. Full content rendered.
# Exit code 0.
```

---

## 10. Agreed Amendments, 13 December 2026

### 10.1 TUI retained, with batch conversion

The CLI remains the quick path for a single document. The Textual TUI is
retained because it helps convert multiple related Markdown files, for
example a CV and its cover letter, or several application variants, in
one sitting.

TUI batch behaviour:

- Select several Markdown files at once, each with its own optional
  configuration, or one shared configuration applied to all.
- A queue shows each document, its template, output path and status.
- Check all, render all, or render selected. One failure does not stop
  the rest; failures are reported per document with file and line.
- A summary at the end: documents rendered, page counts, warnings,
  failures. Identical results to equivalent CLI invocations.

CLI parity for batch work:

```bash
cv2pdf cv.md letter.md --config variant.yaml --out-dir out/
```

### 10.2 Hybrid Markdown convention, with metadata

Two entry-header forms are accepted, and may be mixed in one document.
Both parse into the same structured Entry model, so templates never
care which form the author used.

Form 1, pipe-delimited heading:

```markdown
### Data Engineering Lead | Example Bank | 2025 to Present
```

Form 2, bold entry line, as in existing working CVs:

```markdown
**Example Bank, Singapore — Data Engineering Lead (SVP)** — Apr 2025 – Present
```

Parsing rules for Form 2: the bold span holds organisation and title,
separated by an em dash or hyphen where present; text after the bold
span holds dates and optional location. Where separation is ambiguous,
the whole bold span is preserved verbatim as the entry title and no
characters are introduced, removed or rearranged. Exact text fidelity
governs: parsing structures the document, it never rewrites it.

Optional YAML frontmatter carries document metadata, so a Markdown file
can describe its own conversion:

```markdown
---
template: modern
page_count_target: 2
accent_color: "#1f4e79"
output: out/alex-morgan-cv.pdf
subject: Application for Senior Data Engineer
recipient: Hiring Manager
organisation: Example Bank
date: 13 December 2026
---
# Alex Morgan
```

Frontmatter rules:

- Recognised keys mirror configuration keys, plus letter metadata keys
  such as subject, recipient, organisation and date.
- Unknown keys are preserved in the model and available to templates,
  never an error.
- Precedence, lowest to highest: built-in defaults, template defaults,
  frontmatter, configuration file, CLI flags or TUI overrides. The
  command line always wins, so a file's own preferences can be
  overridden for one run without editing it.
- Frontmatter is metadata, not content. It never appears in output
  unless a template explicitly renders a metadata field, as the letter
  template does for date, recipient and subject.
- Malformed frontmatter fails validation with a located error, exit
  code 2, no output written.

### 10.3 Progressive rendering approach

Render in stages, each stage verified before the next is relied upon.

1. **Stage 1, HTML first.** Parser, validator, configuration cascade
   and Jinja2 templates produce intermediate HTML. This stage is
   complete and useful on its own: `--html-only` and `--check` work,
   templates can be inspected in a browser, and every scenario except
   PDF output is testable.
2. **Stage 2, PyMuPDF PDF.** The same HTML renders to PDF through
   PyMuPDF `fitz.Story`, one pinned wheel, no system libraries, fully
   offline. Acceptance is empirical: the worked examples in section 9
   must render with correct layout, page counts and text extraction.
3. **Stage 3, fallback only if evidence demands it.** If PyMuPDF CSS
   support proves insufficient for a template, that template declares
   its requirement in `defaults.yaml`, and the utility either renders
   it through an optional WeasyPrint backend, installed separately, or
   reports clearly that the template needs the optional backend. The
   core utility never depends on system libraries, and no template
   fails silently or renders degraded without a message.
4. **Stage 4, TUI and batch.** The Textual TUI, including multi-file
   batch conversion, builds on the proven CLI pipeline. TUI parity is
   tested against CLI results for the same inputs.

Each stage ships only when its scenarios pass automated tests. A later
stage never destabilises an earlier one: HTML output, validation and
exit codes remain identical throughout.

---

## 11. Personal Template and Print Furniture

### 11.1 The `srinath` template

Alongside the four generic starter templates, a personal template named
`srinath` reproduces the layout of the CVs already in use, so production
output continues unchanged while other templates are tested:

- Centred name at 20pt, centred contact line, centred italic headline.
- Section headings at 11pt with a full-width rule beneath.
- Body Arial 10pt, line height 1.25, A4, margins 12.7mm.
- Bold entry lines, compact bullets, no hyphenation.
- Two-page target for a CV, one page for its cover letter.

The template is supplied as `templates/srinath/template.html` with
`templates/srinath/defaults.yaml`, discovered like any other template
folder with no code change. It is a personal layout kept in the local
collection. The genericity rule governs the utility, its code and its
shipped examples; a user's own template folder is their configuration,
exactly as a configuration file is.

Acceptance test: rendering the current CV Markdown through `srinath`
produces the same two-page layout as the PDFs already submitted, and
the cover letter the same one page, with only the footer added.

### 11.2 Header, footer and page numbers

Every template, generic and personal, supports print furniture through
CSS paged-media margin boxes:

- `@page` rules carry page size and margins from configuration.
- Footer, default on: document name, page number and total pages,
  centred, 8pt, muted colour, in the bottom margin box. Example:
  `Alex Morgan — page 1 of 2`.
- Header, default off: optional running title in the top margin box,
  enabled and worded by configuration, for example
  `header: "Alex Morgan — Senior Data Engineer"`.
- Configuration keys: `footer: name-and-page-numbers | page-numbers | none`,
  `header: "<text>" | none`. Frontmatter may set them per document;
  CLI flags `--footer` and `--header` override for one run.
- Furniture lives in the margins. It never displaces body content,
  never appears in the intermediate HTML body, and is identical on
  every run.
- Where the PDF engine cannot render margin boxes, the utility reports
  that clearly rather than silently omitting page numbers, and the
  progressive approach in section 10.3 governs the fallback.
