# Specification: `mdcv2pdf` (`cv2pdf`) — MVP 3 (Stage 3: Optional WeasyPrint Fallback Backend & CLI Batch Conversion)

- **Target Release:** `v0.3.0`
- **Previous Baseline:** `v0.2.1` (266 passing automated tests)
- **Authoritative Directive:** [`md-cv-to-pdf-requirement-directive.md`](file:///workspace/md-cv-to-pdf-requirement-directive.md) (Section 10.1 CLI Batch Parity, Section 10.3 Stage 3, Section 11.2 Margin-Box Fallback)
- **Delivery Stage:** Stage 3 of 4 (Section 10.3 Progressive Rendering Approach — Optional Fallback Backend & CLI Batch)

---

## 1. Current Baseline (`v0.1.0` + `v0.2.0` + `v0.2.1`)

**MVP 1 (`v0.1.0` — Stage 1: HTML First)**, **MVP 2 (`v0.2.0` — Stage 2: PyMuPDF Offline PDF Rendering)**, and **MVP 2.1 (`v0.2.1` — Pagination, Header Inline Markdown & Single-Line Entry Heading Polish)** are tagged, pushed, and published on `wereboss/mdcv2pdf` with **266 passing automated tests** (`pytest`: 266 passed, 0 failed across `tests/test_parser.py`, `tests/test_config.py`, `tests/test_renderer.py`, `tests/test_pdf_renderer.py`, `tests/test_scenarios_e2e.py`, `tests/test_cli.py`, `tests/test_genericity_and_docs.py`, and `tests/test_feedback_fixes_v021.py`).

### Established & Verified Capabilities in `v0.2.1`
- **Stage 1 (`v0.1.0`) Core:**
  - Immutable typed dataclass models (`src/mdcv2pdf/models.py`), single-pass inline Markdown renderer/validator (`src/mdcv2pdf/inline.py`), YAML frontmatter + Hybrid Form 1/Form 2 Markdown parser (`src/mdcv2pdf/parser.py`), strict `file:line` validator (`src/mdcv2pdf/validator.py`, `src/mdcv2pdf/errors.py`), two-phase 5-layer configuration cascade (`src/mdcv2pdf/config.py`), zero-code template discovery (`src/mdcv2pdf/templates.py`), Jinja2 HTML renderer + `@page` CSS margin-box print furniture (`src/mdcv2pdf/renderer.py`), and 5 templates (`classic`, `modern`, `compact`, `letter`, `srinath`).
- **Stage 2 (`v0.2.0`) Core:**
  - Pinned `PyMuPDF==1.28.2` (`pymupdf.Story`) offline deterministic PDF renderer (`src/mdcv2pdf/pdf_renderer.py`), `PdfBackend` protocol & `pdf_backend` config key (default `"pymupdf"`), exact CSS-to-PDF point geometry (`compute_page_geometry`), local `.ttf`/`.otf` font embedding via `pymupdf.Archive`, CSS 2.1 print-safe layouts across all 5 templates, upright `page.wrap_contents()` PDF margin-box print furniture (`_draw_margin_furniture`), byte-identical deterministic PDF output (`creationDate`/`modDate`/XMP/`/ID` normalized), intermediate `.html` + `.pdf` atomic writes, exact page-count reporting, non-blocking `page_count_target` warnings, and end-to-end verification of Scenarios 1–10.
- **Stage 2 Polish (`v0.2.1`) Contracts (MUST remain 100% intact in MVP 3):**
  - **Entry Grouping & CSS Paged Media Rules:** `EntryGroup`, `GroupedSectionBlock`, and `Section.grouped_blocks` in `src/mdcv2pdf/models.py` pair each `Entry` with its immediately following non-`Entry` child blocks in exact document order; all 5 templates wrap entries in `<div class="entry-group">` and declare CSS Paged Media break rules (`break-inside: avoid` on `.entry-group` and `li`; `break-after: avoid` on `h2` and `.entry-heading`).
  - **Zero-Drift PyMuPDF `Story` Pagination Enforcer:** `_PaginationInstrumentor` / `_enforce_pagination` in `src/mdcv2pdf/pdf_renderer.py` instruments an in-memory HTML copy with `id` attributes only (ZERO sentinel DOM elements → 0.00 pt vertical drift between measurement and final render), keeps one-page entries intact, prevents orphaned `<h2>` and `.entry-heading`, breaks oversized (>1-page) entries strictly between `<li>` bullets without repeating headings, never mutates on-disk intermediate `.html`, and surfaces any pass-limit warnings through `PdfOutput.warnings: tuple[str, ...]` and `PdfRenderResult.pagination_warnings: tuple[str, ...]` (emitted to `stderr` by `cli.py`).
  - **Header Inline Markdown:** `Header.headline_html` and `Header.contact_line_htmls` (mirrored on `Document.headline_html` / `Document.contact_line_htmls`, with safe HTML-escaping fallback in `Header.__post_init__`) render and validate inline Markdown (`*italic*`, `**bold**`, `***bold italic***`, `` `code` ``, `[label](url)`) across all 5 templates with exact 1-indexed `file:line` validation errors on malformed syntax or unsafe link schemes.
  - **Single-Line Entry Headings with Dates:** All CV templates render entry heading and dates on one aligned top line with zero horizontal overlap and zero template-injected punctuation (`srinath` inline `<p class="entry-heading">`; `classic`, `modern`, `compact` CSS 2.1 two-column `<table class="entry-heading">`).
- **Living Documentation Contracts (MUST be preserved intact alongside new MVP 3 content):**
  - `README.md`: all MVP 1, MVP 2, and MVP 2.1 sections — including `Changing Fonts via CLI`, `Print Furniture (@page CSS & PDF Margin Boxes) & Entry-Boundary Pagination`, `Architecture Overview`, `Templates Collection & Adding Custom Templates`, `CLI Usage & Worked Examples`, and `Exit Codes`.
  - `FAQ.md`: all MVP 1, MVP 2, and MVP 2.1 troubleshooting entries (Q1–Q15, including entry-boundary pagination and header inline Markdown), `Testing Procedures`, and `Current MVP Limitations`.
  - Strict genericity & hygiene contracts locked by `tests/test_genericity_and_docs.py`.

---

## 2. MVP 3 Scope & Objectives

MVP 3 delivers **Stage 3** of the progressive rendering plan cleanly on top of `v0.2.1`:
1. An **optional, zero-core-dependency WeasyPrint PDF backend** (`WeasyPrintBackend`) that templates or users can opt into via `pdf_backend: weasyprint` (`defaults.yaml`, frontmatter, `--config`, or `--pdf-backend`), strictly enforcing offline operation, preserving the exact `PdfOutput` contract (`pdf_bytes`, `page_count`, `backend`, `warnings`), and reporting explicit diagnostics when the optional package or its native system libraries are unavailable — never silently degrading.
2. A **shared, reusable batch conversion engine** (`BatchJob`, `BatchItemResult`, `BatchSummary`, `run_batch`) in `src/mdcv2pdf/pipeline.py` exposed through **multi-file CLI batch mode** (`cv2pdf cv.md letter.md [--config variant.yaml] [--out-dir out/]`), establishing the exact shared pipeline backend that MVP 4's Textual TUI will invoke for 100% CLI-vs-TUI parity.

### In Scope for MVP 3
1. Bump package version `0.2.1` → `0.3.0` (`pyproject.toml`, `setup.py`, `src/mdcv2pdf/__init__.py`) and export batch public symbols from `src/mdcv2pdf/__init__.py`.
2. Keep `requirements.txt` and core `dependencies` 100% free of `weasyprint` and OS/system libraries; declare optional extra `weasyprint` in `pyproject.toml` (`[project.optional-dependencies]`) and `setup.py` (`extras_require`) only.
3. Extract shared deterministic PDF normalization helper `normalize_pdf_bytes(...)` in `src/mdcv2pdf/pdf_renderer.py` used by both `PyMuPdfBackend` and `WeasyPrintBackend`, preserving `PyMuPdfBackend`'s exact `v0.2.1` zero-drift pagination enforcement and upright `page.wrap_contents()` margin-box furniture.
4. Implement `offline_url_fetcher(...)` and `WeasyPrintBackend` in `src/mdcv2pdf/pdf_renderer.py`:
   - Lazy dynamic import (`importlib.import_module("weasyprint")`, injectable via `module_loader` for clean unit testing without native `libpango`).
   - Catches both `ImportError` and `OSError` (missing system Pango/HarfBuzz/GObject/Cairo shared libraries) and raises a clear `RenderError` (exit `3`, zero files written) preserving `"optional PDF backend 'weasyprint'"` plus actionable install/override guidance — never silently falling back to PyMuPDF.
   - Strict offline-only `offline_url_fetcher` blocking all network schemes (`http://`, `https://`, `ftp://`, protocol-relative `//`) while permitting guarded local `file://` font/asset URIs and inline `data:` URIs.
   - Renders full Stage 1 HTML natively (honouring CSS Paged Media `@page` margin boxes and CSS `break-inside: avoid` / `break-after: avoid` directly without running PyMuPDF's DOM pagination enforcer or PyMuPDF margin-box overlays) and passes raw bytes through `normalize_pdf_bytes(..., subset_fonts=False)` for deterministic metadata, trailer `/ID`, and verified page count.
5. Add `--pdf-backend` CLI flag participating in the 5-layer cascade (`built-in < template defaults.yaml < frontmatter < config file < CLI --pdf-backend`), and surface non-default `pdf_backend` in `--list-templates` output.
6. Implement shared batch engine (`BatchJob`, `BatchItemResult`, `BatchSummary`, `run_batch`) in `src/mdcv2pdf/pipeline.py` surfacing both `warning` (page target) and `pagination_warnings`, supporting shared or per-job configs/overrides, `--out-dir` output routing (overriding `config.output`), duplicate output-path collision detection (`ValidationError`, exit `2`), continue-on-error semantics, and aggregate exit codes (`0` / `2` / `3`).
7. Upgrade `src/mdcv2pdf/cli.py` to accept 1 or more positional `INPUT` Markdown files (`nargs="*"`) and `--out-dir PATH` while keeping single-file behavior 100% backward-compatible with all existing `v0.2.1` tests.
8. Update living `README.md` and `FAQ.md` (preserving all MVP 1, MVP 2, and MVP 2.1 sections and strict genericity checks) and add comprehensive Stage 3 automated `pytest` tests.

### Explicitly Out of Scope for MVP 3
- Interactive Textual TUI (`cv2pdf --tui` / no-arg launch), TUI batch queue widgets, Scenario 11 TUI parity tests, and cross-platform launcher/distribution bundles (Stage 4 / MVP 4).

---

## 3. Package & Optional Dependency Specification

- **Version bump:** `0.2.1` → `0.3.0` in `pyproject.toml`, `setup.py`, and `src/mdcv2pdf/__init__.py` (updating `__init__.py` docstring to reflect Stage 3 and adding `BatchJob`, `BatchItemResult`, `BatchSummary`, `run_batch` to `__all__`).
- **`requirements.txt` (Core Offline Runtime — Unchanged Dependency List):**
  - Remains strictly: `Jinja2==3.1.6`, `MarkupSafe==3.0.4`, `PyYAML==6.0.4`, `PyMuPDF==1.28.2` (plus dev `pytest==9.1.1`).
  - `weasyprint` MUST NOT appear in `requirements.txt` or core `dependencies`/`install_requires` in `pyproject.toml` / `setup.py`.
- **Optional Extra (`pyproject.toml` & `setup.py`):**
  ```toml
  [project.optional-dependencies]
  weasyprint = [
      "weasyprint>=60.0",
  ]
  ```
  (Mirror `extras_require={"weasyprint": ["weasyprint>=60.0"]}` in `setup.py`.)

---

## 4. Optional WeasyPrint Backend (`src/mdcv2pdf/pdf_renderer.py`)

### 4.1 Shared Deterministic Normalizer (`normalize_pdf_bytes`)
Extract a reusable post-processing helper used by **both** `PyMuPdfBackend` and `WeasyPrintBackend`:

```python
def normalize_pdf_bytes(
    raw_pdf_bytes: bytes,
    document: Document,
    *,
    subset_fonts: bool = False,
) -> tuple[bytes, int]:
    """Pin metadata/timestamps, clear XMP, normalize trailer /ID, and verify page count."""
```

Behaviour:
1. Open `raw_pdf_bytes` via `pymupdf.open(stream=raw_pdf_bytes, filetype="pdf")`.
2. Record initial `page_count = doc.page_count`.
3. If `subset_fonts=True`, call `doc.subset_fonts()` inside a safe `try/except Exception`.
4. Pin PDF Info metadata (`title=document.name`, `author=document.name`, `subject=document.get_metadata("subject") or ""`, `keywords=""`, `creator="mdcv2pdf"`, `producer="mdcv2pdf"`, `creationDate=_PINNED_PDF_DATE`, `modDate=_PINNED_PDF_DATE`) and call `doc.del_xml_metadata()`.
5. Serialize with `doc.tobytes(garbage=3, deflate=True, clean=True)` and normalize trailer `/ID` in place via `_normalize_pdf_ids(...)`.
6. Re-open with `pymupdf.open(stream=final_bytes, filetype="pdf")` to verify PDF structural integrity and obtain `verified_count = verify_doc.page_count`.
7. Return `(final_bytes, verified_count if verified_count else page_count)`.

> **Lessons Learned Guardrails (CRITICAL):**
> 1. **Zero-Drift DOM Pagination (`PyMuPdfBackend` only):** `PyMuPdfBackend` continues to run `_strip_at_page_blocks(...)` and `_enforce_pagination(...)` using the exact same ID-only DOM (zero injected sentinel tags) across measurement and final `DocumentWriter` render passes so 0.00 pt vertical drift and all `v0.2.1` pagination invariants remain unbroken.
> 2. **Upright Overlays (`page.wrap_contents()`, `PyMuPdfBackend` only):** `PyMuPdfBackend` continues calling `page.wrap_contents()` before `tw.write_text(page)` inside `_draw_margin_furniture(...)`, then finalizes bytes through `normalize_pdf_bytes(..., subset_fonts=True)` and returns `PdfOutput(pdf_bytes=final_bytes, page_count=page_count, backend=self.name, warnings=pagination_warnings)`.
> 3. **Native Paged Media (`WeasyPrintBackend` only):** `WeasyPrintBackend` MUST NOT strip `@page`, MUST NOT run `_enforce_pagination(...)`, and MUST NOT draw PyMuPDF `_draw_margin_furniture(...)` overlays — WeasyPrint natively honours CSS `@page` margin boxes (`@top-center` / `@bottom-center`) and CSS `break-inside: avoid` / `break-after: avoid` already declared in all 5 templates. It passes WeasyPrint's raw PDF bytes directly into `normalize_pdf_bytes(raw_pdf_bytes, document, subset_fonts=False)`.

### 4.2 Offline-Only URL Fetcher (`offline_url_fetcher`)
To guarantee Section 3.9 ("No network calls at runtime, no telemetry, no external services, no remote web fonts"):

```python
def offline_url_fetcher(url: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
    """Allow only local `file://` and inline `data:` URIs; block all network schemes."""
```

Rules:
- Parse `url` with `urllib.parse.urlsplit(url)`.
- Reject any scheme not in `{"file", "data"}` (including `http`, `https`, `ftp`, empty scheme / protocol-relative `//host`, etc.) by raising `RenderError(f"offline mode blocks remote URL fetch: {url}")`.
- For `file://` URIs:
  - Reject any non-local hostname (anything other than `""` or `"localhost"`) with `RenderError(f"offline mode blocks remote URL fetch: {url}")`.
  - Unquote `parsed.path` safely (handling POSIX paths and Windows `/C:/...` paths), guard against embedded newlines/NULs and excessive path lengths (`len >= 4096`), and wrap filesystem access in `try/except (OSError, ValueError)` per `lessons_learned.md`.
  - Verify the local file exists and is a regular file (otherwise raise `RenderError(f"offline local asset not found: {url}")`), read raw bytes locally, infer MIME type via `mimetypes.guess_type(str(local_path))[0] or "application/octet-stream"`, and return `{"string": file_bytes, "mime_type": mime_type}`.
- For `data:` URIs:
  - Parse RFC 2397 `data:[<mediatype>][;base64],<payload>` locally (splitting on the first `,`; raising `RenderError` if `,` is missing or base64 decoding fails).
  - Default `mime_type` to `"text/plain;charset=US-ASCII"` (or parsed `<mediatype>` stripped of `;base64`), decode base64 or percent-encoded bytes locally, and return `{"string": payload_bytes, "mime_type": mime_type}`.

### 4.3 `WeasyPrintBackend` Implementation & Error Diagnostics
```python
class WeasyPrintBackend:
    """Optional offline PDF backend powered by WeasyPrint (installed separately)."""

    name: str = "weasyprint"

    def __init__(
        self,
        *,
        template_name: str = "",
        module_loader: Optional[Callable[[], Any]] = None,
    ) -> None: ...
```

Behaviour:
1. Validate page geometry via `compute_page_geometry(config)` first so degenerate margins fail with `ValidationError` (exit `2`) identically across both backends.
2. Dynamically load `weasyprint` via `self._module_loader()` (defaulting to `lambda: importlib.import_module("weasyprint")`):
   - On `ImportError`: raise `RenderError` (exit `3`, zero files written):
     ```python
     f"template '{self.template_name}' requires optional PDF backend 'weasyprint', "
     "which is not installed. Install with: pip install \"mdcv2pdf[weasyprint]\" "
     "(or override with --pdf-backend pymupdf)."
     ```
   - On `OSError` (e.g., missing native `libpango`, `libharfbuzz`, `libgobject`, `libcairo` shared libraries): raise `RenderError` (exit `3`, zero files written):
     ```python
     f"template '{self.template_name}' requires optional PDF backend 'weasyprint', "
     f"but required native system libraries could not be loaded ({exc}). "
     "Install system libraries for WeasyPrint or override with --pdf-backend pymupdf."
     ```
   - Both messages preserve the exact substring `"optional PDF backend 'weasyprint'"` verified by existing `v0.2.0`/`v0.2.1` tests.
   - **Zero Silent Fallback:** NEVER silently switch to `pymupdf` or write degraded output.
3. Render the full Stage 1 HTML via `wp_module.HTML(string=html, url_fetcher=offline_url_fetcher).write_pdf()`:
   - Validate that the returned value is non-empty `bytes` (raising `RenderError` otherwise).
   - If `offline_url_fetcher` or internal validation raises `ValidationError` or `RenderError`, propagate it directly (zero files written).
   - Wrap any other WeasyPrint exception in `RenderError(f"WeasyPrint failed to render PDF: {exc}")`.
4. Normalize output via `final_bytes, page_count = normalize_pdf_bytes(raw_pdf_bytes, document, subset_fonts=False)`.
5. Return `PdfOutput(pdf_bytes=final_bytes, page_count=page_count, backend=self.name, warnings=())`.

### 4.4 Backend Dispatch (`get_pdf_backend` & `render_pdf`)
- `get_pdf_backend(name: str, template_name: str, *, weasyprint_loader: Optional[Callable[[], Any]] = None) -> PdfBackend`:
  - `"pymupdf"` → `PyMuPdfBackend()`
  - `"weasyprint"` → `WeasyPrintBackend(template_name=template_name, module_loader=weasyprint_loader)`
  - Any other value → `ValidationError(f"invalid pdf_backend '{name}': expected 'pymupdf' or 'weasyprint'")`
- `render_pdf(html: str, document: Document, config: ResolvedConfig, template_name: str, *, weasyprint_loader: Optional[Callable[[], Any]] = None) -> PdfOutput`:
  - Backward-compatible optional keyword `weasyprint_loader` forwarded to `get_pdf_backend(...)`.

---

## 5. Shared Batch Engine & CLI Batch Parity (`src/mdcv2pdf/pipeline.py`, `src/mdcv2pdf/cli.py`)

### 5.1 Shared Batch Data Models & Runner (`src/mdcv2pdf/pipeline.py`)
Designed to power both Stage 3 CLI batch mode and Stage 4 Textual TUI batch queues with 100% identical semantics, harmonized with `v0.2.1`'s `PdfRenderResult` contract:

```python
@dataclass(frozen=True)
class BatchJob:
    """Single document job inside a batch check/HTML/PDF run."""

    input_path: Path
    config_path: Optional[Path] = None
    cli_overrides: Optional[dict[str, Any]] = None
    templates_dir: Optional[Path] = None
    out_path: Optional[Path] = None
    out_dir: Optional[Path] = None


@dataclass(frozen=True)
class BatchItemResult:
    """Outcome for one document in a batch run."""

    job: BatchJob
    mode: Literal["check", "html", "pdf"]
    status: Literal["ok", "validation_error", "render_error"]
    exit_code: int
    template_name: Optional[str] = None
    section_titles: tuple[str, ...] = ()
    html_output_path: Optional[Path] = None
    pdf_output_path: Optional[Path] = None
    page_count: Optional[int] = None
    page_count_target: Optional[int] = None
    warning: Optional[str] = None
    pagination_warnings: tuple[str, ...] = ()
    error_message: Optional[str] = None
    backend: Optional[str] = None


@dataclass(frozen=True)
class BatchSummary:
    """Aggregate summary for a multi-document batch run."""

    mode: Literal["check", "html", "pdf"]
    items: tuple[BatchItemResult, ...]
    total: int
    succeeded: int
    failed: int
    warnings: int
    total_pages: int
    exit_code: int
```

```python
def run_batch(
    jobs: Sequence[BatchJob],
    *,
    mode: Literal["check", "html", "pdf"] = "pdf",
    write: bool = True,
    weasyprint_loader: Optional[Callable[[], Any]] = None,
) -> BatchSummary: ...
```

#### Output Path Resolution & `--out-dir` Rules
1. Extend `resolve_html_output_path(...)`, `resolve_pdf_output_paths(...)`, `render_document_html(...)`, and `render_document_pdf(...)` with optional `out_dir: Optional[Path] = None` (and optional `weasyprint_loader` on `render_document_pdf`):
   - Validation guard: if both `out_path` and `out_dir` are provided, raise `ValidationError("--out and --out-dir cannot be used together")`.
   - When `out_dir` is set:
     - HTML-only target: `Path(out_dir) / f"{Path(input_path).stem}.html"`
     - PDF targets: `(Path(out_dir) / f"{Path(input_path).stem}.html", Path(out_dir) / f"{Path(input_path).stem}.pdf")`
     - `--out-dir` explicitly overrides `config.output` and frontmatter `output` so shared variant configs (such as `examples/variant.yaml`, which sets `output: out/alex-morgan-cv.pdf`) work seamlessly across `cv2pdf cv.md letter.md --config variant.yaml --out-dir out/`.
   - When neither `out_path` nor `out_dir` is set: existing single-file precedence (`config.output` > `<cwd>/<stem>.html|.pdf`) remains 100% unchanged.

#### Duplicate Output-Path Collision Guard (in `run_batch`)
- Enforced when `write=True` and `mode in {"html", "pdf"}`.
- Track `claimed_outputs: dict[Path, Path]` mapping each already-written resolved output path (`path.resolve()`) to the earlier `job.input_path`.
- For each job:
  1. Run `check_document(...)` first so malformed Markdown or invalid config reports its real `file:line` `ValidationError` rather than a spurious collision error.
  2. Resolve the job's target output path(s) (`html_output_path`, and `pdf_output_path` in `pdf` mode).
  3. Check whether any resolved target (`target.resolve()`) is already in `claimed_outputs`.
     - If a collision is detected (e.g., `dir1/cv.md` and `dir2/cv.md` into the same `--out-dir`, or two files sharing the same `config.output` without `--out-dir`), fail **that job** cleanly with `status="validation_error"`, `exit_code=2`, `error_message=f"{job.input_path}: output path '{target}' collides with '{earlier}' (use distinct filenames or --out-dir)"`, writing zero files for the colliding job, preserving the earlier job's files untouched, and continuing to any remaining jobs.
  4. Render in memory and write output file(s) atomically; ONLY after writing succeeds, register the written resolved path(s) in `claimed_outputs` (so a failed earlier job that wrote zero files never falsely blocks a later job).

#### Continue-on-Error, Warning Tally & Aggregate Exit Code Rules
- Each job runs in complete isolation:
  - `ValidationError` → `BatchItemResult(status="validation_error", exit_code=2, error_message=exc.format_error(), ...)` — zero files written for that job.
  - `RenderError` → `BatchItemResult(status="render_error", exit_code=3, error_message=exc.format_error(), ...)` — zero files written for that job.
  - One failing job NEVER stops subsequent jobs in `jobs`.
- Warning tally (`BatchSummary.warnings`):
  - Per succeeded item: `(1 if item.warning else 0) + len(item.pagination_warnings)`.
  - Summed across all items so both `page_count_target` warnings and any `pagination_warnings` are accurately surfaced.
- Aggregate `BatchSummary.exit_code`:
  - `0` if `failed == 0` (including non-blocking `page_count_target` and pagination warnings).
  - `3` if any item has `exit_code == 3` (`render_error`).
  - `2` otherwise (one or more `validation_error` items, zero `render_error` items).

### 5.2 CLI Updates (`src/mdcv2pdf/cli.py`)
1. **Positional Inputs:** Change `"input"` (`nargs="?"`) to `"inputs"` with `nargs="*"` (`metavar="INPUT"`):
   - Zero inputs (without `--list-templates` / `--tui`) → `ValidationError` (exit `2`), preserving existing message (`"missing required INPUT Markdown file..."`).
   - 1 input → preserves **exact** `v0.2.1` single-file behavior & stdout/stderr formatting (100% backward-compatible with all existing tests), plus supports `--out-dir` and `--pdf-backend`.
   - 2+ inputs → invokes `run_batch(...)` with shared `--config`, `--out-dir`, `--templates-dir`, and CLI override flags.
2. **New CLI Flags:**
   - `--out-dir PATH`: Output directory for generated HTML/PDF files (ideal for batch conversion; mutually exclusive with `--out`).
   - `--pdf-backend NAME`: Override PDF rendering backend (`pymupdf` or `weasyprint`); participates in the 5-layer cascade (highest priority).
3. **CLI Flag Validation Guards (Exit Code `2`, Zero Files Written):**
   - `--out` combined with `--out-dir` → `ValidationError("--out and --out-dir cannot be used together")`.
   - `--out` combined with 2+ input files → `ValidationError("--out cannot be used with multiple input files; use --out-dir instead")`.
   - Explicitly provided `--config PATH` in multi-file batch mode: pre-validate once via `load_config_file(config_path)` before running the batch so a missing or malformed shared config fails cleanly once with `ValidationError` (exit `2`, zero files written) rather than repeating the same config error N times.
   - `--tui` → exits `2` with updated Stage 4 notice (`MVP 3 (Stage 3: Optional WeasyPrint Backend & CLI Batch)`).
   - `--version` → prints `cv2pdf 0.3.0`.
4. **`--list-templates` Enhancement:**
   - If a template's `defaults.yaml` sets a non-default `pdf_backend` (i.e., non-empty value other than `"pymupdf"`, such as `"weasyprint"`), append `, backend=<value>` in `_format_template_summary(...)` while keeping all standard PyMuPDF template summaries unchanged.
5. **Multi-File Batch Stdout/Stderr Output Format:**
   - Per document (in input order):
     - `check` ok (`stdout`): `Valid: <input_path> (Template: <template>, Sections: <s1, s2, ...>)`
     - `html` ok (`stdout`): `Wrote <html_output_path>`
     - `pdf` ok:
       - `stdout`: `Wrote <html_output_path>`
       - `stdout`: `Wrote <pdf_output_path> (<N> page|pages)`
       - if `item.warning` (`stdout`): `<input_path>: <warning>`
       - for each `pwarn` in `item.pagination_warnings` (`stderr`): `<input_path>: <pwarn>`
     - error (`stderr`): `<error_message>`
   - Final summary line on `stdout`:
     - `pdf`: `Batch summary: <succeeded>/<total> rendered (<total_pages> total <page|pages>), <warnings> warning(s), <failed> failure(s).`
     - `html`: `Batch summary: <succeeded>/<total> rendered (HTML only), <failed> failure(s).`
     - `check`: `Batch summary: <succeeded>/<total> valid, <failed> failure(s). No files written.`

---

## 6. Living Documentation Updates (`README.md` & `FAQ.md`)

**Lesson Learned Contract:** Extend — NEVER delete or overwrite — any MVP 1, MVP 2, or MVP 2.1 sections in `README.md` or `FAQ.md` (locked by `tests/test_genericity_and_docs.py`). Keep all generic docs 100% free of personal template names, personal emails, or real person/employer references.

1. **`README.md`** updates:
   - Preserve ALL existing `v0.2.1` sections intact — specifically including `Project Overview & Philosophy`, `Installation & Setup`, `Architecture Overview`, `Markdown Convention` (with inline formatting in headline & contact lines), `Configuration Schema & 5-Layer Cascade`, `Print Furniture (@page CSS & PDF Margin Boxes) & Entry-Boundary Pagination`, `Templates Collection & Adding Custom Templates`, `CLI Usage & Worked Examples`, **`Changing Fonts via CLI`**, and `Exit Codes`.
   - Update progressive delivery status to **MVP 3 (`v0.3.0`) — Stage 3: Optional WeasyPrint Fallback Backend & CLI Batch Conversion** (keeping Stage 1 and Stage 2 historical summaries intact).
   - Document optional WeasyPrint fallback backend (`pip install "mdcv2pdf[weasyprint]"`, `pdf_backend: weasyprint` in `defaults.yaml`/frontmatter/`--config`, `--pdf-backend` CLI override, zero core system library dependencies, strict offline `offline_url_fetcher`, native `@page` & CSS break support, deterministic metadata/ID normalization, and explicit exit-3 diagnostics when unavailable).
   - Document CLI multi-file batch conversion (`cv2pdf cv.md letter.md --config variant.yaml --out-dir out/`, `--out-dir`, continue-on-error semantics, duplicate output-path collision guard, batch summary line, and aggregate exit codes).
2. **`FAQ.md`** updates:
   - Preserve ALL existing `v0.2.1` entries (Q1–Q15, including Q14 entry-boundary pagination and Q15 header inline Markdown) and `Testing Procedures` intact.
   - Update Q13 to cover Stage 3 optional WeasyPrint installation (`pip install "mdcv2pdf[weasyprint]"`), missing native system library troubleshooting (`libpango`/`libharfbuzz`/`libgobject`/`libcairo`), and `--pdf-backend pymupdf` override.
   - Add troubleshooting Q&A for batch output-path collisions (`--out-dir` with identical filename stems or shared `config.output`) and `--out` vs `--out-dir` mutual exclusion.
   - Update `Current MVP Limitations` to reflect Stage 3 completion (`v0.3.0`), noting that Stage 4 (interactive Textual TUI, TUI batch queue, and cross-platform packaging) remains upcoming (preserving keywords `"Stage 2"`, `"Stage 3"`, `"Stage 4"`, `"weasyprint"`, `"pymupdf"`, `"Warning: page count"`, `"page margins exceed"`).

---

## 7. MVP 3 Acceptance Criteria & Verification Matrix

MVP 3 is complete only when all **265 untouched MVP 1 / MVP 2 / MVP 2.1 tests pass** (with `tests/test_cli.py::TestCliEndToEnd::test_version_reports_0_2_1` updated to assert `cv2pdf 0.3.0` for the version bump) PLUS new Stage 3 automated `pytest` tests verify every requirement below:

1. **Zero Core System Dependencies:**
   - `requirements.txt`, `pyproject.toml` core `dependencies`, and `setup.py` `install_requires` contain NO `weasyprint`.
   - `pyproject.toml` (`[project.optional-dependencies]`) and `setup.py` (`extras_require`) declare the optional `weasyprint` extra.
   - `cv2pdf --version` prints `cv2pdf 0.3.0`.
2. **Optional WeasyPrint Backend — Missing Package & Missing Native Library Handling:**
   - When `weasyprint` raises `ImportError` OR `OSError` (simulated missing `libpango`/`libgobject`), PDF render exits `3`, emits a clear message containing `"optional PDF backend 'weasyprint'"` plus actionable install and `--pdf-backend pymupdf` override guidance, writes zero `.html`/`.pdf` files, and NEVER silently falls back to PyMuPDF.
   - `--check` and `--html-only` still succeed (exit `0`) on templates declaring `pdf_backend: weasyprint` even when WeasyPrint is not installed.
   - Degenerate margins (`margins: 120mm`) fail with `ValidationError` (exit `2`) before backend rendering even when `pdf_backend: weasyprint` is selected.
3. **Optional WeasyPrint Backend — Mocked End-to-End Rendering, Offline Guard & Determinism:**
   - With a mocked/injected WeasyPrint module returning valid PDF bytes:
     - `WeasyPrintBackend.render()` passes full Stage 1 HTML (preserving `@page` margin boxes and CSS `break-inside: avoid` / `break-after: avoid` untouched, with zero `mdcv-pg-` pagination IDs and zero PyMuPDF margin overlays) together with `offline_url_fetcher`.
     - Normalizes metadata & `/ID` via `normalize_pdf_bytes(..., subset_fonts=False)`, returns `PdfOutput(pdf_bytes=..., page_count=..., backend="weasyprint", warnings=())`, and produces byte-identical PDFs on repeated runs.
     - `offline_url_fetcher` blocks `http://`, `https://`, `ftp://`, `//example.com/...`, and remote `file://remotehost/...` with `RenderError` (zero network calls) while permitting local `file://` font/asset files and inline `data:` URIs (base64 & percent-encoded).
4. **`--pdf-backend` CLI Flag & 5-Layer Cascade:**
   - Verified precedence: built-in (`pymupdf`) < template `defaults.yaml` < frontmatter < `--config` < CLI `--pdf-backend` (including overriding a `weasyprint` template back to `--pdf-backend pymupdf` cleanly!).
   - Invalid `--pdf-backend foo` exits `2` with zero files written.
   - `--list-templates` displays `, backend=weasyprint` for custom templates declaring `pdf_backend: weasyprint` while keeping built-in PyMuPDF template lines unchanged.
5. **CLI Batch Mode — Happy Path (`pdf`, `html-only`, `check`):**
   - `cv2pdf examples/alex-morgan-cv.md examples/alex-morgan-letter.md --config examples/variant.yaml --out-dir <tmp>/out` writes `out/alex-morgan-cv.html`, `out/alex-morgan-cv.pdf`, `out/alex-morgan-letter.html`, `out/alex-morgan-letter.pdf` (overriding `variant.yaml`'s single `output:` cleanly!), reports per-file page counts, prints final `Batch summary: 2/2 rendered (<N> total pages), 0 warning(s), 0 failure(s).`, and exits `0`.
   - Batch `--html-only` writes `.html` files only and exits `0`.
   - Batch `--check` validates all files, writes zero files, prints batch summary, and exits `0`.
   - Single-file `--out-dir` works cleanly for both PDF and `--html-only` modes.
6. **CLI Batch Mode — Continue-on-Error, Warnings & Aggregate Exit Codes:**
   - Batch with `[valid1.md, malformed.md, valid2.md]` renders `valid1.md` and `valid2.md` completely, reports `malformed.md:<line>: ...` to `stderr`, writes zero files for `malformed.md`, prints summary (`2/3 rendered ... 1 failure(s)`), and exits `2`.
   - Batch with `[valid1.md, weasyprint_tpl_doc.md, valid2.md]` renders `valid1.md` and `valid2.md`, reports `RenderError` for the missing backend doc, writes zero files for it, and exits `3`.
   - Batch with both a `ValidationError` (2) and a `RenderError` (3) exits `3`.
   - Batch where one document exceeds `page_count_target` prints `<input>: Warning: page count ...` to `stdout`, increments summary warning count, and still exits `0` when all documents succeed; any `pagination_warnings` are surfaced on `BatchItemResult.pagination_warnings`, printed to `stderr`, and included in the summary warning count.
7. **CLI Batch Mode — Collision & Flag Guards:**
   - `--out` with 2+ inputs exits `2` with clear error and zero files written.
   - `--out` combined with `--out-dir` exits `2` with clear error and zero files written.
   - Missing or malformed shared `--config` in multi-file batch mode fails once with exit `2` and zero files written.
   - Two inputs with identical stems (`dir1/cv.md` and `dir2/cv.md`) into the same `--out-dir` render the first cleanly and report a collision `ValidationError` (exit `2`) for the second without overwriting the first.
8. **Shared `run_batch(...)` API Parity (Stage 4 Readiness):**
   - Direct unit tests of `run_batch([BatchJob(cv, config_path=cfg1), BatchJob(letter, cli_overrides={"template": "letter"})])` verify per-job independent configs/overrides, per-job warning/pagination-warning fields, and byte-identical output compared to equivalent CLI invocations.
9. **Regression, `v0.2.1` Invariants, Genericity & Docs Verification:**
   - All `v0.2.1` pagination, header inline Markdown, and single-line entry-heading tests (`tests/test_feedback_fixes_v021.py`) pass 100% untouched.
   - `README.md` (including `Changing Fonts via CLI`), `FAQ.md`, and `tests/test_genericity_and_docs.py` pass with zero regressions.

---

## 8. Future MVP Roadmap (High-Level Placeholder Only)

> MVP 4 will be designed and spec'd only after MVP 3 (`v0.3.0`) is verified and released.

- **MVP 4 (`v0.4.0` — Stage 4: Textual TUI, Batch Queue & Cross-Platform Packaging):**
  Build the interactive Textual TUI (`cv2pdf --tui` and no-arg launch) powered directly by the shared `pipeline.py` (`check_document`, `render_document_html`, `render_document_pdf`, `run_batch`) with single-file and multi-file batch queue workflows, automated Textual Pilot CLI-vs-TUI parity tests (Scenario 11), cross-platform distribution packaging (`dist/`, wheel/sdist/portable zip, launchers), full documentation, and final release.
