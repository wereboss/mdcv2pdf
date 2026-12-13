# Specification: `mdcv2pdf` (`cv2pdf`) — MVP 1 (Stage 1: HTML First)

- **Target Release:** `v0.1.0`
- **Authoritative Directive:** [`md-cv-to-pdf-requirement-directive.md`](file:///workspace/md-cv-to-pdf-requirement-directive.md) (including Section 10 Agreed Amendments & Section 11 Personal Template and Print Furniture)
- **Starter Personal Template Reference:** [`template.html`](file:///workspace/template.html)
- **Delivery Stage:** Stage 1 of 4 (Section 10.3 Progressive Rendering Approach — HTML First)

---

## 1. Current Baseline

This is **MVP 1 (Greenfield Initialization)**. No prior MVPs have been released yet.

- **Established inputs in `/workspace`:**
  - Authoritative requirement directive: `/workspace/md-cv-to-pdf-requirement-directive.md`
  - User personal starter HTML template: `/workspace/template.html`
- **Features delivered prior to MVP 1:** None.
- **Documentation contract:** Starting in MVP 1, `README.md` and `FAQ.md` are established as living documents. Every subsequent MVP must extend—never overwrite or remove—previously documented architecture, extension points, and CLI/template contracts.

---

## 2. MVP 1 Scope & Objectives

MVP 1 delivers a complete, standalone, 100% offline **Markdown → validated model → Jinja2 HTML** pipeline with full configuration cascade, section control, print furniture `@page` CSS rules, 5 templates (`classic`, `modern`, `compact`, `letter`, plus personal `srinath`), and the `cv2pdf` CLI (`--check`, `--html-only`, `--list-templates`, and all styling/section/print-furniture flags).

### In Scope for MVP 1
1. Python package structure (`mdcv2pdf`), `pyproject.toml` exposing the `cv2pdf` console script, and pinned offline `requirements.txt`.
2. Structured Markdown parser supporting:
   - Optional YAML frontmatter (preserving unknown keys and physical file line numbers).
   - Header block (`# Name`, optional headline, verbatim contact line(s)).
   - Generic `## Section` blocks.
   - Hybrid entry headers: **Form 1** (pipe-delimited `###`) and **Form 2** (bold entry line), both parsing into the same `Entry` dataclass.
   - Bullet lists (`- ` / `* ` with wrapped continuation lines) and prose paragraphs (preserving line breaks in `## Closing`).
   - Cover letter sections (`## Metadata` `Key: Value`, `## Salutation`, `## Body`, `## Closing`).
   - Single-pass inline Markdown rendering (`**bold**`, `*italic*`, `` `code` ``, `[label](url)`) with exact text fidelity and zero smart typography / introduced characters.
3. Strict `file:line: message` validator (exit code `2`, zero output files written on any validation/input error).
4. Two-phase 5-layer configuration cascade:
   `built-in defaults` → `template defaults.yaml` → `YAML frontmatter` → `config file (.yaml/.yml/.json)` → `CLI flags`.
5. Case-insensitive section filtering (`include_sections`, `exclude_sections`) and deterministic ordering (`section_order`).
6. Print furniture configuration (`footer`, `header`) emitted exclusively inside `@page` CSS margin boxes in `<style>` (never in `<body>`).
7. Zero-code template discovery (`templates/<name>/` + `--templates-dir`).
8. Jinja2 HTML renderer and 5 templates: `classic`, `modern`, `compact`, `letter`, and `srinath`.
9. CLI (`cv2pdf`) supporting `--check`, `--html-only`, `--list-templates`, `--config`, `--template`, `--out`, `--templates-dir`, `--footer`, `--header`, and all styling/section override flags.
10. Private GitHub repository `wereboss/mdcv2pdf` initialization, strict security `.gitignore`, generic example fixtures, living `README.md` & `FAQ.md`, and comprehensive `pytest` suite.

### Explicitly Out of Scope for MVP 1
- PDF generation via PyMuPDF `fitz.Story` and page-count calculation/warnings (Stage 2 / MVP 2).
- Optional WeasyPrint fallback backend and CLI multi-file `--out-dir` batch mode (Stage 3 / MVP 3).
- Interactive Textual TUI and cross-platform distribution packaging (Stage 4 / MVP 4).

---

## 3. Repository & Package Architecture

```text
/workspace/
├── pyproject.toml
├── requirements.txt
├── .gitignore
├── README.md
├── FAQ.md
├── spec.md
├── md-cv-to-pdf-requirement-directive.md
├── src/
│   └── mdcv2pdf/
│       ├── __init__.py
│       ├── __main__.py
│       ├── models.py          # Typed dataclasses & Template-facing accessors
│       ├── inline.py          # Single-pass inline Markdown tokenizer & validator
│       ├── parser.py          # Frontmatter + Hybrid Form 1/Form 2 Markdown parser
│       ├── validator.py       # Semantic & template-aware validation (file:line)
│       ├── config.py          # Two-phase 5-layer config cascade & section filtering
│       ├── templates.py       # Template discovery (built-in + --templates-dir)
│       ├── renderer.py        # Jinja2 HTML rendering & @page print furniture CSS
│       ├── pipeline.py        # Shared core orchestration (check, render_html)
│       ├── errors.py          # Structured ValidationError (exit 2) & RenderError (exit 3)
│       └── cli.py             # argparse CLI entry point (`cv2pdf`)
├── templates/
│   ├── classic/
│   │   ├── template.html
│   │   └── defaults.yaml
│   ├── modern/
│   │   ├── template.html
│   │   └── defaults.yaml
│   ├── compact/
│   │   ├── template.html
│   │   └── defaults.yaml
│   ├── letter/
│   │   ├── template.html
│   │   └── defaults.yaml
│   └── srinath/
│       ├── template.html
│       └── defaults.yaml
├── examples/
│   ├── alex-morgan-cv.md
│   ├── alex-morgan-hybrid-cv.md
│   ├── alex-morgan-letter.md
│   └── variant.yaml
└── tests/
    ├── conftest.py
    ├── test_parser.py
    ├── test_inline.py
    ├── test_validator.py
    ├── test_config.py
    ├── test_templates.py
    ├── test_renderer.py
    ├── test_cli.py
    └── test_genericity_and_docs.py
```

### Pinned Offline Dependencies (`requirements.txt`)
Pin exact versions installed in the local Python environment. MVP 1 core runtime requires only:
- `Jinja2==<pinned>`
- `MarkupSafe==<pinned>`
- `PyYAML==<pinned>`
- Dev/Test: `pytest==<pinned>`

No network calls, no remote fonts, no telemetry, no system/OS libraries.

---

## 4. Core Data Models (`src/mdcv2pdf/models.py`)

All parsed content is represented as typed Python `dataclass` objects—no regex or string substitution over HTML. The model MUST satisfy both Section 3.1's typed domain objects and the template contract used in `/workspace/template.html`.

```python
@dataclass(frozen=True)
class Header:
    name: str
    headline: Optional[str] = None
    contact_lines: tuple[str, ...] = ()
    line_number: int = 1

    @property
    def contact(self) -> str:
        """Verbatim contact text joined by newline (empty string if none)."""
        return "\n".join(self.contact_lines)


@dataclass(frozen=True)
class MetadataItem:
    key: str
    value: str
    line_number: int


@dataclass(frozen=True)
class BulletItem:
    text: str            # Exact verbatim Markdown text (after stripping `- ` / `* `)
    html: Markup         # Safely escaped HTML with inline formatting rendered
    line_number: int

    def __html__(self) -> str:
        """Allows Jinja2 `<li>{{ item }}</li>` with autoescape=True to render inline HTML safely."""
        return str(self.html)

    def __str__(self) -> str:
        return self.text


@dataclass(frozen=True)
class Paragraph:
    text: str                         # Exact verbatim text
    html: Markup                      # Safely escaped HTML with inline formatting rendered
    lines: tuple[str, ...] = ()       # Preserved individual lines (used e.g. in ## Closing)
    line_number: int = 1
    type: Literal["paragraph"] = "paragraph"


@dataclass(frozen=True)
class BulletList:
    items: tuple[BulletItem, ...]
    line_number: int = 1
    type: Literal["bullets"] = "bullets"


@dataclass(frozen=True)
class Entry:
    title: str
    organisation: Optional[str] = None
    dates: Optional[str] = None
    location: Optional[str] = None
    source_form: Literal["pipe", "bold"] = "pipe"
    raw_bold: Optional[str] = None    # Form 2 verbatim bold span before org/title split
    line_number: int = 1
    type: Literal["entry"] = "entry"


@dataclass(frozen=True)
class MetadataBlock:
    items: tuple[MetadataItem, ...]
    line_number: int = 1
    type: Literal["metadata"] = "metadata"

    @property
    def text(self) -> str:
        return "\n".join(f"{item.key}: {item.value}" for item in self.items)

    @property
    def as_dict(self) -> dict[str, str]:
        return {item.key: item.value for item in self.items}


SectionBlock = Union[Entry, BulletList, Paragraph, MetadataBlock]


@dataclass(frozen=True)
class Section:
    title: str
    blocks: tuple[SectionBlock, ...]
    line_number: int = 1


@dataclass(frozen=True)
class Document:
    header: Header
    sections: tuple[Section, ...]
    frontmatter: dict[str, Any] = field(default_factory=dict)
    frontmatter_lines: dict[str, int] = field(default_factory=dict)  # key -> 1-indexed file line
    letter_metadata: tuple[MetadataItem, ...] = ()
    source_path: Optional[Path] = None

    # Compatibility accessors matching /workspace/template.html
    @property
    def name(self) -> str:
        return self.header.name

    @property
    def headline(self) -> Optional[str]:
        return self.header.headline

    @property
    def contact(self) -> str:
        return self.header.contact

    @property
    def contact_lines(self) -> tuple[str, ...]:
        return self.header.contact_lines

    def get_section(self, title: str) -> Optional[Section]:
        """Case-insensitive lookup of a section by heading title."""
        target = title.strip().lower()
        for section in self.sections:
            if section.title.strip().lower() == target:
                return section
        return None

    def get_metadata(self, key: str) -> Optional[str]:
        """Case-insensitive lookup in unified letter metadata."""
        target = key.strip().lower()
        for item in self.letter_metadata:
            if item.key.strip().lower() == target:
                return item.value
        return None
```

### Model Design Guarantees
- `section.blocks` is a flat ordered sequence of `Entry`, `BulletList`, `Paragraph`, and `MetadataBlock` blocks so `/workspace/template.html`'s `{% for block in section.blocks %}` loop renders every entry, bullet list, and paragraph in exact document order without dropping content.
- Both Form 1 (`### ...`) and Form 2 (`**...** — ...`) produce an `Entry` block with identical field semantics (`title`, `organisation`, `dates`, `location`).
- `Paragraph.lines` preserves multi-line breaks (essential for `## Closing` such as `Yours faithfully,\nAlex Morgan`), while standard wrapped prose joins continuation lines with a single space.

---

## 5. Markdown Parser & Exact Text Fidelity (`src/mdcv2pdf/parser.py`, `src/mdcv2pdf/inline.py`)

### 5.1 File Reading & Polymorphic Safety
- Separate `parse_file(path: Path) -> Document` and `parse_text(content: str, source_name: str = "<input>") -> Document` explicitly.
- Read files strictly as UTF-8 (`encoding="utf-8"`). Invalid UTF-8 or unreadable/missing files raise `ValidationError` (`file:1: ...`, exit code `2`).
- Strip UTF-8 BOM (`\ufeff`) if present; normalize `\r\n` / `\r` line endings to `\n` while preserving 1-indexed physical line numbers.
- **Lesson Learned Guard:** Never call `Path(value).is_file()` or `os.path.exists()` on arbitrary strings without guarding `"\n" not in value and len(value) < 1024` and catching `(OSError, ValueError)`.

### 5.2 Optional YAML Frontmatter
- Recognized only when line 1 is exactly `---` (ignoring trailing horizontal whitespace).
- Scans for a closing `---` line.
  - Missing closing `---` → `ValidationError` at line 1: `unclosed YAML frontmatter block`.
  - YAML syntax error (`yaml.YAMLError`) → `ValidationError` at physical line `mark.line + 2` (or line 1 if unavailable).
  - Non-mapping root (e.g., list, scalar) → `ValidationError` at line 1: `YAML frontmatter must be a key-value mapping`.
  - Empty frontmatter (`---\n---`) → valid empty dict `{}`.
- Track each top-level key's 1-indexed physical line number in `document.frontmatter_lines` so config validation errors on frontmatter keys report exact `file:line` locations.
- **Line Number Preservation:** Markdown body parsing begins at physical line `closing_delimiter_line + 1`. All subsequent `line_number` attributes and validation errors MUST report the physical line number in the original file.
- **Unknown Keys:** Preserved verbatim in `document.frontmatter` and accessible to templates; never treated as errors.
- **Content Boundary:** Frontmatter never appears in body output unless a template explicitly renders a metadata field (e.g., `letter` template rendering `date`, `recipient`, `organisation`, `address`, `subject`).

### 5.3 Header Block Parsing
Before the first `## ` heading:
1. First non-blank line MUST be a single `# Full Name` (H1).
   - Missing H1, non-H1 content before H1, or a second `# ` anywhere later in the file → `ValidationError` (`file:line`).
   - Empty `#` with no text → `ValidationError` (`file:line: heading text cannot be empty`).
2. Lines between H1 and the first `## ` heading:
   - Any `###` (or deeper heading) before the first `##` → `ValidationError` (`file:line: unexpected heading depth before first section`).
   - Headline vs. Contact classification (deterministic, verbatim):
     - If a non-empty line immediately follows H1 (line `h1_line + 1`, no blank line):
       - If further non-empty lines exist before the first `##`: that immediate line is `headline`, and all subsequent non-empty lines before `##` are `contact_lines`.
       - If it is the *only* non-empty line before `##`: classify as `contact_lines` if it contains `@` or `|`; otherwise classify as `headline`.
     - If a blank line immediately follows H1:
       - Split remaining non-empty lines before `##` into blank-line-separated blocks.
       - If there is 1 block → `contact_lines` (`headline = None`).
       - If there are ≥2 blocks and block 1 is a single line containing neither `@` nor `|` → block 1 is `headline`, remaining blocks' non-empty lines are `contact_lines`.
       - Otherwise → all non-empty lines are `contact_lines`.
   - Every contact line and headline is preserved **verbatim** (trimmed only of leading/trailing line whitespace; internal spacing like `  |  ` is preserved untouched).

### 5.4 Heading Depth Rules
Match headings with a single anchored regex `^(#{1,6})(?:\s+(.*))?$` (longest/exact prefix match — no sequential `#` prefix collisions):
- `#` (depth 1): allowed once at document start only.
- `##` (depth 2): starts a new `Section`. At least one `##` section is required.
- `###` (depth 3): Form 1 structured entry inside a `##` section.
- `####` or deeper (depth ≥ 4): `ValidationError` (`file:line: unsupported heading depth (level N); maximum supported depth is ###`).
- Empty heading text for `#`, `##`, or `###`: `ValidationError` (`file:line: empty heading`).

### 5.5 Hybrid Entry Parsing (Form 1 & Form 2)
Both forms may be mixed freely in one document and parse into the exact same `Entry` dataclass.

#### Form 1 — Pipe-Delimited `###` Heading
Split heading text on `|`, stripping surrounding whitespace from each segment:
- **Fewer than 2 segments** → `ValidationError` (`file:line: entry header requires 2 to 4 pipe-delimited fields`).
- **More than 4 segments** → `ValidationError` (`file:line: entry header has too many fields (maximum 4)`).
- **Any empty segment** (e.g., `### Role | | 2022`) → `ValidationError` naming the empty field (`title`, `organisation`, `dates`, or `location`).
- Mapping:
  - 2 fields: `(title, dates)` (`organisation=None, location=None`)
  - 3 fields: `(title, organisation, dates)` (`location=None`)
  - 4 fields: `(title, organisation, dates, location)`
- Consecutive `###` lines with no intervening blank line or bullets (as in Example A's Education section) each emit their own `Entry` block.

#### Form 2 — Bold Entry Line
A standalone non-bullet, non-heading line (outside `## Metadata`) is recognized as a Form 2 `Entry` if and only if:
1. It begins with `**` and has a matching closing `**` containing non-empty text (no nested `**` inside), AND
2. After the closing `**`, either:
   - **Form 2a:** The remainder starts with a spaced separator (` — `, ` – `, ` - `, or ` | `) followed by non-empty text (dates and optional ` | location`), OR
   - **Form 2b:** The remainder is empty AND the bold span contains a spaced separator (` — `, ` – `, or ` - `) AND does not end with `:` or `.`.
   (Lines like `**Note:** Available immediately.` or `**Strong experience** in distributed systems.` do NOT match and are parsed as normal `Paragraph` blocks.)

Field extraction for Form 2 (exact text fidelity):
- `raw_bold` = exact text inside `**...**`.
- Inside `raw_bold`, check for spaced separators (` — `, ` – `, ` - `):
  - If **exactly one** separator occurs with non-empty left and right halves:
    - `organisation` = left half (stripped), `title` = right half (stripped).
  - Otherwise (0 or >1 separators — ambiguous):
    - `title` = `raw_bold` verbatim, `organisation` = `None`.
- Trailing text after the closing `**` and its leading separator (if Form 2a):
  - If it contains ` | ` splitting into exactly 2 non-empty parts → `dates` = part 1, `location` = part 2.
  - Otherwise → `dates` = trailing text (stripped), `location` = `None`.
- No characters inside any extracted field are introduced, removed, rearranged, or converted.

### 5.6 Section Body Blocks (Bullets, Paragraphs, Metadata)
- **Bullet Lists (`- ` or `* `):**
  - Adjacent bullet items group into a single `BulletList` block.
  - Indented continuation lines (leading 2+ spaces or tab, not starting a new `- `/` * ` bullet or heading) append to the active bullet item joined by a single space (supporting wrapped bullets as in Example A).
  - Empty bullet (`-` or `*` with no text) → `ValidationError` (`file:line: empty bullet item`).
- **Metadata Section (`## Metadata`, case-insensitive):**
  - Each non-blank line must match `Key: Value` (split on first `:`, both `Key` and `Value` non-empty after stripping).
  - Malformed line (missing `:` or empty key/value) → `ValidationError` (`file:line: metadata entry must be in 'Key: Value' format`).
  - Produces a `MetadataBlock` inside the `Metadata` section AND merges into `document.letter_metadata`.
  - **Unified Letter Metadata Precedence:** Recognised letter frontmatter keys (`date`, `recipient`, `organisation`, `address`, `subject`) seed `document.letter_metadata`; items in `## Metadata` override matching keys (case-insensitive) and append any additional custom keys in document order.
- **Prose Paragraphs:**
  - Consecutive non-blank plain lines form a `Paragraph` block.
  - `lines` stores each raw trimmed line; `text` joins lines with `" "` (for standard wrapped prose as in Example C `## Body`), while `## Closing` templates render `block.lines` with `<br>` so signature lines (`Yours faithfully,` / `Alex Morgan`) stay on separate lines.

### 5.7 Single-Pass Inline Markdown & Exact Text Fidelity (`src/mdcv2pdf/inline.py`)
- **Lesson Learned Guard:** NEVER use sequential regex passes (which cause cascading token collisions). Implement a single-pass scanner/regex tokenizer with strict priority:
  1. Inline code: `` `([^`]+)` `` → `<code>{escape(inner)}</code>` (contents are NEVER re-parsed for `*`, `**`, or links!)
  2. Links: `\[([^\]]+)\]\(([^)\s]+)\)` → `<a href="{escape(url)}">{render_inline_no_links(label)}</a>` (allow only safe schemes `http://`, `https://`, `mailto:`, or relative paths; reject `javascript:` schemes with `ValidationError`)
  3. Bold: `\*\*([^*\n]+?)\*\*` → `<strong>{escape(inner)}</strong>` (also support bold-italic `***...***` → `<strong><em>...</em></strong>` matched BEFORE `**` and `*`)
  4. Italic: `(?<!\*)\*([^*\n]+?)\*(?!\*)` → `<em>{escape(inner)}</em>`
  5. All other text segments → `markupsafe.escape(segment)` verbatim.
