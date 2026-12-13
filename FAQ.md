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
When `font` ends with `.ttf` or `.otf`, `mdcv2pdf` verifies that the local font file exists on disk and embeds an offline `file://` `@font-face` rule. Verify the path relative to the config file or current working directory, or use a system font family name (e.g., `DejaVu Sans`).

---

## Testing Procedures

### Running the Automated Test Suite

```bash
# Run the full pytest suite
pytest -v

# Run a targeted test module
pytest tests/test_parser.py -v
```

### Inspecting Rendered HTML Locally

1. Generate standalone HTML with `--html-only`:
   ```bash
   cv2pdf examples/alex-morgan-cv.md --config examples/variant.yaml --html-only --out out/preview.html
   ```
2. Open `out/preview.html` in any web browser and use **Print Preview** to inspect page size, margins, `@page` footer/header margin boxes, typography, and non-hyphenated line wrapping.
3. Verify determinism by running the exact same `--html-only` command twice and comparing SHA-256 hashes (`sha256sum`) — outputs are guaranteed byte-identical.

---

## Current MVP Limitations (MVP 1 — Stage 1: HTML First)

MVP 1 implements **Stage 1 (HTML First)** of the progressive rendering plan:

- **PDF Generation (Stage 2 / MVP 2):** Running `cv2pdf input.md` without `--html-only` or `--check` validates the document first (exit `2` if invalid) and then exits with code `3` explaining that offline PyMuPDF (`fitz.Story`) PDF rendering and page-count warnings are scheduled for MVP 2.
- **Optional Fallback Backend & Batch CLI (Stage 3 / MVP 3):** Template-declared optional WeasyPrint fallback rendering and CLI multi-file batch mode (`--out-dir`) are scheduled for MVP 3.
- **Interactive TUI & Distribution Packaging (Stage 4 / MVP 4):** Passing `--tui` exits with code `2` explaining that the interactive Textual TUI, multi-file batch queue, and cross-platform `dist/` packages are scheduled for MVP 4.
