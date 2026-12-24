# Specification: `mdcv2pdf` (`cv2pdf`) — MVP 3 (Quick Batch Handling: Wildcards, Folders & Folder Output Routing)

- **Target Release:** `v0.3.0`
- **Previous Baseline:** `v0.2.2` (266 passing automated tests)
- **Authoritative Directive:** [`md-cv-to-pdf-requirement-directive.md`](md-cv-to-pdf-requirement-directive.md) (Section 10.1 CLI Batch Parity & Progressive Stage 3 Batch Delivery)
- **Delivery Stage:** Stage 3 — Quick Batch Handling (Wildcards, Folders & Folder Output Routing)

---

## 1. Current Baseline (`v0.1.0` + `v0.2.0` + `v0.2.1` + `v0.2.2`)

**MVP 1 (`v0.1.0` — HTML First)**, **MVP 2 (`v0.2.0` — PyMuPDF Offline PDF Rendering)**, **MVP 2.1 (`v0.2.1` — Pagination, Header Inline Markdown & Single-Line Entry Heading Polish)**, and **MVP 2.2 (`v0.2.2` — Standalone Packaging, Cross-Platform Launchers & Bulletproof PDF `/ID` Determinism)** are tagged, pushed, and published on the public repository `wereboss/mdcv2pdf` with **266 passing automated tests** (`pytest`: 266 passed, 0 failed across `tests/test_parser.py`, `tests/test_config.py`, `tests/test_renderer.py`, `tests/test_pdf_renderer.py`, `tests/test_scenarios_e2e.py`, `tests/test_cli.py`, `tests/test_genericity_and_docs.py`, and `tests/test_feedback_fixes_v021.py`).

### Established & Verified Capabilities in `v0.2.2` (MUST Remain 100% Intact)
- **Stage 1 (`v0.1.0`) Core:**
  - Immutable typed dataclass models (`src/mdcv2pdf/models.py`), single-pass inline Markdown renderer/validator (`src/mdcv2pdf/inline.py`), YAML frontmatter + Hybrid Form 1/Form 2 Markdown parser (`src/mdcv2pdf/parser.py`), strict `file:line` validator (`src/mdcv2pdf/validator.py`, `src/mdcv2pdf/errors.py`), two-phase 5-layer configuration cascade (`src/mdcv2pdf/config.py`), zero-code template discovery (`src/mdcv2pdf/templates.py`), Jinja2 HTML renderer + `@page` CSS margin-box print furniture (`src/mdcv2pdf/renderer.py`), and all 5 built-in templates (`classic`, `modern`, `compact`, `letter`, plus the 5th built-in single-column CV template).
- **Stage 2 (`v0.2.0`) Core:**
  - Pinned `PyMuPDF==1.28.2` (`pymupdf.Story`) offline deterministic PDF renderer (`src/mdcv2pdf/pdf_renderer.py`), `PdfBackend` protocol & `pdf_backend` config key (default `"pymupdf"`, clean exit-3 `RenderError` when `"weasyprint"` is configured), exact CSS-to-PDF point geometry (`compute_page_geometry`), local `.ttf`/`.otf` font embedding via `pymupdf.Archive`, CSS 2.1 print-safe layouts across all 5 templates, upright `page.wrap_contents()` PDF margin-box print furniture (`_draw_margin_furniture`), intermediate `.html` + `.pdf` atomic writes, exact page-count reporting, non-blocking `page_count_target` warnings, and end-to-end verification of Scenarios 1–10.
- **Stage 2 Polish (`v0.2.1`) Contracts:**
  - **Entry Grouping & CSS Paged Media Rules:** `EntryGroup`, `GroupedSectionBlock`, and `Section.grouped_blocks` in `src/mdcv2pdf/models.py` pair each `Entry` with its immediately following non-`Entry` child blocks in exact document order; all 5 templates wrap entries in `<div class="entry-group">` with CSS break rules.
  - **Zero-Drift PyMuPDF `Story` Pagination Enforcer:** `_PaginationInstrumentor` / `_enforce_pagination` in `src/mdcv2pdf/pdf_renderer.py` instruments an in-memory HTML copy with `id` attributes only (zero injected sentinel DOM tags → 0.00 pt vertical drift between measurement and final render), keeps one-page entries intact, prevents orphaned `<h2>` and `.entry-heading`, breaks oversized (>1-page) entries strictly between `<li>` bullets without repeating headings, never mutates on-disk intermediate `.html`, and surfaces pass-limit warnings through `PdfOutput.warnings: tuple[str, ...]` and `PdfRenderResult.pagination_warnings: tuple[str, ...]`.
  - **Header Inline Markdown & Single-Line Entry Headings:** `Header.headline_html` / `Header.contact_line_htmls` render and validate inline Markdown with exact 1-indexed `file:line` errors; all CV templates render entry headings and dates on one aligned top line with zero template-injected punctuation.
