# Release Notes — `mdcv2pdf` (`cv2pdf`)

## v0.3.0 — MVP 3 (Quick Batch Handling: Wildcards, Folders & Folder Output Routing)

**Release Date:** 2026-12-24  
**Tag:** `v0.3.0`  
**Verification:** 312 automated `pytest` tests passing (zero failures, zero skipped)

### Highlights & New Capabilities
- **Flexible Batch Input Resolution (`resolve_input_paths`, `ResolvedInputs` in `src/mdcv2pdf/pipeline.py`):**
  - `cv2pdf` now accepts 1 or more positional `INPUT` arguments: single `.md` files, multiple explicit files, shell-expanded or quoted single-level (`"applications/*.md"`) and recursive (`"docs/**/*.md"`) wildcards, directory paths (`applications/`, `dir1/ dir2/`), and mixed combinations (`applications/ extra.md`).
  - Non-recursive directory scanning picks up non-hidden case-insensitive `.md` files sorted deterministically; literal directories and filenames containing glob metacharacters (`[`, `?`) are checked before glob expansion; identical resolved paths are deduplicated preserving first-seen order; empty directories and unmatched globs fail cleanly with exit code `2` and zero files written.
- **Intuitive Output Routing (`--out` & `--out-dir`):**
  - **Batch default source-folder routing:** When running in batch mode (directories, wildcards, or 2+ files) with no `--out` / `--out-dir`, every document writes `<input.parent>/<input.stem>.{html,pdf}` right beside its source `.md` file—overriding any single-file `output:` key in frontmatter or a shared `--config` so batch outputs never collide.
  - **Folder routing (`--out <folder>` / `--out-dir <folder>`):** Both single-file and batch invocations can route outputs into a destination folder (auto-created on write). Batch mode rejects explicit file paths like `--out combined.pdf` with exit code `2` and zero files written; `--out` and `--out-dir` are mutually exclusive.
- **Shared Batch Engine (`BatchJob`, `BatchItemResult`, `BatchSummary`, `run_batch` in `src/mdcv2pdf/pipeline.py`):**
  - Supports `"check"`, `"html"`, and `"pdf"` modes with zero double-parsing, continue-on-error per-document isolation, post-write duplicate output-path collision protection (protecting earlier rendered files while failing only the colliding job), full `page_count_target` warning and PyMuPDF `pagination_warnings` surfacing & tallying, shared `--config` pre-validation in CLI batch mode, concise `Batch summary: ...` output, and aggregate exit codes (`0` / `2` / `3`).
  - Designed directly for Stage 4 Textual TUI batch queue parity while keeping 100% backward compatibility with all `v0.2.2` single-file CLI workflows and zero new runtime dependencies.

### Installing or Upgrading on Another Machine

#### Option 1 — One-Line Global CLI via `pipx` (Recommended)
```bash
# Fresh install or upgrade from the v0.3.0 release wheel
pipx install --force https://github.com/wereboss/mdcv2pdf/releases/download/v0.3.0/mdcv2pdf-0.3.0-py3-none-any.whl

# Or install/upgrade directly from the GitHub tag
pipx install --force git+https://github.com/wereboss/mdcv2pdf.git@v0.3.0
```

#### Option 2 — Standard Python Virtual Environment (`pip`)
```bash
python3 -m venv ~/.venvs/mdcv2pdf
source ~/.venvs/mdcv2pdf/bin/activate   # fish: source ~/.venvs/mdcv2pdf/bin/activate.fish
pip install --upgrade https://github.com/wereboss/mdcv2pdf/releases/download/v0.3.0/mdcv2pdf-0.3.0-py3-none-any.whl
cv2pdf --version
cv2pdf --list-templates
```

#### Option 3 — Portable ZIP Archive (`mdcv2pdf-0.3.0-portable.zip`)
- **Linux / macOS:** Unzip and run `./install.sh` (installs `.venv` and links `~/.local/bin/cv2pdf`), or run `./launch.sh --list-templates`.
- **Windows:** Unzip and run `.\launch.ps1 --list-templates` (PowerShell) or `launch.bat --list-templates` (Command Prompt).