- **Zero Smart Typography:** Never transform `--`, `---`, `'`, `"`, `...`, or any punctuation. Never insert soft hyphens (`&shy;` / `\u00ad`) or literal dashes.
- **Unclosed Marker Validation:** After matching valid inline tokens, inspect remaining plain text for detectable unclosed markers:
  - Unmatched backtick `` ` `` → `ValidationError` (`file:line: unclosed inline code marker (\`)`).
  - Unmatched `**` → `ValidationError` (`file:line: unclosed bold marker (**)`).
  - Unmatched emphasis `*` adjacent to non-space word characters (e.g. `*unclosed` without spaces on both sides, so literal `2 * 3` is NOT rejected) → `ValidationError` (`file:line: unclosed italic marker (*)`).
  - Unclosed link syntax `[text](url` without closing `)` → `ValidationError` (`file:line: unclosed link syntax`).

---

## 6. Strict Validator & Error Contract (`src/mdcv2pdf/validator.py`, `src/mdcv2pdf/errors.py`)

### Error Format
Every error message emitted to `stderr` MUST follow plain-language located formatting:
- With line number: `<file>:<line>: <clear plain-language problem>`
- File-level (missing file, missing template, unreadable config): `<file>: <clear plain-language problem>` (or `<problem>` when no file applies)