- **Standalone Distribution & Determinism Hardening (`v0.2.2`) Contracts:**
  - **Bulletproof Trailer `/ID` Normalization:** `_scan_pdf_id_span` and `_normalize_pdf_ids` in `src/mdcv2pdf/pdf_renderer.py` parse both `<hex>` and `(...)` PDF literal strings inside the trailer `/ID[...]` array so repeated runs are 100% byte-identical regardless of MuPDF's random encoding choice.
  - **Standalone Wheel & Cross-Platform Packaging:** `BuildPyWithTemplates` in `setup.py` + `MANIFEST.in` bundle `templates/` directly inside the wheel (`mdcv2pdf-<version>-py3-none-any.whl`); `install.sh`, `launch.sh`, `launch.bat`, `launch.ps1`, and `scripts/package_dist.py` produce reproducible wheel, sdist, and portable ZIP bundles in `dist/`.
- **Living Documentation Contracts:**
  - `README.md`: all `v0.1.0`–`v0.2.2` sections — including cross-machine installation options (`pipx`, wheel, portable ZIP, editable dev install), `Architecture Overview`, `Markdown Convention`, `Configuration Schema`, `Print Furniture (@page CSS & PDF Margin Boxes) & Entry-Boundary Pagination`, `Templates Collection & Adding Custom Templates`, `CLI Usage & Worked Examples`, `Changing Fonts via CLI`, and `Exit Codes`.
  - `FAQ.md`: all existing troubleshooting entries (Q1–Q15), `Testing Procedures`, and `Current MVP Limitations`.
  - Strict genericity & hygiene rules enforced by `tests/test_genericity_and_docs.py`.

---

## 2. MVP 3 Scope & Objectives

MVP 3 delivers focused **Quick Batch Handling** on top of `v0.2.2`, allowing users to convert single files, multiple files, quoted or shell-expanded wildcards, or entire folders with intuitive output folder routing — backed by a clean, reusable batch engine in `src/mdcv2pdf/pipeline.py` ready for MVP 4's Textual TUI.

### In Scope for MVP 3
1. **Flexible Batch Input Resolution (`ResolvedInputs`, `resolve_input_paths` in `src/mdcv2pdf/pipeline.py`):**
   - Accept 1 or more positional `INPUT` arguments (`nargs="*"`), supporting single `.md` files, multiple explicit files (including shell-expanded globs), quoted/unexpanded glob patterns (`"applications/*.md"`, `"docs/**/*.md"`), directory paths (`applications/`, `dir1/ dir2/`), and mixed combinations (`applications/ extra.md`).
   - Deterministic sorting, path deduplication preserving first-seen order, clear `ValidationError` diagnostics on empty directories or unmatched globs, and exact `is_batch_mode` tracking.
2. **Intuitive Output Routing (`--out` and `--out-dir`):**
   - Single explicit file preserves 100% of `v0.2.2` backward-compatible behavior while additionally supporting `--out <folder>/` (trailing separator or existing directory) and `--out-dir <folder>`.
   - Batch mode defaults to writing each document into **its own source folder** (`<input.parent>/<input.stem>.{html,pdf}`), overriding any single-file `config.output` so batch documents never collide.
   - Batch mode `--out <folder>` (existing dir, trailing separator, or non-`.pdf`/`.html`/`.htm` path) and `--out-dir <folder>` auto-create the destination folder and write `<folder>/<input.stem>.{html,pdf}` for every document, while rejecting explicit file paths like `--out combined.pdf` with a clear `ValidationError` (exit `2`, zero files written).
3. **Shared Batch Engine (`BatchJob`, `BatchItemResult`, `BatchSummary`, `run_batch` in `src/mdcv2pdf/pipeline.py`):**
   - Supports `mode` in `"check" | "html" | "pdf"`, per-job optional `config_path`, `cli_overrides`, `templates_dir`, `out_path`, `out_dir`, and `use_source_dir: bool` — designed directly for Stage 4 Textual TUI parity.
   - Continue-on-error isolation, duplicate output-path collision protection, full `warning` + `pagination_warnings` surfacing, concise `Batch summary: ...` output, pre-validation of shared `--config` in batch CLI mode, and aggregate exit codes (`0` / `2` / `3`).
4. **Version Bump & Packaging Continuity (`0.2.2` → `0.3.0`):**
   - Bump `pyproject.toml`, `setup.py`, and `src/mdcv2pdf/__init__.py` to `0.3.0`; export batch & input-resolution symbols from `src/mdcv2pdf/__init__.py`.
   - Preserve `requirements.txt` (zero new dependencies), `BuildPyWithTemplates`, `MANIFEST.in`, `install.sh`, `launch.sh`, `launch.bat`, `launch.ps1`, `scripts/package_dist.py`, and `_scan_pdf_id_span` 100% intact.