### Quick Batch Examples
```bash
# Convert every .md file in a folder (outputs written into applications/)
cv2pdf applications/

# Route all outputs from a folder or wildcard into a single destination folder
cv2pdf applications/ --out exported/
cv2pdf "docs/**/*.md" --out-dir exported

# Validate a batch without writing files
cv2pdf applications/ --check
```

### Release Assets & SHA-256 Checksums (`v0.3.0`)

| File | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| `mdcv2pdf-0.3.0-portable.zip` | 72,087 | `7a434b6443b8b345ce7b3e5eff7a0d7eebd703e821abfa3b1aa876c918c9c6a9` |
| `mdcv2pdf-0.3.0-py3-none-any.whl` | 53,473 | `2849182d358895ed49b3acd8596666a317f1875ee4965d9b3b0f237e87753744` |
| `mdcv2pdf-0.3.0.tar.gz` | 61,262 | `94ef9544148e478b4fdadde3403f36d66956e6c405fc425f149950883e77840a` |

---

## v0.2.2 — Standalone Cross-Machine Installable Release

**Release Date:** 2026-12-23  
**Tag:** `v0.2.2`  
**Verification:** 266 automated `pytest` tests passing + isolated standalone wheel install test outside repository (zero failures)

### Highlights & Packaging Improvements
- **Self-Contained Wheel & Sdist (`setup.py`, `MANIFEST.in`):**
  - Built-in HTML templates (`templates/*/template.html` and `defaults.yaml`) are now bundled directly inside `mdcv2pdf-0.2.2-py3-none-any.whl` (`mdcv2pdf/templates/`) and `mdcv2pdf-0.2.2.tar.gz`, enabling one-command installation on any Linux, macOS, or Windows machine without cloning the repository.
- **Zero-Config Cross-Platform Installers & Launchers:**
  - Added `install.sh` (Linux/macOS `.venv` installer + `~/.local/bin/cv2pdf` symlink), `launch.sh` (Linux/macOS auto-venv launcher), `launch.bat` & `launch.ps1` (Windows auto-venv launchers), and reproducible `scripts/package_dist.py`.
- **100% Bulletproof PDF `/ID` Determinism (`src/mdcv2pdf/pdf_renderer.py`):**
  - Replaced hex-only `/ID` regex matching with a PDF-spec trailer `/ID` scanner handling both `<hex>` and parenthesized `(...)` literal string encodings (eliminating rare byte-level variance when MuPDF encodes random IDs as PDF literal strings).
- **Release Tooling & Docs (`scripts/upload_github_release.py`, `README.md`):**
  - Added IPv4-first socket resolution fallback for GitHub API release uploads and updated `README.md` with cross-machine installation options (`pipx`, `pip`, and portable ZIP).

### Installing on Another Machine

#### Option 1 — One-Line Global CLI via `pipx` (Recommended)
```bash
pipx install https://github.com/wereboss/mdcv2pdf/releases/download/v0.2.2/mdcv2pdf-0.2.2-py3-none-any.whl
# Or directly from GitHub tag:
pipx install git+https://github.com/wereboss/mdcv2pdf.git@v0.2.2
```

#### Option 2 — Standard Python Virtual Environment (`pip`)
```bash
python3 -m venv ~/.venvs/mdcv2pdf
source ~/.venvs/mdcv2pdf/bin/activate   # fish: source ~/.venvs/mdcv2pdf/bin/activate.fish
pip install https://github.com/wereboss/mdcv2pdf/releases/download/v0.2.2/mdcv2pdf-0.2.2-py3-none-any.whl
cv2pdf --version
cv2pdf --list-templates
```

#### Option 3 — Portable ZIP Archive (`mdcv2pdf-0.2.2-portable.zip`)
- **Linux / macOS:** Unzip and run `./install.sh` (installs `.venv` and links `~/.local/bin/cv2pdf`), or run `./launch.sh --list-templates`.
- **Windows:** Unzip and run `.\launch.ps1 --list-templates` (PowerShell) or `launch.bat --list-templates` (Command Prompt).

### Release Assets & SHA-256 Checksums (`v0.2.2`)

