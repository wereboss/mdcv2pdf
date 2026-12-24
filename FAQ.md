# Frequently Asked Questions & Troubleshooting (`mdcv2pdf`)

---

## Common Validation Errors & Troubleshooting

Every validation failure exits with code **`2`**, writes **zero output files**, and prints a located diagnostic (`<file>:<line>: <problem>`) to `stderr`.

### 1. Why did my line numbers seem off when I added YAML frontmatter?
`mdcv2pdf` always reports **1-indexed physical line numbers** in the original Markdown file, including YAML frontmatter lines and `---` delimiters. For example, if your frontmatter occupies lines 1–6 and a malformed heading is on line 14 of the file, the error reports `cv.md:14: ...`.

### 2. `unclosed YAML frontmatter block` or `malformed YAML frontmatter`
- Frontmatter is recognised only when line 1 is `---` and a closing `---` line follows.
- Values containing colons (`:`), hashes (`#`), or special YAML characters must be quoted (e.g., `accent_color: "#1f4e79"`).
- Frontmatter must be a key-value mapping (not a list or plain string).

### 3. `entry header requires 2 to 4 pipe-delimited fields` / `entry header has an empty organisation field`
Form 1 `###` headings use `|` separators:
- Valid 2-field: `### Open Source Utility | 2024`
- Valid 3-field: `### Data Engineering Lead | Example Bank | 2025 to Present`
- Valid 4-field: `### Earlier Role | Example Bank | 2019 to 2022 | Singapore`
- Invalid: `### Role | | 2022` (empty organisation) or `### Role Only` (<2 fields) or 5+ pipe segments.

### 4. How does Form 2 (`**bold**`) entry parsing handle ambiguity?
A standalone line starting with `**...**` is parsed as a Form 2 `Entry` when:
- It is followed by a spaced separator (` — `, ` – `, ` - `, or ` | `) and dates (and optional ` | location`), **or**
- It has no trailing text, contains a spaced separator inside `**...**`, and does not end with `:` or `.`.

Inside the bold span, if **exactly one** spaced separator (` — `, ` – `, ` - `) is found, the left half becomes `organisation` and the right half becomes `title`. If there are 0 or >1 separators (ambiguous), the entire bold span is kept verbatim as `title` (`organisation=None`) so no characters are ever altered or dropped. Normal prose lines like `**Note:** Available immediately.` are parsed as regular paragraphs.

### 5. `unclosed inline code marker`, `unclosed bold marker`, or `unclosed italic marker`
- Check for an unpaired `` ` ``, `**`, or `*` on the reported line.
- Literal math expressions with spaces on both sides (such as `2 * 3 * 4`) are **not** treated as unclosed italics.
- Technical strings containing asterisks (such as globs `file_*.csv`) should be wrapped in inline code backticks (`` `file_*.csv` ``), whose contents are never re-parsed for emphasis.

### 6. `unknown configuration key '<key>'` in `--config`
- Typos in `--config` YAML/JSON files fail validation immediately (exit `2`) so misconfigured options like `margns:` are caught early.
- By contrast, unknown keys in **document YAML frontmatter** are intentionally preserved in `document.frontmatter` for custom templates and never raise errors.

### 7. `letter template requires a '## Body' section`
Any template declaring `document_type: letter` in its `defaults.yaml` (including the built-in `letter` template) requires a non-empty `## Body` section.

### 8. `no sections remain after applying include/exclude filters`
Your `--include` / `--exclude` (or config `include_sections` / `exclude_sections`) rules filtered out every active section. Run `cv2pdf <file> --check` without filters to verify exact section names (matching is case-insensitive).

### 9. `font file not found`
When `font` ends with `.ttf` or `.otf`, `mdcv2pdf` verifies that the local font file exists on disk, embeds an offline `file://` `@font-face` rule in the intermediate `.html`, and passes the font directory to PyMuPDF via `pymupdf.Archive` so the exact font is embedded directly in the PDF offline. Verify the path relative to the config file or current working directory, or use a system font family name (e.g., `DejaVu Sans`).

### 10. `page margins exceed configured page size; no printable content area remains`
This error (exit code `2`, zero files written) occurs when `left + right >= page_width` or `top + bottom >= page_height` (for example, `margins: 120mm` on A4). Reduce your margins or choose a larger `page_size`.

### 11. Why did my header or footer not appear when I set very small margins (e.g. `margins: 0mm`)?
Print furniture (`8pt`, `#666666`, centred) is drawn strictly inside the top/bottom page margin bands so it never overlaps body text. If a top or bottom margin band is narrower than `12pt` (~`4.2mm`), furniture for that band is safely omitted rather than colliding with body content. Use at least `8mm`–`12.7mm` margins for clean header/footer display.

### 12. `Warning: page count N exceeds target T. Full content rendered.`
This is an informational, **non-blocking** warning (exit code remains `0`). All content is rendered completely with zero silent truncation. To fit within your target, adjust `--spacing compact`, `--font-size`, `--margins`, `--exclude`, or switch to `--template compact`.

### 13. `template '<name>' requires optional PDF backend 'weasyprint', which is not enabled/installed in this build`
Core `mdcv2pdf` renders offline PDFs using `PyMuPDF` (`pdf_backend: pymupdf`) with zero OS libraries. Templates declaring `pdf_backend: weasyprint` require the optional WeasyPrint fallback backend scheduled for Stage 3 (MVP 3); meanwhile `--check` and `--html-only` remain available.