5. **Living Documentation (`README.md` & `FAQ.md`) & Automated Verification:**
   - Extend `README.md` and `FAQ.md` with Batch Conversion workflows and troubleshooting while preserving every `v0.1.0`–`v0.2.2` section and genericity rule.
   - Add thorough `pytest` coverage for input resolution, output routing, batch engine, CLI batch mode, collisions, warnings, and edge cases.

### Explicitly Deferred / Out of Scope for MVP 3
- **Optional WeasyPrint Backend (`WeasyPrintBackend`, `--pdf-backend`, `offline_url_fetcher`, `mdcv2pdf[weasyprint]`):** Deferred to a later stage/MVP 4+ if/when a template requires CSS3 features beyond PyMuPDF. Keep the existing `v0.2.2` `pdf_backend` config key (default `"pymupdf"`) and clean exit-3 `RenderError` for `"weasyprint"` completely untouched.
- **Interactive Textual TUI (`cv2pdf --tui` / TUI batch queue):** Deferred to MVP 4.

---

## 3. Package & Version Specification

- **Version bump:** `0.2.2` → `0.3.0` in:
  - `pyproject.toml` (`version = "0.3.0"`)
  - `setup.py` (`version="0.3.0"` — MUST retain `BuildPyWithTemplates` and `cmdclass={"build_py": BuildPyWithTemplates}` unchanged)
  - `src/mdcv2pdf/__init__.py` (`__version__ = "0.3.0"`, update module docstring to mention Quick Batch Handling, and export `ResolvedInputs`, `resolve_input_paths`, `BatchJob`, `BatchItemResult`, `BatchSummary`, `run_batch` in `__all__`)
- **Dependencies:** `requirements.txt`, `pyproject.toml` `dependencies`, and `setup.py` `install_requires` remain unchanged (`Jinja2==3.1.6`, `MarkupSafe==3.0.4`, `PyYAML==6.0.4`, `PyMuPDF==1.28.2`, dev `pytest==9.1.1`). Zero new runtime or OS dependencies.
- **Packaging Assets:** `MANIFEST.in`, `install.sh`, `launch.sh`, `launch.bat`, `launch.ps1`, and `scripts/package_dist.py` remain 100% intact and functional for `v0.3.0` distribution builds.

---

## 4. Flexible Batch Input Resolution (`src/mdcv2pdf/pipeline.py`)

### 4.1 Data Model & Function Signature
```python
@dataclass(frozen=True)
class ResolvedInputs:
    """Resolved Markdown input paths and whether batch mode is active."""

    files: tuple[Path, ...]
    is_batch_mode: bool


def resolve_input_paths(raw_inputs: Sequence[str]) -> ResolvedInputs:
    """Resolve positional CLI inputs (files, wildcards/globs, directories) deterministically."""
```

### 4.2 Safe Filesystem Probing Helper
Before calling `Path(raw).exists()`, `is_dir()`, or `is_file()` on arbitrary user strings, guard against embedded newlines/NUL characters and excessive path lengths (`len(raw) >= 4096`) and wrap `stat()` calls in `try/except (OSError, ValueError)` so invalid path strings never crash with unhandled `OSError`.

### 4.3 Resolution Rules (Per Argument, In Order)
1. **Empty input sequence:**
   - If `not raw_inputs`, raise `ValidationError("missing required INPUT Markdown file (use --list-templates to list templates or --help for usage)")` (exit `2`).
2. **Existing directory check (checked BEFORE glob expansion so literal directory names containing `[` work):**
   - If `Path(raw).is_dir()`:
     - Mark `had_dir_or_glob = True`.
     - Scan direct children of `Path(raw)` (**non-recursive**):
       - Skip hidden entries (`entry.name.startswith(".")`).
       - Keep regular files only (`entry.is_file()`).
       - Keep Markdown files with case-insensitive `.md` suffix (`entry.suffix.lower() == ".md"`).
       - Sort deterministically by filename (`key=lambda p: p.name`).
     - If 0 matching `.md` files are found, raise `ValidationError(f"{raw}: no Markdown (.md) files found in directory")` (exit `2`, zero files written).
     - Append matched `Path` objects to the resolved list.
3. **Existing regular file check (checked BEFORE glob expansion so literal filenames containing `[` or `?` work):**
   - Else if `Path(raw).is_file()`:
     - Append `Path(raw)` to the resolved list (does NOT set `had_dir_or_glob`).
4. **Wildcard / glob pattern check (`glob.has_magic(raw)`):**
   - Else if `glob.has_magic(raw)`:
     - Mark `had_dir_or_glob = True`.
     - Expand via `glob.glob(raw, recursive=True)`.
     - Keep regular files only (`Path(match).is_file()`).
     - Sort deterministically (`key=lambda p: str(p)`).
     - If 0 regular files match, raise `ValidationError(f"no Markdown files matched pattern: {raw}")` (exit `2`, zero files written).
     - Append matched `Path` objects to the resolved list.