### Complete Validation Checklist (All → Exit Code `2`, Zero Files Written)
1. Input Markdown file missing, unreadable, directory instead of file, or invalid UTF-8.
2. Malformed, unclosed, or non-mapping YAML frontmatter.
3. Missing `# Name` H1, content before H1, empty H1, or multiple H1 headings.
4. No `##` sections present in document.
5. Empty `##` or `###` heading, or unsupported heading depth (`####`+, or `###` before first `##`).
6. Malformed Form 1 `###` entry header (<2 fields, >4 fields, or any empty pipe segment).
7. Empty bullet item (`-` / `*`).
8. Malformed `## Metadata` line (not `Key: Value`).
9. Detectable unclosed inline formatting markers or unsafe link scheme.
10. Missing/unreadable `--config` file, invalid YAML/JSON syntax, or non-mapping config root.
11. Unknown or invalid configuration keys/values in `--config` or CLI flags (note: unknown keys in YAML frontmatter are *allowed* and preserved per Section 10.2; unknown keys in `--config` files SHOULD fail validation with a clear message so typos like `margns:` are caught!).
12. Invalid `page_size`, `margins`, `font_size`, `line_height`, `spacing`, `accent_color`, `page_count_target`, `footer`, or missing local `.ttf`/`.otf` font file.
13. Missing or invalid `--template` / `--templates-dir` (template folder not found or missing `template.html`).
14. Template-specific structural rule: when effective template has `document_type: letter` (including `letter`), document MUST contain a non-empty `## Body` section (else `<file>:1: letter template requires a '## Body' section`).
15. Section filtering resulting in zero active sections (e.g., `--include NonExistent`) → `ValidationError` (`<file>: no sections remain after applying include/exclude filters`).