### 14. How does `mdcv2pdf` prevent entries or headings from splitting awkwardly across PDF pages?
Every `Section` exposes `section.grouped_blocks`, pairing each `Entry` with its immediately following child blocks inside `<div class="entry-group">`. All templates include CSS Paged Media rules (`break-inside: avoid` on `.entry-group` and `li`; `break-after: avoid` on `h2` and `.entry-heading`), and the PyMuPDF renderer enforces entry-boundary pagination deterministically in memory on a `Story` copy (leaving the intermediate `.html` completely untouched):
- Entries that fit on one page are moved intact to the next page rather than split mid-entry.
- Section `<h2>` headings move together with their first entry/block so headings are never orphaned at the bottom of a page.
- Entries genuinely taller than a single page stay attached to their heading and break strictly between bullet items (never mid-bullet, with no repeated heading).

### 15. Can I use inline Markdown (italics, bold, links) in my headline or contact lines?
Yes. Document headlines and contact lines are parsed through the same single-pass inline Markdown tokenizer as bullets and prose (`*italic*`, `**bold**`, `***bold italic***`, `` `code` ``, and `[label](url)` with `http://`, `https://`, `mailto:`, or relative paths). Unclosed markers or unsafe URL schemes (such as `javascript:`) fail validation with the exact 1-indexed physical `file:line` number and exit code `2`.

### 16. How does batch output routing work (`--out` vs `--out-dir` vs default source folder)?
- **Default in batch mode:** When converting a directory (`cv2pdf applications/`), a quoted wildcard (`cv2pdf "applications/*.md"`), or multiple explicit files (`cv2pdf dir1/a.md dir2/b.md`) without `--out` or `--out-dir`, every document writes `<input.parent>/<input.stem>.{html,pdf}` right beside its source `.md` file—overriding any single-file `output:` key from frontmatter or a shared `--config` so batch outputs never overwrite each other.
- **Routing all outputs into one folder:** Pass `--out exported/`, `--out exported`, or `--out-dir exported` (the destination folder is created automatically). `--out` and `--out-dir` are mutually exclusive (using both exits with code `2`).
- **Why is `--out combined.pdf` rejected in batch mode?** Batch conversion emits one `.html` and one `.pdf` per Markdown document rather than merging documents into one PDF. Passing a file path (`.pdf`, `.html`, `.htm`, or an existing regular file) to `--out` in batch mode fails cleanly with exit code `2` and zero files written.

### 17. `output path '<path>' collides with '<earlier>'` during a batch run
When multiple inputs from different directories share the same filename stem (for example `dir1/cv.md` and `dir2/cv.md`) and are routed into one shared destination folder (`--out exported/`), both would write `exported/cv.pdf` and `exported/cv.html`. To protect your files, the first document renders and writes normally, the colliding document fails cleanly with exit code `2` without overwriting the earlier file, and remaining non-colliding documents continue. Give the source files distinct names, use separate output folders, or omit `--out`/`--out-dir` to write each document into its own source folder.

### 18. How do I mix CVs and cover letters in one batch with a shared `--config`—and why did an unquoted glob matching 1 file behave like single-file mode?
- **Mixing templates with a shared `--config`:** In the 5-layer cascade, `--config` takes precedence over document YAML frontmatter. When batch-converting a folder containing both CVs (`template: modern` in frontmatter) and cover letters (`template: letter` in frontmatter), **omit `template:` from the shared `--config` file** so every document keeps its own frontmatter template while sharing typography, margins, accent colour, and print furniture.
- **Shell-expanded single-match globs vs quoted globs/folders:** On Linux/macOS shells, unquoted `cv2pdf applications/*.md` is expanded by the shell before `cv2pdf` runs. If `applications/` contains only one `.md` file, the shell passes a single explicit file path (`cv2pdf applications/cv.md`), so `cv2pdf` treats it as single-file mode. Quote the pattern (`cv2pdf "applications/*.md"`) or pass the directory (`cv2pdf applications/`) to guarantee batch mode even when only one `.md` file is present.

---

## Testing Procedures

### Running the Automated Test Suite

```bash
# Run the full pytest suite
pytest -v

# Run a targeted test module
pytest tests/test_parser.py -v
pytest tests/test_pdf_renderer.py -v
```

### Inspecting Rendered HTML & PDF Locally

1. Generate both intermediate `.html` and `.pdf`:
   ```bash
   cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml --out out/preview.pdf
   ```
2. Inspect `out/preview.html` in a web browser and `out/preview.pdf` in any PDF viewer.
3. Verify extracted PDF text and page count offline with PyMuPDF:
   ```bash
   python3 -c "import pymupdf; d = pymupdf.open('out/preview.pdf'); print(d.page_count, 'pages'); print(d[0].get_text())"
   ```
4. Verify byte-identical determinism by running the exact same command twice and comparing SHA-256 hashes (`sha256sum`) — both `.html` and `.pdf` outputs are guaranteed byte-identical across runs.

---

## Current MVP Limitations (MVP 3 — Stage 3: Quick Batch Handling)

MVP 3 (`v0.3.0`) completes **Stage 1 (HTML First)**, **Stage 2 (PyMuPDF Offline PDF Rendering, Pagination Polish & Standalone Packaging)**, and **Stage 3 (Quick Batch Handling: Wildcards, Folders & Folder Output Routing)**:

- **Optional Fallback Backend (`pdf_backend: weasyprint`):** Optional WeasyPrint fallback rendering remains deferred unless a future template requires CSS3 features beyond PyMuPDF; templates declaring `pdf_backend: weasyprint` exit cleanly with code `3`, while `--check` and `--html-only` remain available.
- **Interactive TUI (Stage 4 / MVP 4):** Passing `--tui` exits with code `2` explaining that the interactive Textual TUI and TUI batch queue (powered by the shared `pipeline.py` batch engine) are scheduled for MVP 4.