5. **Non-existent explicit directory hint (trailing separator):**
   - Else if `raw.endswith("/") or raw.endswith("\\")`:
     - Raise `ValidationError(f"directory not found: {raw}")` (exit `2`, zero files written).
6. **Explicit non-existent file path:**
   - Else append `Path(raw)` as-is:
     - In single-file mode, `parse_file` raises the exact existing `v0.2.2` missing-file `ValidationError` (100% backward-compatible).
     - In multi-file batch mode (e.g., `cv2pdf valid1.md missing.md valid2.md`), `run_batch` reports the missing-file `ValidationError` for `missing.md` and continues rendering `valid1.md` and `valid2.md`!

### 4.4 Deduplication & `is_batch_mode` Rule
- **Deduplication:** Preserve deterministic first-seen order while skipping duplicate files referring to the same path. Compute each path's deduplication key via `path.resolve()` (wrapped in `try/except OSError`, falling back to `path`). For example, `cv2pdf applications/ applications/cv.md` processes `applications/cv.md` exactly once.
- **`is_batch_mode`:**
  ```python
  is_batch_mode = (len(deduped_files) > 1) or had_dir_or_glob
  ```
  - `False` **ONLY** when a single explicit file path was supplied.
  - `True` whenever `len(deduped_files) > 1` OR any original argument was a directory or wildcard/glob pattern (even if that directory or glob resolved to 1 file!).

---

## 5. Intuitive Output Routing (`--out` & `--out-dir`)

### 5.1 Extended Output Path Helpers (`src/mdcv2pdf/pipeline.py`)
Extend `resolve_html_output_path(...)`, `resolve_pdf_output_paths(...)`, `render_document_html(...)`, and `render_document_pdf(...)` with backward-compatible optional keyword arguments:
- `out_dir: Optional[Path] = None`
- `use_source_dir: bool = False`

Resolution precedence (identical for HTML and PDF):
1. **Mutual exclusion guard:** If both `out_path is not None` and `out_dir is not None`, raise `ValidationError("--out and --out-dir cannot be used together")`.
2. **Explicit target folder (`out_dir is not None`):**
   - HTML-only: `Path(out_dir) / f"{Path(input_path).stem}.html"`
   - PDF: `(Path(out_dir) / f"{Path(input_path).stem}.html", Path(out_dir) / f"{Path(input_path).stem}.pdf")`
   - Explicitly overrides any `config.output` from frontmatter or `--config`.
3. **Explicit file path (`out_path is not None`):**
   - Exact existing `v0.2.2` behavior.
4. **Batch default source-folder routing (`use_source_dir=True`):**
   - HTML-only: `Path(input_path).parent / f"{Path(input_path).stem}.html"`
   - PDF: `(Path(input_path).parent / f"{Path(input_path).stem}.html", Path(input_path).parent / f"{Path(input_path).stem}.pdf")`
   - Explicitly overrides any single-file `config.output` from frontmatter or shared `--config` so batch documents never collide on a shared `output:` setting.
5. **Default single-file fallback (`out_path is None`, `out_dir is None`, `use_source_dir=False`):**
   - Exact existing `v0.2.2` behavior: `config.output` if set, else `<cwd>/<input_path.stem>.{html,pdf}`.