| File | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| `mdcv2pdf-0.2.2-portable.zip` | 65,428 | `590328ad7a988d80546b553d0580647a01c76137c4f8222a8ca97ea008a5a3ea` |
| `mdcv2pdf-0.2.2-py3-none-any.whl` | 49,092 | `79b0a9c609db4940b498d40d6ad46d996cf19f91ae61793329d20cba03a1e3ed` |
| `mdcv2pdf-0.2.2.tar.gz` | 54,021 | `c96fb4acc3bf5164b0d10b7c2162e7a4a4868ae2c8bd7e043ec9f8e0f77892c3` |

---

## v0.2.1 — MVP 2.1 (Stage 2 Polish: Entry-Boundary Pagination, Header Inline Markdown & Single-Line Entry Headings)

**Release Date:** 2026-12-13  
**Tag:** `v0.2.1`  
**Verification:** 266 automated `pytest` tests passing (zero failures, zero skipped)

### Highlights & Fixes
- **Strict Entry-Boundary Page Breaks (`models.py`, `pdf_renderer.py`, `templates/`):**
  - Added immutable `EntryGroup`, `GroupedSectionBlock`, and `Section.grouped_blocks` (keeping `Section.blocks` 100% backward-compatible) to pair every `Entry` with its immediately following child blocks across all sections.
  - Wrapped every `EntryGroup` in `<div class="entry-group">...</div>` and added CSS Paged Media break rules (`h2`, `.entry-group`, `.entry-heading`, `li`) across all built-in templates.
  - Added deterministic, bounded (64-pass), zero-drift in-memory pagination enforcement inside `PyMuPdfBackend` (instrumenting an in-memory HTML copy with `id` attributes only — zero extra DOM tags, 0.00 pt vertical drift, and leaving the written intermediate `.html` 100% untouched):
    - Entries that fit on one page are moved intact to the next page rather than split mid-entry.
    - Section `<h2>` headings move together with their first entry/block so headings are never orphaned at the bottom of a page.
    - Oversized (>1-page) entries stay attached to their heading and break strictly between bullet items (never mid-bullet, with no repeated heading).
    - Preserves `page.wrap_contents()` margin-box furniture and byte-identical PDF determinism; emits clear warnings on `PdfRenderResult.pagination_warnings` / `stderr` if max passes is reached.
- **Headline & Contact Inline Markdown Rendering (`parser.py`, `models.py`, `templates/`):**
  - Document headlines and contact lines now parse through `render_inline(...)` with exact 1-indexed physical line validation (`file:line` diagnostics, exit code `2` on unclosed markers or unsafe URL schemes such as `javascript:`).
  - Exposed `headline_html` and `contact_line_htmls` on `Header` and `Document` (preserving raw plain `headline` and `contact_lines`), and updated all built-in templates to render formatted italics, bold, code, and clickable `https://` / `mailto:` links with zero literal asterisks and zero nested `<em><em>`.
- **Single-Line Entry Headings & Dates (`templates/`):**
  - Upgraded multi-column CV templates (`classic`, `modern`, `compact`) to native CSS 2.1 `<table class="entry-heading">` rows so entry titles and right-aligned dates/locations share the same top baseline with zero horizontal overlap and zero orphaning across short, medium, and long entries.
  - Rendered inline-style single-line entry headings cleanly with CSS spacing and zero injected literal punctuation in HTML `<body>`.
- **Documentation (`README.md`, `FAQ.md`):**
  - Added worked **"Changing Fonts via CLI"** examples (`--font` for installed system fonts, CSS fallback stacks, offline local `.ttf`/`.otf` files, `--font-size`/`--line-height` tuning, and `fc-list`) and documented entry-boundary pagination and header inline Markdown.

### Quick Start
```bash
pip install -r requirements.txt
pip install --no-build-isolation --no-deps -e .

cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml
# Wrote out/alex-morgan-cv.html
# Wrote out/alex-morgan-cv.pdf (1 page)

cv2pdf examples/alex-morgan-cv.md --template classic --font "DejaVu Sans" --font-size 9.5pt --line-height 1.25
```

### Release Assets & SHA-256 Checksums (`v0.2.1`)

| File | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| `mdcv2pdf-0.2.1-portable.zip` | 61,458 | `26448827d927af8586f386c45d2a5eed78dfa77dcd278adf1b136255fe7ae447` |
| `mdcv2pdf-0.2.1-py3-none-any.whl` | 37,531 | `b4d62290c6fc77e4a0500a291c4fa3bb5607e0240e6c4d876093476ea451475b` |
| `mdcv2pdf-0.2.1.tar.gz` | 39,434 | `bfe312a0d1b81d8877ef0d81910aa65669b6a165cee67795c6970df1f9b90ee3` |