---

## 7. Configuration Cascade & Section Control (`src/mdcv2pdf/config.py`)

### 7.1 Two-Phase 5-Layer Cascade (Lowest → Highest Priority)
Because Layer 2 (`templates/<name>/defaults.yaml`) depends on which template is selected:

- **Phase 1 — Resolve Effective Template Name:**
  `built-in ("classic")` < `frontmatter["template"]` < `config_file["template"]` < `cli_overrides["template"]`
- **Phase 2 — Load Template Defaults & Merge All 5 Layers:**
  1. **Built-in application defaults**
  2. **Selected template defaults** (`templates/<effective_template>/defaults.yaml`)
  3. **Document YAML frontmatter** (only recognised config keys; unknown keys remain in `document.frontmatter`)
  4. **Variant configuration file** (`--config path.yaml|.yml|.json`)
  5. **Explicit CLI flags** (only flags explicitly supplied on the command line)

Deep-merge rule for `margins`:
- A scalar string (e.g., `"15mm"`) expands to `{"top": "15mm", "right": "15mm", "bottom": "15mm", "left": "15mm"}`.
- A partial dict (e.g., `{"top": "10mm"}`) merges onto the previous layer's `margins` dict so unspecified sides inherit cleanly.

### 7.2 Recognised Configuration Schema & Built-In Defaults

