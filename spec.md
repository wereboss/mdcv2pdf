# Specification: `mdcv2pdf` (`cv2pdf`) — MVP 3 (Stage 3: Optional WeasyPrint Backend & CLI Batch Conversion)

- **Target Release:** `v0.3.0`
- **Authoritative Directive:** [`md-cv-to-pdf-requirement-directive.md`](file:///workspace/md-cv-to-pdf-requirement-directive.md) (Section 10.1 CLI Batch Parity, Section 10.3 Stage 3, Section 11.2 Margin-Box Fallback)
- **Delivery Stage:** Stage 3 of 4 (Section 10.3 Progressive Rendering Approach — Optional Fallback Backend & CLI Batch)

---

## 1. Current Baseline (`v0.1.0` + `v0.2.0`)

Both **MVP 1 (`v0.1.0` — Stage 1: HTML First)** and **MVP 2 (`v0.2.0` — Stage 2: PyMuPDF Offline PDF Rendering)** are tagged, pushed, and published on `wereboss/mdcv2pdf` with **222 passing automated tests** (`pytest`: 222 passed, 0 failed).

### Established & Verified Capabilities in `v0.2.0`
- **Stage 1 (`v0.1.0`) Core:**
  - Typed dataclass models (`models.py`), single-pass inline Markdown renderer/validator (`inline.py`), YAML frontmatter + Hybrid Form 1/Form 2 Markdown parser (`parser.py`), strict `file:line` validator (`validator.py`, `errors.py`), two-phase 5-layer configuration cascade (`config.py`), zero-code template discovery (`templates.py`), Jinja2 HTML renderer + `@page` CSS margin-box print furniture (`renderer.py`), and 5 templates (`classic`, `modern`, `compact`, `letter`, `srinath`).
- **Stage 2 (`v0.2.0`) Core:**
  - Pinned `PyMuPDF==1.28.2` (`pymupdf.Story`) offline deterministic PDF renderer (`pdf_renderer.py`), `PdfBackend` protocol & `pdf_backend` config key (default `"pymupdf"`), exact CSS-to-PDF point geometry, local `.ttf`/`.otf` font embedding via `pymupdf.Archive`, CSS 2.1 print-safe layouts across all 5 templates, upright `page.wrap_contents()` PDF margin-box print furniture, byte-identical deterministic PDF output (`creationDate`/`modDate`/XMP/`/ID` normalized), intermediate `.html` + `.pdf` atomic writes, exact page-count reporting, non-blocking `page_count_target` warnings, and end-to-end verification of Scenarios 1–10.
- **Living Documentation Contracts (MUST be preserved untouched alongside new MVP 3 content):**
  - `README.md` (all MVP 1 & MVP 2 required headings, CLI flags, template extension contract, PyMuPDF rendering, determinism, and print furniture).
  - `FAQ.md` (all MVP 1 & MVP 2 troubleshooting sections, testing procedures, and progressive stage limitations).
  - Strict genericity rules locked by `tests/test_genericity_and_docs.py`.

---

## 2. MVP 3 Scope & Objectives

MVP 3 delivers **Stage 3** of the progressive rendering plan:
1. An **optional, zero-core-dependency WeasyPrint PDF backend** (`WeasyPrintBackend`) that templates or users can opt into via `pdf_backend: weasyprint` (`defaults.yaml`, frontmatter, `--config`, or `--pdf-backend`), strictly enforcing offline operation and reporting explicit diagnostics when the optional dependency or its native libraries are absent—never silently degrading.
2. A **shared, reusable batch conversion engine** (`BatchJob`, `BatchItemResult`, `BatchSummary`, `run_batch`) in `src/mdcv2pdf/pipeline.py` exposed through **multi-file CLI batch mode** (`cv2pdf cv.md letter.md [--config variant.yaml] [--out-dir out/]`), establishing the exact backend that MVP 4's Textual TUI will invoke for 100% CLI-vs-TUI parity.

### In Scope for MVP 3
1. Bump package version to `0.3.0` (`pyproject.toml`, `setup.py`, `src/mdcv2pdf/__init__.py`).
2. Keep `requirements.txt` 100% free of `weasyprint` and OS/system libraries; declare optional extra `weasyprint` in `pyproject.toml` (`[project.optional-dependencies]`) and `setup.py` (`extras_require`) only.
3. Extract shared deterministic PDF normalization helper `normalize_pdf_bytes(...)` in `src/mdcv2pdf/pdf_renderer.py` used by both `PyMuPdfBackend` and `WeasyPrintBackend`.
4. Implement `WeasyPrintBackend` in `src/mdcv2pdf/pdf_renderer.py`:
   - Lazy dynamic import (`importlib.import_module("weasyprint")`, injectable for clean unit testing without native `libpango`).
   - Catches both `ImportError` and `OSError` (missing system Pango/HarfBuzz/GObject/Cairo shared libraries) and raises a clear `RenderError` (exit `3`, zero files written) preserving `"optional PDF backend 'weasyprint'"` plus actionable install guidance—never falling back silently.
   - Strict offline-only `url_fetcher` blocking all network schemes (`http://`, `https://`, `ftp://`, protocol-relative `//`) while permitting local `file://` font/asset URIs and `data:` URIs.
   - Renders full Stage 1 HTML natively (preserving CSS `@page` `@top-center`/`@bottom-center` margin boxes without double-drawing PyMuPDF overlays) and passes raw bytes through `normalize_pdf_bytes(...)` for deterministic metadata, trailer `/ID`, and verified page count.
5. Add `--pdf-backend` CLI flag participating in the 5-layer cascade (`built-in < template defaults.yaml < frontmatter < config file < CLI --pdf-backend`), and surface non-default `pdf_backend` in `--list-templates` output.
6. Implement shared batch engine (`BatchJob`, `BatchItemResult`, `BatchSummary`, `run_batch`) in `src/mdcv2pdf/pipeline.py` with continue-on-error semantics, `--out-dir` output routing, and duplicate output-path collision protection.
7. Upgrade `src/mdcv2pdf/cli.py` to accept 1 or more positional `INPUT` Markdown files (`nargs="*"`) and `--out-dir PATH` while keeping single-file behavior 100% backward-compatible with all 222 existing tests.
8. Update living `README.md` and `FAQ.md` (preserving all MVP 1 & MVP 2 contracts and genericity checks) and add comprehensive Stage 3 automated `pytest` tests.

### Explicitly Out of Scope for MVP 3
- Interactive Textual TUI (`cv2pdf --tui` / no-arg launch), TUI batch queue widgets, Scenario 11 TUI parity tests, and cross-platform launcher/distribution bundles (Stage 4 / MVP 4).

---

## 3. Package & Optional Dependency Specification

- **Version bump:** `0.2.0` → `0.3.0` in `pyproject.toml`, `setup.py`, and `src/mdcv2pdf/__init__.py`.
- **`requirements.txt` (Core Offline Runtime — Unchanged Dependency List):**
  - Remains strictly: `Jinja2==3.1.6`, `MarkupSafe==3.0.4`, `PyYAML==6.0.4`, `PyMuPDF==1.28.2` (plus dev `pytest==9.1.1`).
  - `weasyprint` MUST NOT appear in `requirements.txt` or core `dependencies` in `pyproject.toml` / `setup.py`.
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
2. If `subset_fonts=True`, call `doc.subset_fonts()` inside a safe `try/except`.
3. Pin PDF Info metadata (`title=document.name`, `author=document.name`, `subject=document.get_metadata("subject") or ""`, `keywords=""`, `creator="mdcv2pdf"`, `producer="mdcv2pdf"`, `creationDate=_PINNED_PDF_DATE`, `modDate=_PINNED_PDF_DATE`) and call `doc.del_xml_metadata()`.
4. Serialize with `doc.tobytes(garbage=3, deflate=True, clean=True)` and normalize trailer `/ID` in place via `_normalize_pdf_ids(...)`.
5. Re-open with `pymupdf.open(stream=final_bytes, filetype="pdf")` to verify PDF structural integrity and obtain the exact `page_count`.
6. Return `(final_bytes, page_count)`.

> **Lesson Learned Reminder (`page.wrap_contents()`):** `PyMuPdfBackend` continues calling `page.wrap_contents()` before `_draw_margin_furniture` overlays, then calls `normalize_pdf_bytes(..., subset_fonts=True)`. `WeasyPrintBackend` does **not** draw PyMuPDF margin furniture (WeasyPrint renders CSS `@page` `@top-center`/`@bottom-center` natively) and calls `normalize_pdf_bytes(raw_bytes, document, subset_fonts=False)`.

### 4.2 Offline-Only URL Fetcher (`offline_url_fetcher`)
To guarantee Section 3.9 ("No network calls at runtime, no telemetry, no external services, no remote web fonts"):

```python
def offline_url_fetcher(url: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
    """Allow only local `file://` and inline `data:` URIs; block all network schemes."""
```

Rules:
- Parse `url` with `urllib.parse.urlsplit(url)`.
- Reject any scheme not in `{"file", "data"}` (including `http`, `https`, `ftp`, empty scheme with `//host`, etc.) by raising `RenderError(f"offline mode blocks remote URL fetch: {url}")`.
- For `file://` URIs: convert URI to local filesystem `Path` (safely unquoting and rejecting non-local hostnames other than `""` / `"localhost"`), guard with length/newline checks and `try/except (OSError, ValueError)` per `lessons_learned.md`, verify file exists, read bytes locally, and return `{"string": file_bytes, "mime_type": guessed_mime}` (or delegate to local reading directly without any network socket).
- For `data:` URIs: decode base64/URL-encoded inline payload locally and return `{"string": payload_bytes, "mime_type": mime_type}`.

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
1. Validate page geometry via `compute_page_geometry(config)` first so degenerate margins still fail with `ValidationError` (exit `2`) consistently across backends.
2. Dynamically load `weasyprint` via `self._module_loader()` (defaulting to `importlib.import_module("weasyprint")`).
   - On `ImportError`: raise `RenderError` (exit `3`, zero files written):
     `f"template '{self.template_name}' requires optional PDF backend 'weasyprint', which is not installed. Install with: pip install \"mdcv2pdf[weasyprint]\" (or override with --pdf-backend pymupdf)."`
   - On `OSError` (e.g., missing native `libpango`, `libharfbuzz`, `libgobject`, `libcairo` shared libraries): raise `RenderError` (exit `3`, zero files written):
     `f"template '{self.template_name}' requires optional PDF backend 'weasyprint', but required native system libraries could not be loaded ({exc}). Install system libraries for WeasyPrint or override with --pdf-backend pymupdf."`
   - **Zero Silent Fallback:** NEVER silently switch to `pymupdf` or write degraded output.
3. Render HTML via `wp_module.HTML(string=html, url_fetcher=offline_url_fetcher).write_pdf()`.
   - If `offline_url_fetcher` raises `RenderError`, propagate it directly (exit `3`, zero files written).
   - Wrap any other WeasyPrint exception in `RenderError(f"WeasyPrint failed to render PDF: {exc}")`.
4. Normalize output with `normalize_pdf_bytes(raw_pdf_bytes, document, subset_fonts=False)`.
5. Return `PdfOutput(pdf_bytes=final_bytes, page_count=page_count, backend="weasyprint")`.

### 4.4 Backend Dispatch (`get_pdf_backend`)
- `get_pdf_backend(name: str, template_name: str, *, weasyprint_loader: Optional[Callable[[], Any]] = None) -> PdfBackend`:
  - `"pymupdf"` → `PyMuPdfBackend()`
  - `"weasyprint"` → `WeasyPrintBackend(template_name=template_name, module_loader=weasyprint_loader)`
  - Any other value → `ValidationError(f"invalid pdf_backend '{name}': expected 'pymupdf' or 'weasyprint'")`

---

## 5. Shared Batch Engine & CLI Batch Parity (`src/mdcv2pdf/pipeline.py`, `src/mdcv2pdf/cli.py`)

### 5.1 Shared Batch Data Models & Runner (`src/mdcv2pdf/pipeline.py`)
Designed to power both Stage 3 CLI batch mode and Stage 4 Textual TUI batch queues with 100% identical semantics:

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

`run_batch(jobs: Sequence[BatchJob], *, mode: Literal["check", "html", "pdf"] = "pdf", write: bool = True) -> BatchSummary`:

#### Output Path & Collision Rules
1. Extend `resolve_html_output_path(...)` and `resolve_pdf_output_paths(...)` with optional `out_dir: Optional[Path] = None`:
   - Validation guard: if both `out_path` and `out_dir` are provided, raise `ValidationError("--out and --out-dir cannot be used together")`.
   - When `out_dir` is set:
     - HTML-only target: `Path(out_dir) / f"{Path(input_path).stem}.html"`
     - PDF targets: `(Path(out_dir) / f"{Path(input_path).stem}.html", Path(out_dir) / f"{Path(input_path).stem}.pdf")`
     - `--out-dir` explicitly overrides `config.output` and frontmatter `output` so shared variant configs (like `examples/variant.yaml` which defines `output: out/alex-morgan-cv.pdf`) work seamlessly across `cv2pdf cv.md letter.md --config variant.yaml --out-dir out/`!
   - When neither `out_path` nor `out_dir` is set: existing single-file precedence (`config.output` > `<cwd>/<stem>.html|.pdf`) remains unchanged.
2. **Duplicate Output Collision Guard (in `run_batch` when `write=True` and `mode in {"html", "pdf"}`):**
   - Track `claimed_outputs: dict[Path, Path]` mapping resolved target paths (`path.resolve()`) to the earlier `job.input_path`.
   - Before writing a job's outputs (and after `check_document` + in-memory render succeed), check whether any of its target output paths (`html_output_path`, `pdf_output_path`) is already in `claimed_outputs`.
   - If a collision is detected (e.g., `dir1/cv.md` and `dir2/cv.md` into the same `--out-dir`, or shared `config.output` without `--out-dir`), fail **that job** cleanly with `status="validation_error"`, `exit_code=2`, `error_message=f"{job.input_path}: output path '{target}' collides with '{earlier}' (use distinct filenames or --out-dir)"`, writing zero files for the colliding job and continuing to any remaining jobs!

#### Continue-on-Error & Aggregate Exit Code Rules
- Each job runs in isolation:
  - `ValidationError` → `BatchItemResult(status="validation_error", exit_code=2, error_message=exc.format_error(), ...)` — zero files written for that job.
  - `RenderError` → `BatchItemResult(status="render_error", exit_code=3, error_message=exc.format_error(), ...)` — zero files written for that job.
  - One failing job NEVER stops subsequent jobs in `jobs`.
- Aggregate `BatchSummary.exit_code`:
  - `0` if `failed == 0` (including non-blocking `page_count_target` warnings).
  - `3` if any item has `exit_code == 3` (`render_error`).
  - `2` otherwise (one or more `validation_error` items, zero `render_error` items).

### 5.2 CLI Updates (`src/mdcv2pdf/cli.py`)
1. **Positional Inputs:** Change `"input"` to `"inputs"` with `nargs="*"` (`metavar="INPUT"`):
   - Zero inputs (without `--list-templates` / `--tui`) → `ValidationError` (exit `2`), preserving existing MVP 1/MVP 2 message (`"missing required INPUT Markdown file..."`).
   - 1 input → preserves **exact** MVP 1/MVP 2 single-file behavior & stdout/stderr formatting (100% backward-compatible with all 222 tests), plus supports `--out-dir` and `--pdf-backend`.
   - 2+ inputs → invokes `run_batch(...)` with shared `--config`, `--out-dir`, `--templates-dir`, and CLI override flags.
2. **New CLI Flags:**
   - `--out-dir PATH`: Output directory for generated HTML/PDF files (ideal for batch conversion; mutually exclusive with `--out`).
   - `--pdf-backend NAME`: Override PDF rendering backend (`pymupdf` or `weasyprint`); participates in the 5-layer cascade (highest priority).
3. **CLI Flag Validation Guards (Exit Code `2`, Zero Files Written):**
   - `--out` combined with `--out-dir` → `ValidationError("--out and --out-dir cannot be used together")`.
   - `--out` combined with 2+ input files → `ValidationError("--out cannot be used with multiple input files; use --out-dir instead")`.
   - Explicitly provided `--config PATH` that does not exist or is invalid YAML/JSON → fail cleanly with `ValidationError` (exit `2`, zero files written) rather than repeating the same missing-config error N times.
   - `--tui` → exits `2` with updated Stage 4 notice (`MVP 3 (Stage 3: Optional WeasyPrint Backend & CLI Batch)`).
   - `--version` → prints `cv2pdf 0.3.0`.
4. **`--list-templates` Enhancement:**
   - If a template's `defaults.yaml` sets a non-default `pdf_backend` (e.g., `weasyprint`), include `, backend=<value>` in `_format_template_summary(...)` while keeping standard PyMuPDF template summaries concise and compatible.
5. **Multi-File Batch Stdout/Stderr Output Format:**
   - Per document (in input order):
     - `check` ok: `Valid: <input_path> (Template: <template>, Sections: <s1, s2, ...>)`
     - `html` ok: `Wrote <html_output_path>`
     - `pdf` ok: `Wrote <html_output_path>` + `Wrote <pdf_output_path> (<N> page|pages)` + (if warning: `<input_path>: <warning>`)
     - error: `<error_message>` written to `stderr`
   - Final summary line on `stdout`:
     - `pdf`: `Batch summary: <succeeded>/<total> rendered (<total_pages> total <page|pages>), <warnings> warning(s), <failed> failure(s).`
     - `html`: `Batch summary: <succeeded>/<total> rendered (HTML only), <failed> failure(s).`
     - `check`: `Batch summary: <succeeded>/<total> valid, <failed> failure(s). No files written.`

---

## 6. Living Documentation Updates (`README.md` & `FAQ.md`)

**Lesson Learned Contract:** Extend—NEVER delete or overwrite—any MVP 1 or MVP 2 sections in `README.md` or `FAQ.md` (locked by `tests/test_genericity_and_docs.py`). Keep all generic docs free of personal template names or personal URLs/emails.

1. **`README.md`** updates:
   - Preserve all MVP 1 & MVP 2 sections intact.
   - Document optional WeasyPrint fallback backend (`pip install "mdcv2pdf[weasyprint]"`, `pdf_backend: weasyprint` in `defaults.yaml`/config/frontmatter, `--pdf-backend` CLI flag, zero core system library dependencies, strict offline `url_fetcher`, explicit exit-3 error when unavailable).
   - Document CLI multi-file batch conversion (`cv2pdf cv.md letter.md --config variant.yaml --out-dir out/`, `--out-dir`, continue-on-error semantics, collision protection, batch summary, and aggregate exit codes).
2. **`FAQ.md`** updates:
   - Preserve all MVP 1 & MVP 2 sections intact.
   - Add troubleshooting for WeasyPrint optional installation/missing native libraries (`libpango`/`libgobject`) and batch output-path collisions.
   - Update `Current MVP Limitations` to reflect Stage 3 completion (Stage 4 interactive Textual TUI, TUI batch queue, and cross-platform launcher packaging remain upcoming).

---

## 7. MVP 3 Acceptance Criteria & Verification Matrix

MVP 3 is complete only when all **222 existing MVP 1 & MVP 2 tests pass untouched** PLUS new Stage 3 automated `pytest` tests verify every requirement below:

1. **Zero Core System Dependencies:**
   - `requirements.txt` and `pyproject.toml` core `dependencies` contain NO `weasyprint`.
   - `pyproject.toml` and `setup.py` declare the optional `weasyprint` extra.
2. **Optional WeasyPrint Backend — Missing Package & Missing Native Library Handling:**
   - When `weasyprint` raises `ImportError` OR `OSError` (simulated missing `libpango`/`libgobject`), PDF render exits `3`, emits a clear message containing `"optional PDF backend 'weasyprint'"` + actionable install/override guidance, writes zero `.html`/`.pdf` files, and never silently falls back to PyMuPDF.
   - `--check` and `--html-only` still succeed (exit `0`) on templates declaring `pdf_backend: weasyprint` even when WeasyPrint is not installed.
3. **Optional WeasyPrint Backend — Mocked End-to-End Rendering, Offline Guard & Determinism:**
   - With a mocked/injected WeasyPrint module returning valid PDF bytes:
     - `WeasyPrintBackend.render()` passes full HTML (including `@page` margin boxes) and `offline_url_fetcher`, does NOT double-draw PyMuPDF margin furniture, normalizes metadata & `/ID` via `normalize_pdf_bytes(...)`, returns exact `page_count` and `backend="weasyprint"`, and produces byte-identical PDFs on repeated runs.
     - `offline_url_fetcher` blocks `http://`, `https://`, `ftp://`, and `//example.com/...` with `RenderError` (zero network calls) while allowing local `file://` font files and `data:` URIs.
4. **`--pdf-backend` CLI Flag & 5-Layer Cascade:**
   - Verified precedence: built-in (`pymupdf`) < template `defaults.yaml` < frontmatter < `--config` < CLI `--pdf-backend` (including overriding a `weasyprint` template back to `--pdf-backend pymupdf` cleanly!).
   - Invalid `--pdf-backend foo` exits `2` with zero files written.
   - `--list-templates` displays `backend=weasyprint` for custom templates declaring `pdf_backend: weasyprint`.
5. **CLI Batch Mode — Happy Path (`pdf`, `html-only`, `check`):**
   - `cv2pdf examples/alex-morgan-cv.md examples/alex-morgan-letter.md --config examples/variant.yaml --out-dir <tmp>/out` writes `out/alex-morgan-cv.html`, `out/alex-morgan-cv.pdf`, `out/alex-morgan-letter.html`, `out/alex-morgan-letter.pdf` (overriding `variant.yaml`'s single `output:` cleanly!), reports per-file page counts, prints final `Batch summary: 2/2 rendered (...), 0 warning(s), 0 failure(s).`, and exits `0`.
   - Batch `--html-only` writes `.html` files only and exits `0`.
   - Batch `--check` validates all files, writes zero files, prints batch summary, and exits `0`.
   - Single-file `--out-dir` works cleanly as well.
6. **CLI Batch Mode — Continue-on-Error & Aggregate Exit Codes:**
   - Batch with `[valid1.md, malformed.md, valid2.md]` renders `valid1.md` and `valid2.md` completely, reports `malformed.md:<line>: ...` to `stderr`, writes zero files for `malformed.md`, prints summary (`2/3 rendered ... 1 failure(s)`), and exits `2`.
   - Batch with `[valid1.md, weasyprint_tpl_doc.md, valid2.md]` renders `valid1.md` and `valid2.md`, reports `RenderError` for the missing backend doc, writes zero files for it, and exits `3`.
   - Batch with both a `ValidationError` (2) and a `RenderError` (3) exits `3`.
   - Batch where one document exceeds `page_count_target` prints its warning, increments summary warning count, and still exits `0` when all documents succeed.
7. **CLI Batch Mode — Collision & Flag Guards:**
   - `--out` with 2+ inputs exits `2` with clear error and zero files written.
   - `--out` combined with `--out-dir` exits `2` with clear error and zero files written.
   - Two inputs with identical stems (`dir1/cv.md` and `dir2/cv.md`) into the same `--out-dir` render the first cleanly and report a collision `ValidationError` (exit `2`) for the second without overwriting the first!
8. **Shared `run_batch(...)` API Parity (Stage 4 Readiness):**
   - Direct unit tests of `run_batch([BatchJob(cv, config_path=cfg1), BatchJob(letter, cli_overrides={"template": "letter"})])` verify per-job independent configs/overrides and identical output bytes to equivalent CLI invocations.
9. **Regression, Genericity & Docs Verification:**
   - All 222 MVP 1 + MVP 2 tests pass untouched.
   - `README.md`, `FAQ.md`, and genericity checks pass with zero regressions.

---

## 8. Future MVP Roadmap (High-Level Placeholder Only)

> MVP 4 will be designed and spec'd only after MVP 3 (`v0.3.0`) is verified and released.

- **MVP 4 (`v0.4.0` — Stage 4: Textual TUI, Batch Queue & Cross-Platform Packaging):**
  Build the interactive Textual TUI (`cv2pdf --tui` and no-arg launch) powered directly by the shared `pipeline.py` (`check_document`, `render_document_html`, `render_document_pdf`, `run_batch`) with single-file and multi-file batch queue workflows, automated Textual Pilot CLI-vs-TUI parity tests (Scenario 11), cross-platform distribution packaging (`dist/`, wheel/sdist/portable zip, launchers), full documentation, and final release.