### Next Stage
- **MVP 3 (`v0.3.0` — Stage 3: Optional Fallback Backend & CLI Batch):** Optional WeasyPrint fallback backend (`pdf_backend: weasyprint` declared in template `defaults.yaml`) and CLI multi-file batch conversion (`--out-dir`).

---

## v0.2.0 — MVP 2 (Stage 2: PyMuPDF Offline PDF Rendering)

**Release Date:** 2026-12-13  
**Tag:** `v0.2.0`  
**Verification:** 222 automated `pytest` tests passing (zero failures, zero skipped)

### Highlights & Features
- **Offline PyMuPDF PDF Engine (`pdf_renderer.py`):**
  - Pinned single-wheel `PyMuPDF==1.28.2` (`pymupdf.Story` + `pymupdf.DocumentWriter`) requiring zero OS/apt libraries and zero network access.
  - Exact CSS-unit to PDF-point geometry conversion (`mm`, `cm`, `in`, `pt`, `px`) for `A4`, `Letter`, and custom `<W><unit> x <H><unit>` page sizes with four-sided margins and degenerate content-area validation (exit code `2`).
  - Local `.ttf`/`.otf` font embedding via `pymupdf.Archive` without altering intermediate `.html`, plus offline DejaVu Unicode font mounting.
  - Upright, centred `8pt` `#666666` PDF margin-box print furniture (`footer`: `name-and-page-numbers`, `page-numbers`, `none`; `header`: `<text>` | `none`) isolated cleanly via `page.wrap_contents()` so furniture stays strictly within top/bottom margin bands and never appears in HTML `<body>`.
  - Byte-identical deterministic PDF output across repeated runs (`subset_fonts()`, pinned metadata timestamps, stripped XMP metadata, deterministic save flags, xref-offset-preserving SHA-256 `/ID` normalization).
  - Pluggable `pdf_backend` config hook (`"pymupdf"` built-in; optional `"weasyprint"` raises clear `RenderError` exit `3` with zero files written).
- **CSS 2.1 Template Compatibility (`templates/`):**
  - Upgraded all templates (`classic`, `modern`, `compact`, `letter`, plus local template layout) from CSS Flexbox/`gap` to CSS 2.1 `display: table` / `table-row` / `table-cell` with explicit inline spacing so both browsers and PyMuPDF `Story` align entries and metadata cleanly with zero injected punctuation in `<body>`.
- **Pipeline & CLI (`pipeline.py`, `cli.py`):**
  - Default `cv2pdf input.md [--config variant.yaml]` now atomically writes BOTH intermediate `.html` and `.pdf` (zero files on error), reports exact page count (`(1 page)` / `(N pages)`), and emits non-blocking `page_count_target` warnings (exit code `0`, zero truncation).
  - Preserves 100% of MVP 1 flags (`--check`, `--html-only`, `--list-templates`, `--footer`, `--header`, styling/section overrides, exit codes `0`/`2`/`3`).

### Quick Start
```bash
pip install -r requirements.txt
pip install --no-build-isolation --no-deps -e .

cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml
# Wrote out/alex-morgan-cv.html
# Wrote out/alex-morgan-cv.pdf (1 page)

cv2pdf examples/alex-morgan-letter.md --template letter --out out/alex-morgan-letter.pdf
# Wrote out/alex-morgan-letter.html
# Wrote out/alex-morgan-letter.pdf (1 page)
```

### Release Assets & SHA-256 Checksums (`v0.2.0`)

| File | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| `mdcv2pdf-0.2.0-portable.zip` | 53,401 | `f4725ac5637a33d4c39f1055c93b8724d7834a5fe51139213e71da88abcd0176` |
| `mdcv2pdf-0.2.0-py3-none-any.whl` | 31,737 | `16c8cf9d45732ac7507d5c00ac4e283866a9748a37824088271703a2d3e99381` |
| `mdcv2pdf-0.2.0.tar.gz` | 32,951 | `372b20f5e9ed053af00a4bc412890138847e5e0d5933b01023e04cc812b48ee9` |