### 5.2 CLI `--out` / `--out-dir` Classification Rules (`src/mdcv2pdf/cli.py`)
> **Implementation Critical Note:** Classify the raw string `args.out` **before** converting to `Path`, because `pathlib.Path("out/")` strips trailing `/` and `\` separators.

1. **Mutual exclusion:** If both `args.out` and `args.out_dir` are provided → raise `ValidationError("--out and --out-dir cannot be used together")` (exit `2`, zero files written).
2. **`--out-dir <raw_out_dir>` provided:**
   - Guard against existing regular file: if `Path(raw_out_dir).exists() and not Path(raw_out_dir).is_dir()` → raise `ValidationError(f"--out-dir path exists and is not a directory: {raw_out_dir}")` (exit `2`, zero files written).
   - Route to `out_dir = Path(raw_out_dir)`, `out_path = None`, `use_source_dir = False` (both single-file and batch mode).
3. **`--out <raw_out>` provided:**
   - Compute safely (with guarded `stat()`):
     - `is_existing_dir = Path(raw_out).is_dir()`
     - `is_existing_file = Path(raw_out).is_file()`
     - `has_trailing_sep = raw_out.endswith("/") or raw_out.endswith("\\")`
     - `has_output_file_ext = Path(raw_out).suffix.lower() in {".pdf", ".html", ".htm"}`
   - **When `is_batch_mode == False` (single explicit file):**
     - If `is_existing_dir or has_trailing_sep`:
       - Treat as target output folder: `out_dir = Path(raw_out)`, `out_path = None`.
     - Else:
       - Exact `v0.2.2` file output behavior: `out_path = Path(raw_out)`, `out_dir = None`.
   - **When `is_batch_mode == True` (folder, glob, or 2+ files):**
     - If `is_existing_file`:
       - Raise `ValidationError(f"--out must be a folder path (not a file like '{raw_out}') when converting multiple inputs or a directory")` (exit `2`, zero files written).
     - Else if `is_existing_dir or has_trailing_sep`:
       - Treat as target output folder: `out_dir = Path(raw_out)`, `use_source_dir = False`.
     - Else if `has_output_file_ext`:
       - Raise `ValidationError(f"--out must be a folder path (not a file like '{raw_out}') when converting multiple inputs or a directory")` (exit `2`, zero files written).
     - Else (non-existent path without `.pdf`/`.html`/`.htm` extension, e.g., `--out exported` or `--out build/pdfs`):
       - Treat as target output folder (created automatically when writing): `out_dir = Path(raw_out)`, `use_source_dir = False`.
4. **Neither `--out` nor `--out-dir` provided:**
   - **When `is_batch_mode == False`:** `out_path = None`, `out_dir = None`, `use_source_dir = False` (exact `v0.2.2` behavior).
   - **When `is_batch_mode == True`:** `out_path = None`, `out_dir = None`, `use_source_dir = True` (each document writes `<input.parent>/<input.stem>.{html,pdf}`).

### 5.3 Output Routing Summary Matrix

| Invocation | `is_batch_mode` | Output Destination |
| --- | --- | --- |
| `cv2pdf cv.md` | `False` | `config.output` if set, else `<cwd>/cv.{html,pdf}` (`v0.2.2` exact) |
| `cv2pdf cv.md --out out/my.pdf` | `False` | `out/my.html`, `out/my.pdf` (`v0.2.2` exact) |
| `cv2pdf cv.md --out exported/` (or existing dir `exported`) | `False` | `exported/cv.html`, `exported/cv.pdf` |
| `cv2pdf cv.md --out-dir exported` | `False` | `exported/cv.html`, `exported/cv.pdf` |
| `cv2pdf applications/` | `True` | `applications/<stem>.html`, `applications/<stem>.pdf` (source folder) |
| `cv2pdf "applications/*.md"` | `True` | `applications/<stem>.html`, `applications/<stem>.pdf` (source folder) |
| `cv2pdf dir1/a.md dir2/b.md` | `True` | `dir1/a.{html,pdf}` and `dir2/b.{html,pdf}` (each in its own source folder) |
| `cv2pdf applications/ --out exported` (or `--out exported/` or `--out-dir exported`) | `True` | `exported/<stem>.html`, `exported/<stem>.pdf` (folder auto-created) |
| `cv2pdf applications/ --out combined.pdf` | `True` | Exit `2` `ValidationError` (zero files written) |
| `cv2pdf cv.md --out a.pdf --out-dir out/` | `False` | Exit `2` `ValidationError` (zero files written) |

---

## 6. Shared Batch Engine (`src/mdcv2pdf/pipeline.py`) & CLI Integration (`src/mdcv2pdf/cli.py`)

### 6.1 Shared Batch Data Models & Runner (`src/mdcv2pdf/pipeline.py`)
Designed to power both Stage 3 CLI batch handling and Stage 4 Textual TUI batch queues with 100% identical semantics:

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
    use_source_dir: bool = False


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


def run_batch(
    jobs: Sequence[BatchJob],
    *,
    mode: Literal["check", "html", "pdf"] = "pdf",
    write: bool = True,
) -> BatchSummary:
    """Run check, HTML, or PDF conversion across a sequence of BatchJob entries."""
```

### 6.2 Duplicate Output-Path Collision Guard (in `run_batch`)
- Active when `write=True` and `mode in {"html", "pdf"}`.
- Maintain `claimed_outputs: dict[Path, Path]` mapping each successfully written resolved output path (`target.resolve()`) to the earlier `job.input_path`.
- For each `job` in `jobs`:
  1. Run `check_document(...)` first so malformed Markdown, missing files, or invalid config report their real `file:line` `ValidationError` rather than a spurious collision error.
  2. Resolve the job's target path(s) via `resolve_html_output_path(...)` or `resolve_pdf_output_paths(...)` (passing `out_path=job.out_path`, `out_dir=job.out_dir`, `use_source_dir=job.use_source_dir`).
  3. Check whether any resolved target (`target.resolve()`) is already in `claimed_outputs`.
     - If a collision is detected (e.g., `dir1/cv.md` and `dir2/cv.md` targeting the same `--out out/` folder), fail **that job** cleanly with:
       - `status="validation_error"`, `exit_code=2`
       - `error_message=f"{job.input_path}: output path '{target}' collides with '{earlier}' (use distinct filenames or separate output folders)"`
       - Zero files written for the colliding job; earlier job's files remain untouched; remaining jobs continue normally.
  4. Render HTML (and PDF in `"pdf"` mode) completely in memory using the already-checked `CheckResult` (avoiding duplicate parsing) and write output file(s) atomically.
  5. **Only after writing succeeds**, register each written resolved path in `claimed_outputs` so a failed earlier job never falsely blocks a later job.

