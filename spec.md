# Specification: `mdcv2pdf` (`cv2pdf`) — MVP 2 (Stage 2: PyMuPDF Offline PDF Rendering)

- **Target Release:** `v0.2.0`
- **Authoritative Directive:** [`md-cv-to-pdf-requirement-directive.md`](file:///workspace/md-cv-to-pdf-requirement-directive.md) (Sections 3–9, Section 10.3 Stage 2, Section 11)
- **Delivery Stage:** Stage 2 of 4 (Section 10.3 Progressive Rendering Approach — PyMuPDF Offline PDF)

---

## 1. Current Baseline (`v0.1.0` — MVP 1: Stage 1 HTML First)

**MVP 1 (`v0.1.0`)** is tagged, pushed, and published on `wereboss/mdcv2pdf` with **174 passing automated tests** (`pytest`: 174 passed, 0 failed).

### Established & Verified Capabilities in `v0.1.0`
- **Package & CLI (`pyproject.toml`, `setup.py`, `requirements.txt`, `src/mdcv2pdf/`):**
  - `models.py` — Typed dataclasses (`Document`, `Header`, `Section`, `Entry`, `BulletList`, `BulletItem` with `__html__()`, `Paragraph`, `MetadataBlock`, `MetadataItem`).
  - `inline.py` — Single-pass inline Markdown tokenizer & validator (`**bold**`, `*italic*`, `***bold-italic***`, `` `code` ``, `[label](url)`) with zero sequential regex collisions and zero smartypants conversions.
  - `parser.py` — Optional YAML frontmatter with physical 1-indexed line tracking, header block parser, Hybrid Form 1 (`###` pipe-delimited) & Form 2 (bold entry line) parser, wrapped bullet continuations, `## Metadata`, and `## Closing` line preservation.
  - `validator.py` & `errors.py` — Strict `file:line: message` validation (`ValidationError` → exit `2`, `RenderError` → exit `3`), zero output written on error.
  - `config.py` — Two-phase 5-layer configuration cascade (`built-in` → `template defaults.yaml` → `frontmatter` → `--config` YAML/JSON → `CLI flags`), guarded local `.ttf`/`.otf` path checks (`_safe_is_file`), CSS page-size normalization, and case-insensitive section control (`include_sections`, `exclude_sections`, `section_order`).
  - `templates.py` & `templates/` — Zero-code template discovery (`templates/<name>/` + `--templates-dir`) with 5 templates: `classic`, `modern`, `compact`, `letter`, and personal `srinath`.
  - `renderer.py` — Jinja2 HTML renderer (`autoescape=True`) and `@page` CSS margin-box print furniture (`footer`, `header`).
  - `pipeline.py` & `cli.py` — `check_document`, `render_document_html`, and `cv2pdf` CLI (`--check`, `--html-only`, `--list-templates`, `--templates-dir`, `--config`, `--template`, `--out`, `--footer`, `--header`, styling & section override flags).
- **Living Documentation Contracts (MUST be preserved across MVPs):**
  - `README.md` (Project Overview, Installation & Setup, Architecture Overview, Markdown Convention, Configuration Schema, Templates Collection, CLI Usage).
  - `FAQ.md` (Common Validation Errors, Testing Procedures, Current MVP Limitations).
  - Generic worked examples in `examples/` and strict genericity checks in `tests/test_genericity_and_docs.py`.

---

## 2. MVP 2 Scope & Objectives

MVP 2 upgrades the verified Stage 1 HTML pipeline into a complete, deterministic, 100% offline **Markdown → HTML → PDF** converter powered by a single pinned `PyMuPDF` wheel (`fitz.Story`), requiring **zero OS/apt system libraries** and **zero network access**.

### In Scope for MVP 2
1. Add pinned `PyMuPDF` dependency in `requirements.txt`, `pyproject.toml`, and `setup.py`; bump package version to `0.2.0` (`pyproject.toml`, `setup.py`, `src/mdcv2pdf/__init__.py`).
2. Add clean PDF backend abstraction + PyMuPDF `fitz.Story` renderer (`src/mdcv2pdf/pdf_renderer.py`), wired through a `pdf_backend` config key (default `"pymupdf"`) so Stage 3's optional WeasyPrint backend can plug in later without refactoring Stage 2.
3. Accurate `page_size` and four-sided `margins` conversion (CSS units → PDF points), with validation against degenerate/non-positive content areas.
4. Local `.ttf`/`.otf` font embedding in PyMuPDF via `fitz.Archive` + PDF-side `user_css` override while preserving `file://` `@font-face` in intermediate `.html`.
5. Empirical CSS layout verification across all 5 templates (`classic`, `modern`, `compact`, `letter`, `srinath`) under `fitz.Story`, adjusting template CSS to MuPDF-compatible CSS 2.1 layout rules (e.g., `display: table` / `table-row` / `table-cell` with explicit spacing where MuPDF ignores CSS3 Flexbox `display: flex` / `gap`) while keeping browser rendering crisp and all MVP 1 HTML invariants intact.
6. Deterministic PDF print furniture rendering (`footer`, `header`) inside PDF top/bottom margin boxes (`8pt`, `#666666`, centred, Unicode-capable font, never displacing body content and never appearing in HTML `<body>`).
7. Byte-identical deterministic PDF output on repeated runs (pinned/normalized PDF metadata, stripped XMP metadata, normalized deterministic trailer `/ID`).
8. Always write BOTH intermediate `.html` and `.pdf` on PDF conversion, with atomic in-memory-first generation (zero partial files on exit code `2` or `3`).
9. Page count reporting (`(1 page)` / `(N pages)`) and non-blocking `page_count_target` warning (exit code `0`, full content rendered, zero silent truncation).
10. Update `pipeline.py` (`PdfRenderResult`, `render_document_pdf`) and `cli.py` (default `cv2pdf input.md` renders HTML + PDF; all MVP 1 flags and exit codes preserved).
11. Update living `README.md` and `FAQ.md` (strictly preserving all MVP 1 documented sections and genericity rules) and add comprehensive Stage 2 automated PDF tests covering Scenarios 1–10 end-to-end.

### Explicitly Out of Scope for MVP 2
- Optional WeasyPrint fallback backend implementation and CLI multi-file `--out-dir` batch mode (Stage 3 / MVP 3).
- Interactive Textual TUI, TUI batch queue, and Scenario 11 parity tests (Stage 4 / MVP 4).

---

## 3. Package & Dependency Updates

- **Version bump:** `0.1.0` → `0.2.0` in `pyproject.toml`, `setup.py`, and `src/mdcv2pdf/__init__.py`.
- **Pinned dependencies (`requirements.txt` and `pyproject.toml`):**
  - Retain pinned `Jinja2`, `MarkupSafe`, `PyYAML`, and dev `pytest`.
  - Add pinned `PyMuPDF==<exact installed version>` (single offline wheel; zero apt/system dependencies).
- **No network access:** All PDF rendering, font resolution, and margin-box drawing execute 100% offline.

---

## 4. Configuration & Backend Hook Updates (`src/mdcv2pdf/config.py`)

### 4.1 `pdf_backend` Configuration Key (Stage 3 Extension Hook)
- Add `"pdf_backend": "pymupdf"` to `BUILTIN_DEFAULTS` (automatically recognised in `RECOGNISED_CONFIG_KEYS`, overridable via template `defaults.yaml`, frontmatter, or `--config`).
- Validation rules:
  - Must be a non-empty lowercase string (`"pymupdf"` or a recognised future backend identifier such as `"weasyprint"`). Any completely unknown backend name fails validation with `ValidationError` (exit code `2`).
  - When rendering PDF in MVP 2:
    - `"pymupdf"` → dispatches to `PyMuPdfBackend`.
    - `"weasyprint"` (or any optional backend not installed/enabled in Stage 2) → raises `RenderError` (exit code `3`) with a clear plain-language diagnostic: `"template '<name>' requires optional PDF backend 'weasyprint', which is not enabled/installed in this build"` — never fails silently or degrades without a message (per Section 10.3 Stage 3 & Section 11.2).
  - Note: `--check` and `--html-only` still succeed cleanly regardless of whether an optional PDF backend is installed.

### 4.2 Expose Local Font File Path on `ResolvedConfig`
- Add `font_file_path: Optional[Path] = None` to `ResolvedConfig` (populated by `_resolve_font` when `font` resolves to a local `.ttf`/`.otf` file, `None` for system font names).
- Keep `css_font_family` and `font_face_css` (`url('file:///...')`) completely unchanged so MVP 1 HTML output remains 100% backward-compatible for browser viewing.

### 4.3 PDF Geometry Helper (`src/mdcv2pdf/pdf_renderer.py`)
Convert CSS dimensions to PDF points (`1 pt = 1/72 in`):
- Exact unit factors:
  - `pt`: `1.0`
  - `in`: `72.0`
  - `mm`: `72.0 / 25.4`
  - `cm`: `72.0 / 2.54`
  - `px`: `0.75` (CSS 96 DPI → 72 pt/in)
- Standard `page_size` dimensions (portrait):
  - `A4`: `210mm × 297mm` (`595.2756 × 841.8898 pt`)
  - `Letter`: `8.5in × 11in` (`612.0 × 792.0 pt`)
  - Custom `<W><unit> x <H><unit>` (or `<W><unit> <H><unit>`): converted using exact factors above.
- Margin geometry validation:
  - Compute `content_rect = fitz.Rect(left_pt, top_pt, width_pt - right_pt, height_pt - bottom_pt)`.
  - If `content_rect.width <= 1.0` or `content_rect.height <= 1.0` (margins consume the entire page), raise `ValidationError` (exit code `2`): `"page margins exceed configured page size; no printable content area remains"`.

---

## 5. PyMuPDF (`fitz.Story`) Offline PDF Renderer (`src/mdcv2pdf/pdf_renderer.py`)

### 5.1 Backend Interface
```python
@dataclass(frozen=True)
class PdfOutput:
    pdf_bytes: bytes
    page_count: int
    backend: str


class PdfBackend(Protocol):
    name: str
    def render(self, html: str, document: Document, config: ResolvedConfig) -> PdfOutput: ...
```
Provide `get_pdf_backend(name: str, template_name: str) -> PdfBackend` and `render_pdf(html: str, document: Document, config: ResolvedConfig, template_name: str) -> PdfOutput`.

### 5.2 `fitz.Story` Layout & Local Font Embedding
1. **Archive & Font Handling:**
   - If `config.font_file_path` is set:
     - Pass `archive = fitz.Archive(str(config.font_file_path.parent))`.
     - Pass `user_css` overriding `@font-face` to reference the local filename inside the archive (`src: url('<filename>');`) so `fitz.Story` loads and embeds the exact `.ttf`/`.otf` cleanly offline.
   - If `config.font` is a system font family name (e.g., `DejaVu Sans`, `Georgia`, `Arial, Helvetica, sans-serif`):
     - Discover/mount standard offline system font directories if available (e.g., `/usr/share/fonts` via `fitz.Archive` or PyMuPDF's built-in font fallback) so standard fonts render cleanly without network calls.
2. **Paged Layout via `fitz.DocumentWriter` (In-Memory Buffer):**
   - Create `buf = io.BytesIO()` and `writer = fitz.DocumentWriter(buf)`.
   - Use `story = fitz.Story(html=html, user_css=user_css, archive=archive)`.
   - Place content strictly inside `content_rect` on each page of `mediabox = fitz.Rect(0, 0, width_pt, height_pt)`:
     ```python
     more = 1
     while more:
         device = writer.begin_page(mediabox)
         more, _ = story.place(content_rect)
         story.draw(device)
         writer.end_page()
     writer.close()
     ```
   - Guard against pathological infinite-loop layouts (e.g., max safety page cap such as 200 pages; if exceeded, raise `RenderError`).
   - Wrap PyMuPDF exceptions in `RenderError` (exit code `3`).

### 5.3 Print Furniture in PDF Margin Boxes (Section 11.2)
Because `fitz.Story` flows HTML body strictly inside `content_rect` and does not natively paint CSS `@page` `@top-center` / `@bottom-center` margin boxes:
1. Open the in-memory PDF from `buf.getvalue()` via `doc = fitz.open(stream=buf.getvalue(), filetype="pdf")`.
2. Let `total_pages = doc.page_count`.
3. Choose a Unicode-capable font for margin-box text (so em-dash `—` and international/non-ASCII names render cleanly without missing glyphs):
   - Use `config.font_file_path` if provided, else an available offline Unicode TrueType font (e.g., system `DejaVuSans.ttf` / `LiberationSans-Regular.ttf` / PyMuPDF built-in `fitz.Font("figo")` / `"helv"` fallback).
4. For each page `idx` (`page_num = idx + 1` of `total_pages`):
   - **Header** (when `config.header.lower() != "none"`):
     - Text: `config.header`
     - Positioned horizontally centred across `[left_pt, width_pt - right_pt]` inside the top margin band `[0, top_pt]` (vertically centred in the top margin band, safely above `content_rect.y0`, never overlapping body content).
     - Style: `fontsize = 8.0`, `color = (0.4, 0.4, 0.4)` (`#666666`).
   - **Footer** (when `config.footer != "none"`):
     - `"name-and-page-numbers"` → `f"{document.name} \u2014 page {page_num} of {total_pages}"`
     - `"page-numbers"` → `f"page {page_num} of {total_pages}"`
     - Positioned horizontally centred across `[left_pt, width_pt - right_pt]` inside the bottom margin band `[height_pt - bottom_pt, height_pt]` (vertically centred in the bottom margin band, safely below `content_rect.y1`, never overlapping body content).
     - Style: `fontsize = 8.0`, `color = (0.4, 0.4, 0.4)` (`#666666`).
   - If a margin band is too narrow to hold 8pt text (e.g., `margins: 0mm`), omit drawing into the zero-height band without crashing and without overlapping body text (documented in `FAQ.md`).
5. **HTML Body Invariant:** Print furniture NEVER appears in HTML `<body>`; intermediate `.html` continues to express it exclusively in `@page` CSS margin boxes inside `<style>`.

### 5.4 Byte-Identical Deterministic PDF Output (Section 3.7)
Repeated invocations on identical inputs MUST produce **byte-identical PDF files** (`run1.read_bytes() == run2.read_bytes()`), identical page counts, and identical extracted text:
1. Pin all PDF Info metadata explicitly before saving:
   ```python
   doc.set_metadata({
       "title": document.name,
       "author": document.name,
       "subject": document.get_metadata("subject") or "",
       "keywords": "",
       "creator": "mdcv2pdf",
       "producer": "mdcv2pdf",
       "creationDate": "D:20260101000000Z",
       "modDate": "D:20260101000000Z",
   })
   doc.del_xml_metadata()
   ```
2. Serialize with deterministic save flags: `raw_bytes = doc.tobytes(garbage=3, deflate=True, clean=True)`.
3. **Trailer `/ID` Determinism Check:** If PyMuPDF generates a randomized trailer `/ID [<hex1> <hex2>]` between runs, deterministically normalize the `/ID` hex pair in place (preserving exact byte length of the two hex strings so PDF xref byte offsets remain 100% valid — e.g., replacing each 32-char hex token with the first 32 hex chars of `SHA-256` of the normalized PDF payload) and verify that the resulting PDF re-opens cleanly with `fitz.open(stream=final_bytes, filetype="pdf")`.

### 5.5 Empirical Template CSS Compatibility (`fitz.Story` + Browsers)
Because MuPDF's `fitz.Story` engine implements CSS 2.1 layout and ignores CSS3 Flexbox (`display: flex`, `justify-content`, `gap`, `column-gap`):
- Empirically verify all 5 templates (`classic`, `modern`, `compact`, `letter`, `srinath`) rendered through `fitz.Story` on the worked examples (`examples/alex-morgan-cv.md`, `examples/alex-morgan-hybrid-cv.md`, `examples/alex-morgan-letter.md`).
- Replace Flexbox-only layout rules in entry rows (`.entry`, `.entry-main`, `.entry-meta`) and metadata rows (`.metadata-row`) with CSS 2.1 `display: table` / `table-row` / `table-cell` (with `width: 100%`, left cell left-aligned, right cell `text-align: right; white-space: nowrap;`, and explicit `padding-right` / `margin-right` between inline spans) so left/right alignment and field separation render cleanly in **both** browsers AND `fitz.Story`.
- **Hard Invariants Preserved Across All 5 Templates:**
  - Zero hardcoded literal text in `<body>` (must continue passing `test_templates_contain_zero_hardcoded_personal_text_in_body`).
  - Zero template-injected dashes, pipes, or hyphens in `<body>` (visual separation via CSS spacing/alignment only).
  - `hyphens: none; -webkit-hyphens: none; -moz-hyphens: none;` on `body` and `*`.
  - All MVP 1 HTML rendering tests continue to pass without weakening assertions.

---

## 6. Pipeline & CLI Specification Updates (`src/mdcv2pdf/pipeline.py`, `src/mdcv2pdf/cli.py`)

### 6.1 Shared Pipeline API (`src/mdcv2pdf/pipeline.py`)
Keep `CheckResult`, `HtmlRenderResult`, `check_document`, `resolve_html_output_path`, and `render_document_html` 100% backward-compatible. Add:

```python
@dataclass(frozen=True)
class PdfRenderResult:
    """Result of rendering a document to intermediate HTML and PDF."""

    html: str
    pdf_bytes: bytes
    page_count: int
    page_count_target: Optional[int]
    target_exceeded: bool
    warning: Optional[str]
    html_output_path: Optional[Path]
    pdf_output_path: Optional[Path]
    backend: str
    check: CheckResult
```

- `resolve_pdf_output_paths(input_path: Path, config: ResolvedConfig, out_path: Optional[Path] = None) -> tuple[Path, Path]`:
  - Returns `(html_path, pdf_path)`:
    1. If `out_path` is provided → `pdf_path = Path(out_path)`.
    2. Else if `config.output` is provided → `pdf_path = Path(config.output)`.
    3. Else → `pdf_path = Path(f"{Path(input_path).stem}.pdf")`.
    4. Intermediate HTML path: `html_path = pdf_path.with_suffix(".html")` (if `pdf_path.suffix.lower() == ".html"`, append `.pdf` or keep distinct — specifically, if `pdf_path.suffix.lower() == ".pdf"`, `html_path = pdf_path.with_suffix(".html")`; otherwise `html_path = pdf_path.with_name(f"{pdf_path.name}.html")` so `.html` never overwrites `.pdf`!).
- `render_document_pdf(input_path, *, config_path=None, cli_overrides=None, templates_dir=None, out_path=None, write=True) -> PdfRenderResult`:
  1. Run `check_document(...)` (raises `ValidationError` → exit `2`, zero files written).
  2. Run `render_html(...)` in memory (raises `RenderError` → exit `3`, zero files written).
  3. Run `render_pdf(html, doc, config, template.name)` in memory (raises `RenderError` or `ValidationError`, zero files written).
  4. Evaluate `page_count_target`:
     - `target_exceeded = (config.page_count_target is not None and page_count > config.page_count_target)`
     - If exceeded: `warning = f"Warning: page count {page_count} exceeds target {config.page_count_target}. Full content rendered."`
  5. Only if `write=True` and all in-memory steps succeeded:
     - `mkdir(parents=True, exist_ok=True)` and write `html_path` (UTF-8) and `pdf_path` (binary).
     - Wrap `OSError` in `RenderError` (exit `3`).

### 6.2 CLI Behaviour (`src/mdcv2pdf/cli.py`)
- Default invocation (`cv2pdf cv.md [--config variant.yaml] [OPTIONS]` without `--check` or `--html-only`):
  - Calls `render_document_pdf(..., write=True)`.
  - Prints exact messages to `stdout`:
    ```text
    Wrote <html_path>
    Wrote <pdf_path> (<page_count> page|pages)
    ```
    (Uses `"1 page"` singular when `page_count == 1`, `"N pages"` plural when `page_count != 1`, matching Section 9 worked examples!)
  - If `result.warning`: prints `result.warning` to `stdout` (or clearly visible output matching Example E: `Warning: page count 3 exceeds target 2. Full content rendered.`) and exits **`0`** (non-blocking).
- Preserved MVP 1 CLI flags & behaviours (unchanged):
  - `--check` → validates without writing files, prints `Valid. Template: ...`, exits `0` (or `2` on error).
  - `--html-only` → writes only `.html`, prints `Wrote <html_path>`, exits `0`.
  - `--list-templates` → lists discovered templates, exits `0`.
  - `--tui` → exits `2` with Stage 4 notice (update message wording cleanly from "MVP 1" to "MVP 2 (Stage 2: PyMuPDF PDF)").
  - `--version` → prints `cv2pdf 0.2.0`.
  - Exit codes: `0` (success including non-blocking page warning), `2` (validation/input error, zero files written), `3` (rendering/backend/write error, zero partial files written).

---

## 7. Living Documentation Updates (`README.md` & `FAQ.md`)

**Lesson Learned Contract:** Extend—NEVER delete or overwrite—existing MVP 1 sections in `README.md` and `FAQ.md` (locked by `tests/test_genericity_and_docs.py`). Keep generic docs free of personal template names.

1. **`README.md`** updates:
   - Keep all existing MVP 1 sections (`Project Overview`, `Installation & Setup`, `Architecture Overview`, `Markdown Convention`, `Configuration Schema`, `Templates Collection`, `CLI Usage`).
   - Document MVP 2 PDF rendering via pinned `PyMuPDF` (`fitz.Story`), intermediate `.html` + `.pdf` output, deterministic byte-stable PDF generation, page-count reporting & non-blocking `page_count_target` warnings, PDF print furniture margin boxes, and the `pdf_backend` config key for Stage 3 extensibility.
2. **`FAQ.md`** updates:
   - Keep all existing MVP 1 sections (`Common Validation Errors`, `Testing Procedures`, `Current MVP Limitations`).
   - Add troubleshooting for PDF rendering (custom local `.ttf`/`.otf` fonts, narrow margins with header/footer furniture, page-count target warnings, verifying extracted PDF text with PyMuPDF).
   - Update `Current MVP Limitations` to reflect Stage 2 completion (Stage 3 optional WeasyPrint fallback & CLI `--out-dir` batch mode, and Stage 4 Textual TUI & batch queue remain upcoming).

---

## 8. MVP 2 Acceptance Criteria & Verification Matrix

MVP 2 is complete only when all existing MVP 1 regression tests (updating the single MVP 1 Stage-1-placeholder test `test_default_pdf_invocation_exits_3_and_writes_zero_files` to test real PDF output) PLUS comprehensive Stage 2 PDF tests pass under `pytest`:

1. **Standard Conversion (Scenario 1 & Example A):**
   - `cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml` writes both `out/alex-morgan-cv.html` and `out/alex-morgan-cv.pdf`, prints `Wrote ...html` and `Wrote ...pdf (N pages)`, exits `0`, and PDF opens cleanly with `fitz.open` containing all expected text.
2. **Template Switch (Scenario 2 & Example B):**
   - Rendering the same Markdown across `classic`, `modern`, `compact`, and `srinath` produces valid PDFs with identical extracted content (no lost titles, organisations, dates, locations, bullets, or sections).
3. **Section Control in PDF (Scenario 3):**
   - `--exclude` and `--section-order` remove/reorder sections cleanly in both `.html` and extracted `.pdf` text with zero orphan headings.
4. **Styling & Geometry Overrides in PDF (Scenario 4):**
   - Changing `--page-size Letter` vs `A4` vs custom `"200mm x 280mm"` changes actual PDF `page.rect` dimensions to match within `<= 0.5pt`.
   - Changing `--margins`, `--font-size`, `--spacing`, `--accent-color`, and local `.ttf` `--font` updates rendered PDF output without editing templates (and embeds the custom font in the PDF font table).
5. **Cover Letter PDF (Scenario 5 & Example C):**
   - `examples/alex-morgan-letter.md --template letter` produces a clean **1-page** PDF (`(1 page)`) containing metadata, salutation, body paragraphs, and multi-line closing (`Yours faithfully,` / `Alex Morgan`).
6. **Long Content & Non-Blocking Page Target Warning (Scenario 6 & Example E):**
   - A multi-page CV exceeding `--page-target 1` (or `2`) renders **all** content with zero truncation, prints `Warning: page count N exceeds target T. Full content rendered.`, and exits `0`.
7. **Malformed Input & Missing Resources (Scenarios 7 & 8):**
   - Malformed Markdown, invalid config, missing template, or degenerate margins exceeding page size exit `2` and write **neither** `.html` **nor** `.pdf`.
8. **Validation Only (`--check`) & `--html-only` (Scenario 9):**
   - `--check` writes zero files and exits `0`; `--html-only` writes `.html` only (no `.pdf`) and exits `0`.
9. **Unfamiliar Content (Scenario 10):**
   - Unseen person, profession, Unicode characters, and arbitrary section names render cleanly to PDF with zero code changes.
10. **Print Furniture in PDF Margin Boxes (Section 11.2):**
    - Default `footer: name-and-page-numbers` appears in PDF extracted text as `<Name> — page 1 of N` (inside bottom margin region, never in HTML `<body>`).
    - `footer: page-numbers` renders `page 1 of N`; `footer: none` omits footer text.
    - `header: "<custom text>"` renders inside the top margin region on every page; `header: none` omits header text.
11. **Exact Text Fidelity & Zero Hyphenation in PDF (Section 3.6 & 6):**
    - Extracted PDF text contains zero soft hyphens (`\u00ad`), zero hyphenated word-wrap breaks introduced by the renderer, zero smartypants mutations (`--`, `---`, straight quotes, `...` preserved), and zero template-injected body dashes/pipes.
12. **Byte-Identical Determinism (Section 3.7):**
    - Running PDF generation twice on identical inputs produces **byte-identical PDF files** (`pdf_a == pdf_b`), identical page count, and identical text extraction.
13. **Personal `srinath` Template PDF Layout (Section 11.1):**
    - Renders compact single-column CV cleanly to PDF (<= 2 pages for typical 2-page CV fixture, 1 page for cover letter) with footer in bottom margin box and zero hardcoded personal data.
14. **Backend Hook & Regression Integrity:**
    - Template declaring `pdf_backend: weasyprint` fails cleanly with exit code `3` and clear optional-backend message (zero files written).
    - All MVP 1 documentation & genericity regression tests pass untouched.

---

## 9. Future MVP Roadmap (High-Level Placeholders Only)

> Future MVPs will be designed and spec'd one at a time only after MVP 2 (`v0.2.0`) is verified and released.

- **MVP 3 (`v0.3.0` — Stage 3: Optional Fallback Backend & CLI Batch):**
  Implement optional WeasyPrint backend (`pdf_backend: weasyprint` in `defaults.yaml`, installed separately—never a core dependency, clear diagnostic if unavailable) plus CLI multi-file batch conversion (`cv2pdf cv.md letter.md --config variant.yaml --out-dir out/`).
- **MVP 4 (`v0.4.0` — Stage 4: Textual TUI, Batch Queue & Packaging):**
  Build interactive Textual TUI (`cv2pdf --tui` and no-arg launch) with single & multi-file batch queue, CLI parity tests (Scenario 11), cross-platform distribution packaging (`dist/`, wheel/sdist/zip, launchers), and final release documentation.
