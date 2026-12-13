"""Structured Markdown parser for CVs and cover letters (Form 1 + Form 2 + YAML frontmatter)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional

import yaml
from markupsafe import Markup, escape

from mdcv2pdf.errors import ValidationError
from mdcv2pdf.inline import render_inline
from mdcv2pdf.models import (
    BulletItem,
    BulletList,
    Document,
    Entry,
    Header,
    MetadataBlock,
    MetadataItem,
    Paragraph,
    Section,
    SectionBlock,
)

# Single anchored heading regex (longest/exact prefix match — no sequential `#` collisions)
_HEADING_RE = re.compile(r"^(#+)(?:[ \t]+(.*)|[ \t]*)$")

# Bullet item regex: `- ` or `* ` followed by text, or bare `-` / `*` (caught as empty bullet)
_BULLET_RE = re.compile(r"^[ \t]*([-*])(?:[ \t]+(.*)|[ \t]*)$")

# Form 2 bold entry separators
_FORM2_TRAILING_SEPS = (" — ", " – ", " - ", " | ")
_FORM2_INNER_SEPS = (" — ", " – ", " - ")

# Recognised letter metadata keys in YAML frontmatter (canonical display casing)
_LETTER_FRONTMATTER_KEYS: tuple[tuple[str, str], ...] = (
    ("date", "Date"),
    ("recipient", "Recipient"),
    ("organisation", "Organisation"),
    ("address", "Address"),
    ("subject", "Subject"),
)


def _parse_frontmatter(
    lines: list[str],
    source_name: str,
) -> tuple[dict[str, Any], dict[str, int], int]:
    """Parse optional YAML frontmatter starting on line 1.

    Returns `(frontmatter_dict, frontmatter_lines, body_start_index)` where
    `body_start_index` is 0-indexed into `lines`.
    """
    if not lines or lines[0].rstrip(" \t") != "---":
        return {}, {}, 0

    close_idx: Optional[int] = None
    for idx in range(1, len(lines)):
        if lines[idx].rstrip(" \t") == "---":
            close_idx = idx
            break

    if close_idx is None:
        raise ValidationError("unclosed YAML frontmatter block", source=source_name, line=1)

    raw_yaml = "\n".join(lines[1:close_idx])
    if not raw_yaml.strip():
        return {}, {}, close_idx + 1

    try:
        loaded = yaml.safe_load(raw_yaml)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        err_line = (mark.line + 2) if mark is not None else 1
        detail = getattr(exc, "problem", None) or str(exc)
        raise ValidationError(
            f"malformed YAML frontmatter: {detail}",
            source=source_name,
            line=err_line,
        ) from exc

    if loaded is None:
        return {}, {}, close_idx + 1

    if not isinstance(loaded, dict):
        raise ValidationError(
            "YAML frontmatter must be a key-value mapping",
            source=source_name,
            line=1,
        )

    # Extract 1-indexed physical line numbers for every top-level frontmatter key
    frontmatter_lines: dict[str, int] = {}
    try:
        node = yaml.compose(raw_yaml, Loader=yaml.SafeLoader)
        if isinstance(node, yaml.MappingNode):
            for key_node, _ in node.value:
                key_str = str(key_node.value)
                frontmatter_lines[key_str] = key_node.start_mark.line + 2
    except yaml.YAMLError:
        pass

    return dict(loaded), frontmatter_lines, close_idx + 1


def _parse_header_block(
    lines: list[str],
    body_start: int,
    source_name: str,
) -> tuple[Header, int]:
    """Parse `# Name`, optional headline, and verbatim contact lines before first `##`.

    Returns `(Header, first_h2_index)`.
    """
    idx = body_start
    total = len(lines)

    while idx < total and lines[idx].strip() == "":
        idx += 1

    if idx >= total:
        raise ValidationError(
            "document is empty; missing '# Name' heading",
            source=source_name,
            line=body_start + 1,
        )

    first_line = lines[idx]
    match = _HEADING_RE.match(first_line)
    if not match or len(match.group(1)) != 1:
        raise ValidationError(
            "document must begin with a '# Name' heading",
            source=source_name,
            line=idx + 1,
        )

    name_text = (match.group(2) or "").strip()
    if not name_text:
        raise ValidationError(
            "heading text cannot be empty",
            source=source_name,
            line=idx + 1,
        )

    h1_idx = idx
    h1_line = h1_idx + 1

    # Scan until the first `##` section heading
    first_h2_idx: Optional[int] = None
    for scan_idx in range(h1_idx + 1, total):
        hm = _HEADING_RE.match(lines[scan_idx])
        if hm:
            depth = len(hm.group(1))
            if depth == 1:
                raise ValidationError(
                    "multiple '# ' headings are not allowed",
                    source=source_name,
                    line=scan_idx + 1,
                )
            if depth == 2:
                first_h2_idx = scan_idx
                break
            raise ValidationError(
                "unexpected heading depth before first section",
                source=source_name,
                line=scan_idx + 1,
            )

    if first_h2_idx is None:
        raise ValidationError(
            "document must contain at least one '##' section",
            source=source_name,
            line=h1_line,
        )

    # Classify lines between h1_idx and first_h2_idx into headline vs contact_lines,
    # retaining exact 1-indexed physical line numbers for inline Markdown validation.
    headline_entry: Optional[tuple[str, int]] = None
    contact_entries: list[tuple[str, int]] = []

    if h1_idx + 1 < first_h2_idx and lines[h1_idx + 1].strip() != "":
        immediate = (lines[h1_idx + 1].strip(), h1_idx + 2)
        further = [
            (lines[i].strip(), i + 1)
            for i in range(h1_idx + 2, first_h2_idx)
            if lines[i].strip() != ""
        ]
        if further:
            headline_entry = immediate
            contact_entries = further
        else:
            if "@" in immediate[0] or "|" in immediate[0]:
                headline_entry = None
                contact_entries = [immediate]
            else:
                headline_entry = immediate
                contact_entries = []
    else:
        # Blank line (or nothing) immediately follows H1: split into blank-separated blocks
        blocks: list[list[tuple[str, int]]] = []
        current_block: list[tuple[str, int]] = []
        for i in range(h1_idx + 1, first_h2_idx):
            stripped = lines[i].strip()
            if stripped == "":
                if current_block:
                    blocks.append(current_block)
                    current_block = []
            else:
                current_block.append((stripped, i + 1))
        if current_block:
            blocks.append(current_block)

        if len(blocks) == 1:
            headline_entry = None
            contact_entries = blocks[0]
        elif (
            len(blocks) >= 2
            and len(blocks[0]) == 1
            and "@" not in blocks[0][0][0]
            and "|" not in blocks[0][0][0]
        ):
            headline_entry = blocks[0][0]
            contact_entries = [entry for blk in blocks[1:] for entry in blk]
        elif len(blocks) >= 2:
            headline_entry = None
            contact_entries = [entry for blk in blocks for entry in blk]

    headline: Optional[str] = None
    headline_html: Optional[Markup] = None
    if headline_entry is not None:
        headline, headline_line = headline_entry
        headline_html = render_inline(headline, source=source_name, line=headline_line)

    contact_lines: list[str] = []
    contact_line_htmls: list[Markup] = []
    for contact_text, contact_line in contact_entries:
        contact_lines.append(contact_text)
        contact_line_htmls.append(
            render_inline(contact_text, source=source_name, line=contact_line)
        )

    header = Header(
        name=name_text,
        headline=headline,
        contact_lines=tuple(contact_lines),
        line_number=h1_line,
        headline_html=headline_html,
        contact_line_htmls=tuple(contact_line_htmls),
    )
    return header, first_h2_idx


def _parse_form1_entry(raw_heading_text: str, *, source_name: str, line_number: int) -> Entry:
    """Parse a pipe-delimited `###` Form 1 entry header."""
    stripped = raw_heading_text.strip()
    if not stripped:
        raise ValidationError("empty heading", source=source_name, line=line_number)

    parts = [part.strip() for part in stripped.split("|")]
    count = len(parts)
    if count < 2:
        raise ValidationError(
            "entry header requires 2 to 4 pipe-delimited fields",
            source=source_name,
            line=line_number,
        )
    if count > 4:
        raise ValidationError(
            "entry header has too many fields (maximum 4)",
            source=source_name,
            line=line_number,
        )

    if count == 2:
        field_names = ("title", "dates")
    elif count == 3:
        field_names = ("title", "organisation", "dates")
    else:
        field_names = ("title", "organisation", "dates", "location")

    for field_name, value in zip(field_names, parts):
        if value == "":
            raise ValidationError(
                f"entry header has an empty {field_name} field",
                source=source_name,
                line=line_number,
            )

    if count == 2:
        return Entry(
            title=parts[0],
            organisation=None,
            dates=parts[1],
            location=None,
            source_form="pipe",
            raw_bold=None,
            line_number=line_number,
        )
    if count == 3:
        return Entry(
            title=parts[0],
            organisation=parts[1],
            dates=parts[2],
            location=None,
            source_form="pipe",
            raw_bold=None,
            line_number=line_number,
        )
    return Entry(
        title=parts[0],
        organisation=parts[1],
        dates=parts[2],
        location=parts[3],
        source_form="pipe",
        raw_bold=None,
        line_number=line_number,
    )


def _try_parse_form2_entry(stripped: str, *, line_number: int) -> Optional[Entry]:
    """Attempt to parse a standalone Form 2 bold entry line.

    Returns an `Entry` if the line strictly matches Form 2a or Form 2b, else `None`.
    """
    if not stripped.startswith("**"):
        return None

    close_idx = stripped.find("**", 2)
    if close_idx == -1:
        return None

    raw_bold = stripped[2:close_idx]
    if not raw_bold.strip():
        return None

    remainder = stripped[close_idx + 2 :]
    trailing_text: Optional[str] = None

    if remainder == "":
        # Form 2b: bold span only, contains spaced separator, does not end with ':' or '.'
        bold_stripped = raw_bold.strip()
        if bold_stripped.endswith((":", ".")):
            return None
        if not any(sep in raw_bold for sep in _FORM2_INNER_SEPS):
            return None
    else:
        # Form 2a: remainder must begin with a spaced separator followed by non-empty text
        matched_sep: Optional[str] = None
        for sep in _FORM2_TRAILING_SEPS:
            if remainder.startswith(sep):
                matched_sep = sep
                break
        if matched_sep is None:
            return None
        candidate_trailing = remainder[len(matched_sep) :].strip()
        if not candidate_trailing:
            return None
        trailing_text = candidate_trailing

    # Split raw_bold into organisation & title ONLY when unambiguous (exactly one separator)
    matches: list[tuple[int, str]] = []
    for sep in _FORM2_INNER_SEPS:
        start = 0
        while True:
            pos = raw_bold.find(sep, start)
            if pos == -1:
                break
            matches.append((pos, sep))
            start = pos + len(sep)

    organisation: Optional[str] = None
    title: str = raw_bold.strip()

    if len(matches) == 1:
        pos, sep = matches[0]
        left = raw_bold[:pos].strip()
        right = raw_bold[pos + len(sep) :].strip()
        if left and right:
            organisation = left
            title = right

    dates: Optional[str] = None
    location: Optional[str] = None
    if trailing_text is not None:
        if " | " in trailing_text:
            t_parts = [p.strip() for p in trailing_text.split(" | ")]
            if len(t_parts) == 2 and t_parts[0] and t_parts[1]:
                dates, location = t_parts[0], t_parts[1]
            else:
                dates = trailing_text
        else:
            dates = trailing_text

    return Entry(
        title=title,
        organisation=organisation,
        dates=dates,
        location=location,
        source_form="bold",
        raw_bold=raw_bold.strip(),
        line_number=line_number,
    )


def _flush_paragraph(
    para_lines: list[tuple[str, int]],
    blocks: list[SectionBlock],
    *,
    source_name: str,
) -> None:
    if not para_lines:
        return
    raw_lines = tuple(text for text, _ in para_lines)
    first_line = para_lines[0][1]
    joined = " ".join(raw_lines)
    rendered_html = render_inline(joined, source=source_name, line=first_line)

    rendered_lines: list[Markup] = []
    for line_text, line_no in para_lines:
        try:
            rendered_lines.append(render_inline(line_text, source=source_name, line=line_no))
        except ValidationError:
            # Inline formatting spanning a soft wrap across lines is already validated on `joined`
            rendered_lines.append(Markup(escape(line_text)))

    blocks.append(
        Paragraph(
            text=joined,
            html=rendered_html,
            lines=raw_lines,
            line_number=first_line,
            line_htmls=tuple(rendered_lines),
        )
    )
    para_lines.clear()


def _flush_bullets(
    bullet_buf: list[tuple[str, int]],
    blocks: list[SectionBlock],
    *,
    source_name: str,
) -> None:
    if not bullet_buf:
        return
    items: list[BulletItem] = []
    first_line = bullet_buf[0][1]
    for bullet_text, line_no in bullet_buf:
        html = render_inline(bullet_text, source=source_name, line=line_no)
        items.append(BulletItem(text=bullet_text, html=html, line_number=line_no))
    blocks.append(BulletList(items=tuple(items), line_number=first_line))
    bullet_buf.clear()


def _parse_metadata_section(
    section_lines: list[tuple[str, int]],
    *,
    source_name: str,
) -> tuple[list[SectionBlock], list[MetadataItem]]:
    """Parse lines inside `## Metadata` strictly as `Key: Value`."""
    items: list[MetadataItem] = []
    for raw_line, line_no in section_lines:
        stripped = raw_line.strip()
        if not stripped:
            continue
        hm = _HEADING_RE.match(raw_line)
        if hm:
            depth = len(hm.group(1))
            if depth == 1:
                raise ValidationError(
                    "multiple '# ' headings are not allowed",
                    source=source_name,
                    line=line_no,
                )
            if depth >= 4:
                raise ValidationError(
                    f"unsupported heading depth (level {depth}); maximum supported depth is ###",
                    source=source_name,
                    line=line_no,
                )
            raise ValidationError(
                "metadata entry must be in 'Key: Value' format",
                source=source_name,
                line=line_no,
            )

        if ":" not in stripped:
            raise ValidationError(
                "metadata entry must be in 'Key: Value' format",
                source=source_name,
                line=line_no,
            )
        key_raw, val_raw = stripped.split(":", 1)
        key = key_raw.strip()
        val = val_raw.strip()
        if not key or not val:
            raise ValidationError(
                "metadata entry must be in 'Key: Value' format",
                source=source_name,
                line=line_no,
            )
        items.append(MetadataItem(key=key, value=val, line_number=line_no))

    blocks: list[SectionBlock] = []
    if items:
        blocks.append(MetadataBlock(items=tuple(items), line_number=items[0].line_number))
    return blocks, items


def _parse_regular_section(
    section_lines: list[tuple[str, int]],
    *,
    source_name: str,
) -> list[SectionBlock]:
    """Parse entries (Form 1 & Form 2), bullet lists (with continuations), and paragraphs."""
    blocks: list[SectionBlock] = []
    para_lines: list[tuple[str, int]] = []
    bullet_buf: list[tuple[str, int]] = []

    for raw_line, line_no in section_lines:
        stripped = raw_line.strip()

        if stripped == "":
            _flush_paragraph(para_lines, blocks, source_name=source_name)
            _flush_bullets(bullet_buf, blocks, source_name=source_name)
            continue

        # 1. Check headings first (single anchored regex)
        hm = _HEADING_RE.match(raw_line)
        if hm:
            depth = len(hm.group(1))
            if depth == 1:
                raise ValidationError(
                    "multiple '# ' headings are not allowed",
                    source=source_name,
                    line=line_no,
                )
            if depth >= 4:
                raise ValidationError(
                    f"unsupported heading depth (level {depth}); maximum supported depth is ###",
                    source=source_name,
                    line=line_no,
                )
            # depth == 3 -> Form 1 Entry
            _flush_paragraph(para_lines, blocks, source_name=source_name)
            _flush_bullets(bullet_buf, blocks, source_name=source_name)
            entry = _parse_form1_entry(
                hm.group(2) or "",
                source_name=source_name,
                line_number=line_no,
            )
            blocks.append(entry)
            continue

        # 2. Check bullet item (`- ` or `* ` or bare `-`/`*`)
        bm = _BULLET_RE.match(raw_line)
        if bm:
            _flush_paragraph(para_lines, blocks, source_name=source_name)
            bullet_text = (bm.group(2) or "").strip()
            if not bullet_text:
                raise ValidationError(
                    "empty bullet item",
                    source=source_name,
                    line=line_no,
                )
            bullet_buf.append((bullet_text, line_no))
            continue

        # 3. Check indented continuation line for an active bullet item
        if bullet_buf and (raw_line.startswith("  ") or raw_line.startswith("\t")):
            prev_text, prev_line_no = bullet_buf[-1]
            bullet_buf[-1] = (f"{prev_text} {stripped}", prev_line_no)
            continue

        # 4. Check Form 2 bold entry line
        form2_entry = _try_parse_form2_entry(stripped, line_number=line_no)
        if form2_entry is not None:
            _flush_paragraph(para_lines, blocks, source_name=source_name)
            _flush_bullets(bullet_buf, blocks, source_name=source_name)
            blocks.append(form2_entry)
            continue

        # 5. Standard prose paragraph line
        _flush_bullets(bullet_buf, blocks, source_name=source_name)
        para_lines.append((stripped, line_no))

    _flush_paragraph(para_lines, blocks, source_name=source_name)
    _flush_bullets(bullet_buf, blocks, source_name=source_name)
    return blocks


def _build_unified_letter_metadata(
    frontmatter: dict[str, Any],
    frontmatter_lines: dict[str, int],
    section_metadata_items: list[MetadataItem],
) -> tuple[MetadataItem, ...]:
    """Combine letter frontmatter keys with `## Metadata` overrides in deterministic order."""
    ordered: list[MetadataItem] = []
    index_by_key: dict[str, int] = {}

    fm_lower_map: dict[str, tuple[str, Any]] = {
        str(k).strip().lower(): (str(k), v) for k, v in frontmatter.items()
    }

    for key_lower, canonical_label in _LETTER_FRONTMATTER_KEYS:
        if key_lower in fm_lower_map:
            orig_key, raw_val = fm_lower_map[key_lower]
            if raw_val is None:
                continue
            val_str = str(raw_val).strip()
            if not val_str:
                continue
            line_no = frontmatter_lines.get(orig_key, 1)
            index_by_key[key_lower] = len(ordered)
            ordered.append(MetadataItem(key=canonical_label, value=val_str, line_number=line_no))

    for item in section_metadata_items:
        key_lower = item.key.strip().lower()
        if key_lower in index_by_key:
            ordered[index_by_key[key_lower]] = item
        else:
            index_by_key[key_lower] = len(ordered)
            ordered.append(item)

    return tuple(ordered)


def parse_text(
    content: str,
    source_name: str = "<input>",
    source_path: Optional[Path] = None,
) -> Document:
    """Parse Markdown text into a structured, validated Document model."""
    if content.startswith("\ufeff"):
        content = content[1:]
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")

    frontmatter, frontmatter_lines, body_start = _parse_frontmatter(lines, source_name)
    header, first_h2_idx = _parse_header_block(lines, body_start, source_name)

    # Collect slices for each `##` section
    section_starts: list[tuple[int, str]] = []
    for idx in range(first_h2_idx, len(lines)):
        hm = _HEADING_RE.match(lines[idx])
        if hm and len(hm.group(1)) == 2:
            title = (hm.group(2) or "").strip()
            if not title:
                raise ValidationError("empty heading", source=source_name, line=idx + 1)
            section_starts.append((idx, title))

    sections: list[Section] = []
    all_section_metadata: list[MetadataItem] = []

    for s_pos, (start_idx, title) in enumerate(section_starts):
        end_idx = section_starts[s_pos + 1][0] if s_pos + 1 < len(section_starts) else len(lines)
        body_lines = [(lines[i], i + 1) for i in range(start_idx + 1, end_idx)]

        if title.strip().lower() == "metadata":
            blocks, meta_items = _parse_metadata_section(body_lines, source_name=source_name)
            all_section_metadata.extend(meta_items)
        else:
            blocks = _parse_regular_section(body_lines, source_name=source_name)

        sections.append(
            Section(
                title=title,
                blocks=tuple(blocks),
                line_number=start_idx + 1,
            )
        )

    letter_metadata = _build_unified_letter_metadata(
        frontmatter,
        frontmatter_lines,
        all_section_metadata,
    )

    return Document(
        header=header,
        sections=tuple(sections),
        frontmatter=frontmatter,
        frontmatter_lines=frontmatter_lines,
        letter_metadata=letter_metadata,
        source_path=source_path,
    )


def parse_file(path: Path) -> Document:
    """Read a UTF-8 Markdown file from disk and parse it into a Document."""
    file_path = Path(path)
    source_name = str(file_path)

    try:
        if not file_path.exists():
            raise ValidationError(f"input file not found: {source_name}", source=source_name)
        if file_path.is_dir():
            raise ValidationError(
                f"input path is a directory, not a file: {source_name}",
                source=source_name,
            )
        raw_bytes = file_path.read_bytes()
    except ValidationError:
        raise
    except OSError as exc:
        raise ValidationError(f"unable to read input file: {exc}", source=source_name) from exc

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValidationError(
            f"input file is not valid UTF-8: {exc.reason}",
            source=source_name,
            line=1,
        ) from exc

    return parse_text(text, source_name=source_name, source_path=file_path)