### 6.3 Continue-on-Error, Warnings & Aggregate Exit Codes
- Each job runs in complete isolation:
  - `ValidationError` → `BatchItemResult(status="validation_error", exit_code=2, error_message=exc.format_error(), ...)` with zero files written for that job.
  - `RenderError` → `BatchItemResult(status="render_error", exit_code=3, error_message=exc.format_error(), ...)` with zero files written for that job.
  - Any failing job NEVER aborts subsequent jobs in the batch.
- **Warning tally (`BatchSummary.warnings`):**
  - Per succeeded item: `(1 if item.warning else 0) + len(item.pagination_warnings)`.
  - Summed across all items so both `page_count_target` warnings and any PyMuPDF `pagination_warnings` are accurately counted and surfaced.
- **Aggregate `BatchSummary.exit_code`:**
  - `0` when `failed == 0` (including when non-blocking warnings occurred).
  - `3` when any item has `exit_code == 3` (`render_error`).
  - `2` otherwise (one or more `validation_error` items, zero `render_error` items).

### 6.4 CLI Updates (`src/mdcv2pdf/cli.py`)
1. **Positional Inputs:** Change `"input"` (`nargs="?"`) to `"inputs"` with `nargs="*"` (`metavar="INPUT"`, updated help text mentioning files, wildcard patterns, or folders).
2. **Flags:**
   - Update `--out` help text: `"Output file path (single file) or output folder path (single or batch)"`.
   - Add `--out-dir PATH`: `"Output directory for generated HTML/PDF files (mutually exclusive with --out)"`.
   - Update `--version` → prints `cv2pdf 0.3.0`.
   - Update `--tui` notice → mentions MVP 3 (`Quick Batch Handling`) and Stage 4 TUI.
   - Do **not** add `--pdf-backend` (deferred with optional WeasyPrint).
3. **Validation Order:**
   - Handle `--tui` and `--list-templates` first (preserving exact `v0.2.2` behavior).
   - If `not args.inputs`, raise `ValidationError("missing required INPUT Markdown file (use --list-templates to list templates or --help for usage)")`.
   - Collect CLI overrides (`_collect_cli_overrides(args)`).
   - Resolve inputs via `resolved = resolve_input_paths(args.inputs)`.
   - Validate & classify `--out` / `--out-dir` against `resolved.is_batch_mode` (Section 5.2) BEFORE running `--check`, `--html-only`, or PDF rendering so invalid flag combinations always exit `2` with zero files written.
   - When `resolved.is_batch_mode` is `True` and `args.config` is set: pre-validate the shared config file once via `load_config_file(config_path)` so missing, unreadable, malformed, or unknown-key configs fail cleanly once (exit `2`, zero files written).
4. **Execution & Output Formatting:**
   - **Single explicit file (`resolved.is_batch_mode == False`):**
     - Preserves **exact** `v0.2.2` stdout/stderr formatting (100% backward-compatible with all existing tests), forwarding resolved `out_path` / `out_dir` to `render_document_html` / `render_document_pdf`.
   - **Batch mode (`resolved.is_batch_mode == True`):**
     - Builds `BatchJob` list for `resolved.files` and calls `run_batch(jobs, mode=mode, write=(mode != "check"))`.
     - Per item (in deterministic input order):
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
     - Returns `summary.exit_code`.

---

## 7. Living Documentation Updates (`README.md` & `FAQ.md`)

Preserve **100%** of all existing `v0.1.0`, `v0.2.0`, `v0.2.1`, and `v0.2.2` sections and contracts (locked by `tests/test_genericity_and_docs.py`). Keep all generic documentation 100% free of real personal/employer references or non-generic template names.