| Key | Type | Built-In Default | Validation & Normalization |
| --- | --- | --- | --- |
| `template` | `str` | `"classic"` | Non-empty template name discovered in templates search path |
| `page_size` | `str` | `"A4"` | `"A4"`, `"Letter"` (case-insensitive), or `"<W><unit> x <H><unit>"` / `"<W><unit> <H><unit>"` (`mm`, `cm`, `in`, `pt`, `px`). Normalized CSS value `css_page_size` converts `"210mm x 297mm"` → `"210mm 297mm"`. |
| `margins` | `str \| dict` | `15mm` all sides | Scalar length or mapping of `top`/`right`/`bottom`/`left` with valid CSS length (`mm`, `cm`, `in`, `pt`, `px`, ≥ 0). |
| `font` | `str` | `"DejaVu Sans"` | System font family/stack OR path to existing local `.ttf`/`.otf` file. Guard path check against newlines/length and `(OSError, ValueError)`. If local font file exists, generate `@font-face` using `file://` URI. |
| `font_size` | `str` | `"10pt"` | Positive CSS length (`pt`, `px`, `mm`, `em`, `rem`). |
| `line_height` | `float` | `1.35` | Positive float in `[0.8, 3.5]`. |
| `spacing` | `str` | `"normal"` | `"compact"`, `"normal"`, `"relaxed"`, or explicit positive CSS length (`pt`, `mm`, `px`, `em`, `rem`). Resolves CSS spacing tokens (`section_gap`, `entry_gap`, `paragraph_gap`, `bullet_gap`). |
| `accent_color` | `str` | `"#1f4e79"` | Valid CSS hex colour `#RGB` or `#RRGGBB`. |
| `section_order` | `list[str]` | `[]` | Ordered list of section names (case-insensitive match). |
| `include_sections` | `list[str]` | `[]` | Empty = all sections; otherwise case-insensitive allow-list. |
| `exclude_sections` | `list[str]` | `[]` | Case-insensitive omit-list applied after `include_sections`. |
| `page_count_target` | `int \| None` | `2` | Positive integer `>= 1` (or `None` to disable target). Stored in resolved config for Stage 2. |
| `output` | `str \| None` | `None` | Target output path (in `--html-only`, `.pdf` suffix is replaced by `.html` unless `--out` explicitly specifies a path). |
| `footer` | `str` | `"name-and-page-numbers"` | Enum: `"name-and-page-numbers"`, `"page-numbers"`, `"none"`. |
| `header` | `str` | `"none"` | `"none"` (off) or any non-empty string rendered in `@top-center`. |
| `document_type` | `str` | `"cv"` | Template hint in `defaults.yaml`: `"cv"` or `"letter"` (optional). |

### 7.3 Section Control Algorithm
Given `document.sections`, `include_sections`, `exclude_sections`, `section_order`:
1. Note: for `document_type == "letter"`, `## Metadata` is consumed as structured metadata and does not participate as a body section unless explicitly requested; regular letter sections (`Salutation`, `Body`, `Closing`) follow normal section rules.
2. If `include_sections` is non-empty: retain only sections whose `title.strip().lower()` is in `{s.strip().lower() for s in include_sections}`.
3. If `exclude_sections` is non-empty: remove sections whose `title.strip().lower()` is in `{s.strip().lower() for s in exclude_sections}`.
4. If `section_order` is non-empty: place matched sections in `section_order` sequence (case-insensitive), followed by any remaining active sections in their original Markdown order.
5. Omitted sections are removed from the filtered `Document` before rendering—guaranteeing zero orphan headings, borders, dividers, or leftover whitespace.

---

## 8. Template System, Print Furniture & Starter Collection

### 8.1 Template Discovery (`src/mdcv2pdf/templates.py`)
- Default search directory: `<repo_root>/templates` (or package-bundled templates path resolved cleanly regardless of CWD).
- Optional `--templates-dir PATH`: searched **first** (allowing custom templates to add new names or override built-in names without modifying code); falls back to built-in `templates/`.
- Any subdirectory containing `template.html` is automatically discovered. `defaults.yaml` is optional (defaults to `{}` if omitted).
- **Zero Code Changes Extensibility:** Dropping `templates/<custom>/template.html` (+ optional `defaults.yaml`) makes `--template <custom>` and `--list-templates` work immediately. No template name (including `srinath`) may ever be hardcoded in Python business logic.

### 8.2 Print Furniture (`@page` CSS Margin Boxes)
Every template (generic and `srinath`) MUST render print furniture through a shared CSS helper/block inside `<style>`'s `@page` rule—**never** in HTML `<body>`:

```css
@page {
  size: {{ css_page_size }};
  margin: {{ config.margins.top }} {{ config.margins.right }} {{ config.margins.bottom }} {{ config.margins.left }};
  {% if print_furniture.header_css %}
  @top-center {
    content: {{ print_furniture.header_css }};
    font-family: {{ css_font_family }};
    font-size: 8pt;
    color: #666666;
  }
  {% endif %}
  {% if print_furniture.footer_css %}
  @bottom-center {
    content: {{ print_furniture.footer_css }};
    font-family: {{ css_font_family }};
    font-size: 8pt;
    color: #666666;
  }
  {% endif %}
}
```

- `footer: name-and-page-numbers` → `content: "<css-escaped document.name> — page " counter(page) " of " counter(pages);`
- `footer: page-numbers` → `content: "page " counter(page) " of " counter(pages);`
- `footer: none` → `@bottom-center` omitted completely.
- `header: "<text>"` → `content: "<css-escaped text>";`
- `header: none` → `@top-center` omitted completely.
- CSS string escaping helper escapes `\`, `"`, and control characters so arbitrary names/headers produce strictly valid CSS.
- Stage 2 empirical check note: Stage 2 will empirically verify whether PyMuPDF renders `@top-center` / `@bottom-center` margin boxes and emit a clear diagnostic / fallback guidance if unsupported (per Section 11.2 & Section 10.3).

### 8.3 Global Template Invariants (All 5 Templates)
1. **No hyphenation:** Every template sets `hyphens: none; -webkit-hyphens: none; -moz-hyphens: none;` on `body` (and inherited elements).
2. **Exact text fidelity in `<body>`:** Templates MUST NOT inject literal dashes (`—`, `–`, `-`), pipes (`|`), or decorative text punctuation between author fields (`title`, `organisation`, `dates`, `location`, `contact_lines`). Visual separation uses CSS layout (flexbox, spacing, alignment, subtle typography weight/color, borders).
3. **Config-driven styling:** All templates honour `page_size`, `margins`, `font`, `font_size`, `line_height`, `spacing`, `accent_color`, `footer`, `header` with zero template edits.
4. **Zero content loss on template switch:** Every CV template renders `name`, `headline`, `contact_lines`, all active `sections`, and every field of `Entry` (`title`, `organisation`, `dates`, `location`), `BulletList`, `Paragraph`, and `MetadataBlock`.
5. **Strict Jinja2 autoescaping:** `Environment(autoescape=True)` so literal `&`, `<`, `>` in user text are escaped safely while `BulletItem.__html__()` and `Paragraph.html` emit trusted inline HTML.
6. **Zero hardcoded personal data:** Every template uses Jinja2 variables only.

### 8.4 Starter Template Collection (5 Templates)

1. **`templates/classic/`** (`defaults.yaml`: `font: "Georgia, 'DejaVu Serif', serif"`, `font_size: 10pt`, `line_height: 1.35`, `margins: 15mm`, `spacing: normal`, `accent_color: "#222222"`, `page_count_target: 2`, `document_type: cv`)
   - Traditional single-column CV: centered header, classic rule below section headings, entry header row with title/organisation on left and dates/location right-aligned via CSS flexbox.
2. **`templates/modern/`** (`defaults.yaml`: `font: "DejaVu Sans, Arial, Helvetica, sans-serif"`, `font_size: 10pt`, `line_height: 1.35`, `margins: 15mm`, `spacing: normal`, `accent_color: "#1f4e79"`, `page_count_target: 2`, `document_type: cv`)
   - Contemporary single-column CV: left-aligned bold accent name, subtle accent bottom border/rules on section headings, clean typographic hierarchy with accent highlights and CSS flex entry headers.
3. **`templates/compact/`** (`defaults.yaml`: `font: "DejaVu Sans, Arial, Helvetica, sans-serif"`, `font_size: 9pt`, `line_height: 1.2`, `margins: 11mm`, `spacing: compact`, `accent_color: "#1f4e79"`, `page_count_target: 1`, `document_type: cv`)
   - High-density single-column CV tuned for fitting more content cleanly onto fewer pages.
4. **`templates/letter/`** (`defaults.yaml`: `font: "DejaVu Sans, Arial, Helvetica, sans-serif"`, `font_size: 10.5pt`, `line_height: 1.4`, `margins: 20mm`, `spacing: normal`, `accent_color: "#1f4e79"`, `page_count_target: 1`, `document_type: letter`)
   - Formal cover letter layout: sender header (`name`, `headline`, `contact_lines`), structured metadata block rendered from unified `document.letter_metadata` (date, recipient, organisation, address, subject, plus any extra keys), `Salutation`, `Body` paragraphs, and `Closing` with preserved line breaks (`<br>`).
5. **`templates/srinath/`** (`defaults.yaml`: `font: "Arial, Helvetica, sans-serif"`, `font_size: 10pt`, `line_height: 1.25`, `margins: 12.7mm`, `spacing: compact`, `accent_color: "#444444"`, `page_count_target: 2`, `document_type: cv`, `footer: name-and-page-numbers`, `header: none`)
   - Faithfully reproduces `/workspace/template.html`'s visual layout:
     - Centered name at `20pt`, centered contact line, centered italic headline (matching `/workspace/template.html` order: name → contact → italic headline).
     - Section headings at `11pt` with full-width bottom rule (`1px solid {{ config.accent_color }}`, defaulting to `#444444`).
     - Body font/size/line-height driven by `config.*` (defaulting to Arial `10pt`, `1.25`, A4, `12.7mm` margins), compact bullets, `hyphens: none`.
     - Renders all `Entry` fields cleanly with zero content loss across both Form 1 and Form 2 (uses `block.raw_bold` if Form 2, or `block.title` + `block.organisation` if Form 1, alongside `block.dates` and `block.location` separated cleanly via CSS layout/spacing with zero injected literal dashes in `<body>`).
     - Also cleanly renders cover-letter sections if used with a cover letter (e.g., `## Closing` line breaks preserved, `## Metadata` rendered cleanly).

---

