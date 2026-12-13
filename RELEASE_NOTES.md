# Release Notes — `mdcv2pdf` (`cv2pdf`)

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