### Next Stage
- **MVP 3 (`v0.3.0` — Stage 3: Optional Fallback Backend & CLI Batch):** Optional WeasyPrint fallback backend (`pdf_backend: weasyprint` declared in template `defaults.yaml`) and CLI multi-file batch conversion (`--out-dir`).

---

## v0.1.0 — MVP 1 (Stage 1: HTML First)

**Release Date:** 2026-12-13  
**Tag:** `v0.1.0`  
**Verification:** 174 automated `pytest` tests passing (zero failures, zero skipped)

### Highlights & Features
- **Structured Markdown Parser (`parser.py`, `inline.py`, `models.py`):**
  - Immutable typed dataclass model (`Document`, `Header`, `Section`, `Entry`, `BulletList`, `BulletItem`, `Paragraph`, `MetadataBlock`, `MetadataItem`).
  - Optional YAML frontmatter parsing with exact 1-indexed physical line number preservation and pass-through support for unknown custom keys.
  - Hybrid CV entry headers: Form 1 (`### Title | Organisation | Dates [| Location]` and 2-field `### Title | Dates`) and Form 2 (`**Organisation — Role** — Dates`) both parse into the identical `Entry` dataclass and can be mixed freely.
  - Cover letter support (`## Metadata`, `## Salutation`, `## Body`, `## Closing` with preserved line breaks and unified frontmatter + `## Metadata` precedence).
  - Single-pass inline Markdown tokenizer (`code`, safe links, `***bold italic***`, `**bold**`, `*italic*`) with strict exact text fidelity (zero smart typography conversions, zero soft hyphens) and unclosed-marker validation.
- **Strict Located Validator (`validator.py`, `errors.py`):**
  - Plain-language `<file>:<line>: <problem>` diagnostics on `stderr`, exit code `2`, and zero output files created on any validation error.
- **Two-Phase 5-Layer Configuration Cascade (`config.py`):**
  - Precedence: built-in defaults < template `defaults.yaml` < YAML frontmatter < `--config` (`.yaml`/`.yml`/`.json`) < CLI flags.
  - Deep-merged `margins`, local `.ttf`/`.otf` `@font-face` support, and case-insensitive section control (`include_sections`, `exclude_sections`, `section_order`).
- **Zero-Code Template Collection & Print Furniture (`templates.py`, `renderer.py`):**
  - Automatic discovery of `templates/<name>/` and `--templates-dir` overrides.
  - Ships starter templates (`classic`, `modern`, `compact`, `letter`, plus local template layout) with `hyphens: none`, config-driven CSS, zero template-injected punctuation in HTML `<body>`, and CSS-escaped `@page` `@top-center` / `@bottom-center` print furniture rules inside `<style>`.
- **CLI (`cv2pdf`):**
  - Supports `--check`, `--html-only`, `--list-templates`, `--config`, `--template`, `--out`, `--templates-dir`, `--footer`, `--header`, and all styling/section override flags.
  - Exit codes: `0` (success), `2` (validation/input error), `3` (render error / Stage 1 PDF guard).

### Quick Start
```bash
pip install -r requirements.txt
pip install --no-build-isolation --no-deps -e .

cv2pdf --list-templates
cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml --check
cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml --html-only
```

### Release Assets & SHA-256 Checksums

| File | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| `mdcv2pdf-0.1.0-portable.zip` | 45,883 | `aadf977c359467dbc7a36c1f6cb4173e7cd85636f84664fd0e00204af25a5d79` |
| `mdcv2pdf-0.1.0-py3-none-any.whl` | 25,794 | `65389ff131ca93fbd2c0c751d2894979ea915b9ca1a44d1c3cc3c99d264dc6c0` |
| `mdcv2pdf-0.1.0.tar.gz` | 26,808 | `f27f3dba3bc61dd4f26993bf4f1255554ba3730342dec16bad52fed6e3a10b67` |

### Next Stage
- **MVP 2 (`v0.2.0` — Stage 2: PyMuPDF Offline PDF Rendering):** Offline deterministic PDF rendering via `fitz.Story`, intermediate HTML co-emission, exact page count reporting, and non-blocking `page_count_target` warnings.