## 9. CLI Specification (`cv2pdf`) & Exit Codes (`src/mdcv2pdf/cli.py`)

### Command Synopsis
```bash
cv2pdf [INPUT] [OPTIONS]
```

### Supported Flags in MVP 1

| Flag | Argument | Description |
| --- | --- | --- |
| `INPUT` | `PATH` (optional when `--list-templates` is used) | Path to input Markdown CV or cover letter |
| `--config` | `PATH` | Variant configuration file (`.yaml`, `.yml`, or `.json`) |
| `--template` | `NAME` | Override template name from collection |
| `--out` | `PATH` | Output file path (HTML path when `--html-only` is used) |
| `--html-only` | flag | Render and write intermediate HTML only |
| `--check` | flag | Validate Markdown, config, and template without writing any files |
| `--list-templates` | flag | List discovered templates (name, type, defaults summary) and exit `0` |
| `--templates-dir` | `PATH` | Additional/override templates directory |
| `--page-size` | `VALUE` | Override page size (`A4`, `Letter`, `"210mm x 297mm"`) |
| `--margins` | `VALUE` | Override margins (e.g., `15mm`) |
| `--font` | `VALUE` | Override font family or local `.ttf`/`.otf` path |
| `--font-size` | `VALUE` | Override base font size (e.g., `10pt`) |
| `--line-height` | `FLOAT` | Override line height (e.g., `1.25`) |
| `--spacing` | `VALUE` | Override spacing (`compact`, `normal`, `relaxed`, or CSS length) |
| `--accent-color` | `HEX` | Override accent hex colour (e.g., `#1f4e79`) |
| `--section-order` | `LIST` | Comma-separated section order override |
| `--include` | `LIST` | Comma-separated sections to include |
| `--exclude` | `LIST` | Comma-separated sections to omit |
| `--page-target` | `INT` | Override target page count |
| `--footer` | `MODE` | Override print footer (`name-and-page-numbers`, `page-numbers`, `none`) |
| `--header` | `TEXT` | Override print header (`"<text>"` or `none`) |
| `--tui` | flag | Reserved for Stage 4; in MVP 1 prints clear stage notice and exits `2` |

### Output Formatting & Exit Codes

| Exit Code | Condition | Behaviour |
| --- | --- | --- |
| `0` | Success (`--check` valid, `--html-only` wrote HTML, `--list-templates`) | Prints concise confirmation to `stdout`. For `--check`: `Valid. Template: <name>. Sections: <s1, s2, ...>. No files written.` For `--html-only`: `Wrote <path>`. |
| `2` | Validation or input error (malformed Markdown, invalid config, missing input/config/template, missing required CLI input, `--tui` unavailable in MVP 1) | Prints plain-language located error (`file:line: message` where applicable) to `stderr`. **Zero output files created or modified.** |
| `3` | Rendering error (template render exception, output write error, or PDF render requested without `--html-only`/`--check` in MVP 1) | Prints clear diagnostic to `stderr` (for MVP 1 default PDF invocation: explains Stage 1 HTML-first scope and suggests `--html-only` or `--check`). **Zero partial files written.** |

### Default HTML Output Path Resolution (`--html-only`)
1. If `--out PATH` is specified → write to `PATH` verbatim.
2. Else if `config.output` is specified → if its suffix is `.pdf`, replace suffix with `.html`; otherwise use `config.output` verbatim.
3. Else → write to `<cwd>/<input_stem>.html`.
4. Parent directories are created automatically (`mkdir(parents=True, exist_ok=True)`) only *after* validation and rendering succeed in memory (atomic-safe: zero files written on error).

---

## 10. Repository Hygiene, Security & Living Documentation

### Git & Security Hygiene
- Initialize local Git repository on branch `main` and link to private GitHub repository `wereboss/mdcv2pdf`.
- Never store tokens or credentials in `.git/config` or any tracked file.
- `.gitignore` MUST strictly exclude:
  - Secrets: `.env`, `.env.*`, `*.env`, `*.pem`, `*.key`
  - Agent/runtime dirs: `.gemini/`, `global_agents/`, `.agents/`, `.agent/`, `.agy/`
  - Python artifacts: `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `.venv/`, `venv/`, `*.egg-info/`, `build/`, `dist/`
  - Local build outputs: `out/`
- Retain in Git: `md-cv-to-pdf-requirement-directive.md`, `spec.md`, `README.md`, `FAQ.md`, `pyproject.toml`, `requirements.txt`, `src/`, `templates/`, `examples/`, `tests/`.
- Exclude superseded older draft files (`Revised directive.txt`, `requirement-directive.md`, `md-cv-to-pdf-requirement-directive.old`) from Git tracking (via `.gitignore` or leaving untracked) unless explicitly requested otherwise, after confirming no personal data is committed.

### Strict Genericity Rule
- All code under `src/`, generic templates (`classic`, `modern`, `compact`, `letter`), `examples/`, `tests/`, `README.md`, and `FAQ.md` MUST contain zero real person, employer, or application names (use fictional generic names such as `Alex Morgan`, `Example Bank`, `Example University`).
- `templates/srinath/` contains zero hardcoded personal data (Jinja2 placeholders only) and zero special-casing in Python code.

### Required Living Documentation (Coder Must Create & Maintain)
1. **`README.md`** — Must contain stable, preserved sections:
   - Project Overview & Philosophy (single source of truth, separation of concerns, offline-first, exact text fidelity)
   - Installation & Setup (`venv`, pinned `requirements.txt`, editable install `pip install -e .`)
   - Architecture Overview (pipeline stages, core modules, typed dataclass model)
   - Markdown Convention (CV Hybrid Form 1 & Form 2, Cover Letter, YAML Frontmatter)
   - Configuration Schema & 5-Layer Cascade (including `footer`/`header` print furniture)
   - Templates Collection & Adding Custom Templates (`templates/<name>/` zero-code extension contract)
   - CLI Usage & Worked Examples (`--check`, `--html-only`, `--list-templates`, exit codes)
2. **`FAQ.md`** — Must contain:
   - Common Validation Errors & Troubleshooting (`file:line` error guide, frontmatter tips, Form 2 ambiguity)
   - Testing Procedures (`pytest` commands, verifying HTML output in a browser)
   - Current MVP Limitations (MVP 1 is Stage 1 HTML-only; PDF engine arrives in MVP 2, optional WeasyPrint fallback & batch CLI in MVP 3, Textual TUI & packaging in MVP 4)

---

## 11. MVP 1 Acceptance Criteria & Verification Matrix

MVP 1 is complete only when all items below pass automated `pytest` verification:

1. **Hybrid Parsing (Form 1 + Form 2 + Mixed):**
   - Form 1 (2-, 3-, and 4-field `###`), Form 2 (`**Org — Role** — Dates`, ambiguous bold span preserved verbatim), mixed documents, wrapped bullets, prose paragraphs, and `## Closing` line breaks parse accurately into typed dataclasses.