1. **`README.md` updates:**
   - Preserve ALL existing sections intact — including `Project Overview & Philosophy`, `Installation & Setup` (cross-machine wheel/`pipx`, portable ZIP with `install.sh` / `launch.*`, editable dev install — updating `v0.2.2` artifact/tag examples to `v0.3.0`), `Architecture Overview` (updating `pipeline.py` row to mention `resolve_input_paths` and `run_batch`), `Markdown Convention`, `Configuration Schema & 5-Layer Cascade`, `Print Furniture (@page CSS & PDF Margin Boxes) & Entry-Boundary Pagination`, `Templates Collection & Adding Custom Templates`, `CLI Usage & Worked Examples`, **`Changing Fonts via CLI`**, and `Exit Codes`.
   - Update progressive delivery status to **MVP 3 (`v0.3.0`) — Quick Batch Handling (Wildcards, Folders & Folder Output Routing)** while retaining Stage 1, Stage 2, and Stage 4 roadmap summaries.
   - Add a clear **Batch Conversion (Folders, Wildcards & Output Folder Routing)** subsection under `CLI Usage & Worked Examples` demonstrating:
     - Folder input: `cv2pdf applications/` (writes each `.html` + `.pdf` into `applications/` alongside its source `.md`)
     - Wildcard input: `cv2pdf "applications/*.md"` and recursive `cv2pdf "docs/**/*.md"` (and shell-expanded `cv2pdf applications/*.md`)
     - Routing all outputs into one folder: `cv2pdf applications/ --out exported/` (or `--out exported` or `--out-dir exported`)
     - Single file routed into a folder: `cv2pdf cv.md --out exported/`
     - Batch `--check` and `--html-only`, continue-on-error behavior, duplicate output-path collision protection, and aggregate exit codes (`0` / `2` / `3`)
     - **Shared `--config` Tip (`template:` precedence):** Explain clearly that because `--config` overrides document frontmatter in the 5-layer cascade, when batch-converting a folder containing mixed document types (e.g. CVs with `template: modern` and cover letters with `template: letter`), omit `template:` from the shared `--config` file so each document's own frontmatter `template:` is honoured while sharing typography, margins, accent colour, and print furniture.