2. **YAML Frontmatter & Physical Line Numbers:**
   - Valid frontmatter sets config & letter metadata; unknown keys are preserved without error; validation errors after frontmatter report exact 1-indexed physical file line numbers; malformed/unclosed frontmatter exits `2` with no output.
3. **Exact Text Fidelity & Zero Introduced Characters:**
   - `--`, `---`, straight quotes `'..."`, `...`, `&`, `<`, `>`, and inline `` `*code*` `` survive untouched into rendered HTML with zero smartypants conversion, zero soft hyphens, `hyphens: none` in CSS, and zero template-injected punctuation (`—`, `–`, `-`, `|`) in HTML `<body>` across all 5 templates.
   - Single-pass inline Markdown handles `**bold**`, `*italic*`, `***bold italic***`, `` `code` ``, and `[label](url)` without sequential regex collision bugs.
4. **Strict Validation & Exit Code `2`:**
   - All error cases (missing/duplicate H1, empty heading, no `##`, `####` depth, `###` before `##`, empty pipe field, <2 or >4 pipe fields, malformed `## Metadata`, unclosed inline markers, missing config/template/font, letter missing `## Body`, empty filtered sections) fail with `file:line: message`, exit code `2`, and write zero files.
5. **5-Layer Configuration Cascade:**
   - Verified precedence: built-in < template `defaults.yaml` < frontmatter < `--config` (YAML & JSON) < CLI flags, including two-phase template selection and partial `margins` overrides.
6. **Template Discovery, Switching & Extensibility:**
   - `--list-templates` discovers all 5 templates (`classic`, `modern`, `compact`, `letter`, `srinath`).
   - Switching `--template` across `classic`, `modern`, `compact`, and `srinath` preserves 100% of document content (zero lost `organisation`, `location`, `dates`, bullets, or sections).
   - Dropping a brand-new template folder into a temp `--templates-dir` works immediately with zero code changes.
7. **Section Control & Styling Overrides:**
   - `--include`, `--exclude`, and `--section-order` (case-insensitive) cleanly omit/reorder sections with zero orphan headings or empty wrappers.
   - Changing `--font`, `--font-size`, `--line-height`, `--spacing`, `--accent-color`, `--margins`, `--page-size` updates rendered CSS across templates (including `srinath`) without editing template files.
8. **Cover Letter Pipeline:**
   - Generic cover letter renders cleanly via `--template letter` using both `## Metadata` and frontmatter metadata keys, preserving `## Closing` line breaks.
9. **Print Furniture (`@page` Margin Boxes):**
   - Default `footer: name-and-page-numbers`, `footer: page-numbers`, `footer: none`, `header: "<text>"`, and `header: none` emit exact `@page` `@bottom-center` / `@top-center` CSS rules inside `<style>` (with CSS escaping) and NEVER inject furniture text into `<body>`.
10. **Validation-Only (`--check`) & Stage 1 PDF Guard:**
    - `--check` prints validity, resolved template, and active ordered sections, exits `0`, and creates zero files.
    - Invoking `cv2pdf input.md` without `--html-only` or `--check` exits `3` with a clear Stage 1 notice and creates zero files.
11. **Unfamiliar Content, Genericity, Determinism & Docs:**
    - Unseen person/profession/section names render cleanly.
    - Repeated `--html-only` runs on identical inputs produce byte-identical HTML.
    - Automated test checks verify zero forbidden real/personal strings in code/generic templates/examples/tests and verify `README.md` and `FAQ.md` exist with required contract sections.

---

## 12. Future MVP Roadmap (High-Level Placeholders Only)

> Per Analyst Rule 1, future MVPs will be designed and spec'd one at a time only after the preceding MVP is verified and released.

- **MVP 2 (`v0.2.0` — Stage 2: PyMuPDF Offline PDF Rendering):**
  Integrate pinned `PyMuPDF` (`fitz.Story`) to render Stage 1 HTML directly to deterministic, byte-stable PDF (pinned metadata timestamps/document IDs), always writing intermediate `.html` alongside `.pdf`, reporting exact rendered page count, emitting non-blocking `page_count_target` warnings (exit `0`, zero truncation), and empirically verifying worked examples, `srinath` 2-page CV / 1-page letter pagination, and `@page` margin-box support.
- **MVP 3 (`v0.3.0` — Stage 3: Optional Fallback Backend & CLI Batch):**
  Add evidence-driven optional WeasyPrint backend declared via template `defaults.yaml` (zero core OS dependencies; explicit diagnostic if optional backend is missing) and CLI multi-file batch mode (`cv2pdf cv.md letter.md --config variant.yaml --out-dir out/`).
- **MVP 4 (`v0.4.0` — Stage 4: Textual TUI, Batch Queue & Packaging):**
  Build the interactive Textual TUI (`cv2pdf --tui` and no-arg launch) with single & multi-file batch queue, automated TUI-vs-CLI parity tests (Scenario 11), cross-platform distribution packaging (`dist/`, wheel/sdist/zip, launchers), and final release documentation.