2. **`FAQ.md` updates:**
   - Preserve ALL existing entries (Q1–Q15), `Testing Procedures`, and all contract keywords (`"Stage 2"`, `"Stage 3"`, `"Stage 4"`, `"weasyprint"`, `"pymupdf"`, `"Warning: page count"`, `"page margins exceed"`).
   - Add concise troubleshooting Q&As covering:
     - Batch output routing rules (why folder/wildcard batches write into each file's source folder by default, why `--out combined.pdf` is rejected in batch mode, and how `--out <folder>` / `--out-dir <folder>` work).
     - Duplicate filename stem collisions in batch mode (e.g., `dir1/cv.md` and `dir2/cv.md` into the same `--out out/` folder).
     - Mixing CVs and cover letters in a single batch with a shared `--config` (omitting `template:` from the shared config so frontmatter `template:` takes effect) and shell-expanded single-match globs vs quoted globs/folders.
   - Update `Current MVP Limitations` to reflect **MVP 3 (`v0.3.0`)** completion, noting that Stage 4 (interactive Textual TUI) remains upcoming and optional WeasyPrint fallback remains deferred unless a future template requires CSS3 beyond PyMuPDF.

---

## 8. MVP 3 Acceptance Criteria & Verification Matrix

MVP 3 is complete only when all **265 untouched `v0.2.2` tests pass** (with `tests/test_cli.py::TestCliEndToEnd::test_version_reports_0_2_2` updated to verify `cv2pdf 0.3.0`) PLUS new automated `pytest` tests (e.g., `tests/test_batch_v030.py`) verify every requirement below:

1. **Version, Packaging & Zero-Regression Guardrails:**
   - `cv2pdf --version` prints `cv2pdf 0.3.0`; `mdcv2pdf.__version__ == "0.3.0"`.
   - `requirements.txt`, `pyproject.toml`, and `setup.py` add zero new dependencies and preserve `BuildPyWithTemplates`, `MANIFEST.in`, `install.sh`, `launch.*`, `scripts/package_dist.py`, and `_scan_pdf_id_span` intact.
   - All existing `v0.2.2` single-file CLI, pagination, header inline Markdown, PDF determinism, and genericity tests pass without regression.
2. **Input Resolution (`resolve_input_paths`):**
   - Single explicit `.md` file → `is_batch_mode == False`, 1 file.
   - Multiple explicit files → `is_batch_mode == True`, deterministic order.
   - Quoted single-level wildcard (`"applications/*.md"`) and recursive wildcard (`"docs/**/*.md"`) → `is_batch_mode == True`, sorted regular files only, even when matching 1 file; 0 matches → `ValidationError` (`"no Markdown files matched pattern: ..."`), exit `2`, zero files written.
   - Directory path (`applications/`, multiple directories `dir1/ dir2/`, mixed `applications/ extra.md`) → `is_batch_mode == True`, non-recursive direct children only, ignores hidden files (`.hidden.md`), ignores non-`.md` files, accepts case-insensitive `.MD`/`.md`, sorted deterministically by filename; directory with 0 `.md` files → `ValidationError` (`"<dir>: no Markdown (.md) files found in directory"`), exit `2`, zero files written.
   - Deduplicates identical resolved paths (`applications/ applications/cv.md`) while preserving deterministic first-seen order.
   - Non-existent trailing-slash directory (`missing_dir/`) → `ValidationError`, exit `2`, zero files written.
3. **Output Routing (`--out` and `--out-dir`):**
   - Single explicit file + no `--out`/`--out-dir` → exact `v0.2.2` behavior (`config.output` or `<cwd>/<stem>.{html,pdf}`).
   - Single explicit file + `--out existing_dir` OR `--out new_dir/` (trailing `/` or `\`) OR `--out-dir new_dir` → writes `<dir>/<stem>.html` (+ `.pdf`), auto-creating directory if needed.
   - Single explicit file + `--out custom.pdf` → exact `v0.2.2` file behavior.
   - Batch mode (directory, wildcard, or 2+ files) + no `--out`/`--out-dir` → writes each document into **its own source folder** (`<input.parent>/<input.stem>.{html,pdf}`), overriding any `config.output` in a shared `--config` (e.g., `examples/variant.yaml`)!
   - Batch mode + `--out exported` (no extension), `--out exported/` (trailing slash), `--out <existing_dir>`, or `--out-dir exported` → auto-creates folder and writes `<folder>/<input.stem>.{html,pdf}` for every document.
   - Batch mode + `--out combined.pdf` or `--out page.html` or `--out existing_file` → fails cleanly with `ValidationError` (`"--out must be a folder path (not a file like '...') when converting multiple inputs or a directory"`), exit `2`, zero files written.
   - `--out` combined with `--out-dir` (single or batch) → `ValidationError`, exit `2`, zero files written.
   - `--out-dir <existing_file>` → `ValidationError`, exit `2`, zero files written.
4. **Shared Batch Engine & CLI Batch Execution (`pdf`, `html-only`, `check`):**
   - Batch PDF mode writes `.html` + `.pdf` for all valid inputs, reports per-file page counts, prints `Batch summary: <succeeded>/<total> rendered (<total_pages> total <page|pages>), <warnings> warning(s), <failed> failure(s).`, and exits `0`.
   - Batch `--html-only` writes `.html` only, prints HTML-only batch summary, and exits `0`.
   - Batch `--check` validates all inputs, writes zero files, prints check batch summary, and exits `0`.
   - Shared `--config` that is missing, malformed YAML/JSON, or has an unknown key fails cleanly once in batch CLI mode with exit `2` and zero files written.
5. **Continue-on-Error, Collisions, Warnings & Aggregate Exit Codes:**
   - `[valid1.md, malformed.md, valid2.md]` renders `valid1.md` and `valid2.md`, reports `malformed.md:<line>: ...` to `stderr`, writes zero files for `malformed.md`, prints summary with `2/3 rendered ... 1 failure(s)`, and exits `2`.
   - `[valid1.md, broken_template_or_weasyprint_doc.md, valid2.md]` renders `valid1.md` and `valid2.md`, reports `RenderError` to `stderr`, writes zero files for the failing doc, and exits `3`.
   - Batch with both a `ValidationError` (2) and a `RenderError` (3) returns aggregate exit code `3`.
   - Duplicate output-path collision (`dir1/cv.md` and `dir2/cv.md` into `--out out/`) renders `dir1/cv.md` intact, fails `dir2/cv.md` cleanly with collision `ValidationError` (exit `2`) without overwriting `dir1/cv.md`'s outputs, and continues any remaining jobs; a failed first job never falsely blocks a second job.
   - Page-target warnings (`item.warning` → `stdout`) AND `pagination_warnings` (→ `stderr`) are both surfaced and counted in `BatchSummary.warnings`, while exit code remains `0` when all documents succeed.
6. **Direct `run_batch(...)` API Parity (Stage 4 TUI Readiness):**
   - Direct Python calls to `run_batch([BatchJob(...), BatchJob(...)])` verify independent per-job `config_path`, `cli_overrides`, `out_dir`, `use_source_dir`, warning fields, and byte-identical PDF output compared to equivalent CLI invocations.
7. **Documentation & Genericity Verification:**
   - `README.md` (including `Changing Fonts via CLI`, cross-machine install options, and new Batch Conversion guide + shared config `template:` tip), `FAQ.md`, and `tests/test_genericity_and_docs.py` pass with zero regressions.

---

## 9. Future MVP Roadmap (High-Level Placeholder Only)

> MVP 4 will be designed and spec'd only after MVP 3 (`v0.3.0`) is verified and released.

- **MVP 4 (`v0.4.0` — Interactive Textual TUI & TUI Batch Queue):**
  Build the interactive Textual TUI (`cv2pdf --tui`) powered directly by the shared `pipeline.py` (`resolve_input_paths`, `check_document`, `render_document_html`, `render_document_pdf`, `run_batch`) with single-file and multi-file batch queue workflows and automated CLI-vs-TUI parity tests. Optional WeasyPrint fallback backend remains available as a later stage if/when a template requires CSS3 features beyond PyMuPDF.

---

Handoff to Coder to implement MVP 3 (v0.3.0 — Quick Batch Handling).
