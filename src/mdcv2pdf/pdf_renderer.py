"""Offline deterministic PDF rendering via PyMuPDF (`pymupdf.Story`) with backend hook."""

from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Literal, Optional, Protocol

import pymupdf

from mdcv2pdf.config import ResolvedConfig
from mdcv2pdf.errors import RenderError, ValidationError
from mdcv2pdf.models import Document

# Exact CSS-unit to PDF-point conversion factors (1 pt = 1/72 inch)
_UNIT_TO_PT: dict[str, float] = {
    "pt": 1.0,
    "in": 72.0,
    "mm": 72.0 / 25.4,
    "cm": 72.0 / 2.54,
    "px": 0.75,  # CSS 96 DPI -> 72 pt/in
}

_CSS_LENGTH_RE = re.compile(r"^(\d+(?:\.\d+)?)(mm|cm|in|pt|px)$")
_CUSTOM_PAGE_SIZE_RE = re.compile(
    r"^(\d+(?:\.\d+)?)(mm|cm|in|pt|px)\s*(?:[xX]|\s)\s*(\d+(?:\.\d+)?)(mm|cm|in|pt|px)$"
)
_PDF_ID_RE = re.compile(rb"(/ID\s*\[\s*<)([0-9A-Fa-f]+)(>\s*<)([0-9A-Fa-f]+)(>\s*\])")

_PINNED_PDF_DATE = "D:20260101000000Z"
_MAX_PAGES_SAFETY_CAP = 200
_MAX_PAGINATION_PASSES = 64
_PAGE_TOP_TOLERANCE_PT = 18.0
_FURNITURE_FONT_SIZE = 8.0
_FURNITURE_COLOR = (0.4, 0.4, 0.4)  # #666666
_MIN_MARGIN_BAND_PT = 12.0

_VOID_HTML_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)
_BLOCK_SIBLING_TAGS = frozenset(
    {"div", "p", "ul", "ol", "table", "blockquote", "section", "article", "h3", "h4"}
)

# Offline system Unicode sans font search candidates for margin-box furniture
_SYSTEM_UNICODE_FONT_CANDIDATES: tuple[Path, ...] = (
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
    Path("/usr/share/fonts/TTF/DejaVuSans.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    Path("C:/Windows/Fonts/arial.ttf"),
)

# Optional system DejaVu font directory for clean offline Unicode rendering in Story
_DEJAVU_FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")


@dataclass(frozen=True)
class PdfOutput:
    """In-memory deterministic PDF artifact, exact page count, and any pagination warnings."""

    pdf_bytes: bytes
    page_count: int
    backend: str
    warnings: tuple[str, ...] = ()


class PdfBackend(Protocol):
    """Protocol for pluggable offline PDF rendering backends."""

    name: str

    def render(self, html: str, document: Document, config: ResolvedConfig) -> PdfOutput: ...


_LEAF_CONTENT_KINDS = frozenset({"h2", "entry_heading", "li", "block"})


@dataclass
class _TrackedElement:
    """Metadata describing a pagination-tracked element in exact document order."""

    elem_id: str
    kind: Literal["h2", "entry_group", "entry_heading", "li", "block"]
    order: int
    parent_group_id: Optional[str] = None
    preceding_h2_id: Optional[str] = None
    first_child_id: Optional[str] = None
    first_content_id: Optional[str] = None
    heading_id: Optional[str] = None
    child_li_ids: list[str] = field(default_factory=list)
    descendant_ids: list[str] = field(default_factory=list)


@dataclass
class _ElemPos:
    """Measured page span and vertical bounds of a tracked element during dry layout."""

    start_page: int
    end_page: int
    start_y: float
    end_y: float


@dataclass
class _OpenFrame:
    """Active HTML element frame during single-pass instrumentation."""

    tag: str
    elem_id: Optional[str] = None
    kind: Optional[str] = None
    last_h2_id: Optional[str] = None
    awaiting_h2_child: bool = False
    h2_waiting_for_first_li: Optional[str] = None
    awaiting_group_content: bool = False


def _inject_id_attr(raw_starttag: str, elem_id: str) -> str:
    """Insert an `id="..."` attribute into an HTML start tag without altering existing attrs."""
    if raw_starttag.endswith("/>"):
        return f'{raw_starttag[:-2]} id="{elem_id}"/>'
    if raw_starttag.endswith(">"):
        return f'{raw_starttag[:-1]} id="{elem_id}">'
    return raw_starttag


def _parse_class_set(attrs: list[tuple[str, Optional[str]]]) -> set[str]:
    for key, val in attrs:
        if key.lower() == "class" and val:
            return {token for token in val.split() if token}
    return set()


def _find_existing_id(attrs: list[tuple[str, Optional[str]]]) -> Optional[str]:
    for key, val in attrs:
        if key.lower() == "id" and val:
            return val
    return None


class _PaginationInstrumentor(HTMLParser):
    """Instrument an in-memory HTML copy with deterministic `id` attributes only.

    Injects ZERO extra elements or sentinel tags so dry-layout passes and the final
    `DocumentWriter` render share 100% identical DOM geometry and CSS margin collapsing
    (0.00 pt vertical drift).
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.parts: list[str] = []
        self.elements: list[_TrackedElement] = []
        self.elem_by_id: dict[str, _TrackedElement] = {}
        self._stack: list[_OpenFrame] = []
        self._counter: int = 0
        self._in_body: bool = False

    def _next_id(self, existing: Optional[str]) -> str:
        if existing:
            return existing
        eid = f"mdcv-pg-{self._counter}"
        self._counter += 1
        return eid

    def _active_group_frame(self) -> Optional[_OpenFrame]:
        for frame in reversed(self._stack):
            if frame.kind == "entry_group":
                return frame
        return None

    def _register_element(
        self,
        elem_id: str,
        kind: Literal["h2", "entry_group", "entry_heading", "li", "block"],
        *,
        parent_group_id: Optional[str] = None,
        preceding_h2_id: Optional[str] = None,
    ) -> _TrackedElement:
        if elem_id in self.elem_by_id:
            return self.elem_by_id[elem_id]
        tracked = _TrackedElement(
            elem_id=elem_id,
            kind=kind,
            order=len(self.elements),
            parent_group_id=parent_group_id,
            preceding_h2_id=preceding_h2_id,
        )
        self.elements.append(tracked)
        self.elem_by_id[elem_id] = tracked
        return tracked

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        lower_tag = tag.lower()
        raw = self.get_starttag_text() or f"<{tag}>"
        if lower_tag == "body":
            self._in_body = True

        if lower_tag in _VOID_HTML_TAGS:
            self.parts.append(raw)
            return

        if not self._in_body:
            self._stack.append(_OpenFrame(tag=lower_tag))
            self.parts.append(raw)
            return

        classes = _parse_class_set(attrs)
        existing_id = _find_existing_id(attrs)
        parent_frame = self._stack[-1] if self._stack else None
        group_frame = self._active_group_frame()
        group_id = group_frame.elem_id if group_frame is not None else None

        kind: Optional[Literal["h2", "entry_group", "entry_heading", "li", "block"]] = None

        if lower_tag == "h2":
            kind = "h2"
        elif "entry-group" in classes:
            kind = "entry_group"
        elif "entry-heading" in classes:
            kind = "entry_heading"
        elif lower_tag == "li":
            kind = "li"
        elif (
            parent_frame is not None
            and parent_frame.awaiting_h2_child
            and lower_tag in _BLOCK_SIBLING_TAGS
        ):
            kind = "block"
        elif lower_tag in {"h1", "h3", "h4", "p", "table", "blockquote"}:
            kind = "block"
        elif lower_tag == "div" and (
            "metadata-list" in classes
            or "metadata-row" in classes
            or "meta-extra-row" in classes
            or "contact-line" in classes
            or "meta-date" in classes
            or "meta-recipient-line" in classes
            or "meta-subject" in classes
        ):
            kind = "block"

        elem_id: Optional[str] = None
        preceding_h2_id: Optional[str] = None
        h2_waiting_for_first_li: Optional[str] = None

        if kind is not None:
            elem_id = self._next_id(existing_id)

            # Link first direct block sibling after an <h2>
            if (
                parent_frame is not None
                and parent_frame.awaiting_h2_child
                and kind != "h2"
                and lower_tag in _BLOCK_SIBLING_TAGS
            ):
                preceding_h2_id = parent_frame.last_h2_id
                parent_frame.awaiting_h2_child = False
                if preceding_h2_id is not None and preceding_h2_id in self.elem_by_id:
                    h2_elem = self.elem_by_id[preceding_h2_id]
                    h2_elem.first_child_id = elem_id
                    if lower_tag in {"ul", "ol"}:
                        h2_waiting_for_first_li = preceding_h2_id
                    else:
                        h2_elem.first_content_id = elem_id

            self._register_element(
                elem_id,
                kind,
                parent_group_id=group_id if kind != "entry_group" else None,
                preceding_h2_id=preceding_h2_id,
            )

            # Update parent <h2>'s first content target when entering first <li> of its <ul>
            if (
                kind == "li"
                and parent_frame is not None
                and parent_frame.h2_waiting_for_first_li is not None
            ):
                h2_id = parent_frame.h2_waiting_for_first_li
                if h2_id in self.elem_by_id:
                    self.elem_by_id[h2_id].first_content_id = elem_id
                parent_frame.h2_waiting_for_first_li = None

            # Update active entry_group relationships
            if group_frame is not None and group_id is not None and kind != "entry_group":
                group_elem = self.elem_by_id[group_id]
                group_elem.descendant_ids.append(elem_id)
                if kind == "entry_heading":
                    group_elem.heading_id = elem_id
                    group_frame.awaiting_group_content = True
                else:
                    if kind == "li":
                        group_elem.child_li_ids.append(elem_id)
                    if group_frame.awaiting_group_content:
                        group_elem.first_content_id = elem_id
                        group_frame.awaiting_group_content = False

            # Record <h2> on its parent container so the next direct sibling links back to it
            if kind == "h2" and parent_frame is not None:
                parent_frame.last_h2_id = elem_id
                parent_frame.awaiting_h2_child = True

            emitted = raw if existing_id else _inject_id_attr(raw, elem_id)
            self.parts.append(emitted)
        else:
            self.parts.append(raw)

        self._stack.append(
            _OpenFrame(
                tag=lower_tag,
                elem_id=elem_id,
                kind=kind,
                h2_waiting_for_first_li=h2_waiting_for_first_li,
            )
        )

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        raw = self.get_starttag_text() or f"<{tag}/>"
        self.parts.append(raw)

    def handle_endtag(self, tag: str) -> None:
        lower_tag = tag.lower()
        if lower_tag in _VOID_HTML_TAGS:
            return

        for idx in range(len(self._stack) - 1, -1, -1):
            if self._stack[idx].tag == lower_tag:
                self._stack.pop(idx)
                break

        if lower_tag == "body":
            self._in_body = False

        self.parts.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_entityref(self, name: str) -> None:
        self.parts.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.parts.append(f"&#{name};")

    def handle_comment(self, data: str) -> None:
        self.parts.append(f"<!--{data}-->")

    def handle_decl(self, decl: str) -> None:
        self.parts.append(f"<!{decl}>")

    def handle_pi(self, data: str) -> None:
        self.parts.append(f"<?{data}>")

    def unknown_decl(self, data: str) -> None:
        self.parts.append(f"<![{data}]>")


def _instrument_html_for_pagination(
    pdf_html: str,
) -> tuple[str, list[_TrackedElement], dict[str, _TrackedElement]]:
    """Parse `pdf_html` in memory and return `(instrumented_html, elements, elem_by_id)`."""
    parser = _PaginationInstrumentor()
    parser.feed(pdf_html)
    parser.close()
    return "".join(parser.parts), parser.elements, parser.elem_by_id


def _compose_user_css(base_user_css: Optional[str], forced_breaks: list[str]) -> Optional[str]:
    """Combine base `@font-face` CSS with deterministic `#<id> { page-break-before: always; }` rules."""
    parts: list[str] = []
    if base_user_css:
        parts.append(base_user_css)
    if forced_breaks:
        break_rules = "\n".join(
            f"#{eid} {{ page-break-before: always; break-before: page; }}"
            for eid in forced_breaks
        )
        parts.append(break_rules)
    return "\n".join(parts) if parts else None


def _measure_story_positions(
    instrumented_html: str,
    user_css: Optional[str],
    archive: Optional[pymupdf.Archive],
    content_rect: pymupdf.Rect,
    elements: list[_TrackedElement],
    elem_by_id: dict[str, _TrackedElement],
) -> dict[str, _ElemPos]:
    """Run a fast in-memory dry layout of `instrumented_html` and return exact page bounds."""
    story = pymupdf.Story(html=instrumented_html, user_css=user_css, archive=archive)
    positions: dict[str, _ElemPos] = {}
    more = 1
    page_num = 0
    prev_page_last_leaf_id: Optional[str] = None

    while more:
        page_num += 1
        if page_num > _MAX_PAGES_SAFETY_CAP:
            raise RenderError(
                f"PDF layout exceeded safety cap of {_MAX_PAGES_SAFETY_CAP} pages"
            )
        more, filled = story.place(content_rect)
        current_page = page_num
        page_first_y0: Optional[float] = None
        page_last_leaf_id: Optional[str] = None
        page_last_leaf_y1: float = -1.0

        def _record(el: object) -> None:
            nonlocal page_first_y0, page_last_leaf_id, page_last_leaf_y1
            eid = getattr(el, "id", None)
            if not eid or eid not in elem_by_id:
                return
            rect = getattr(el, "rect", None)
            y0 = float(rect[1]) if rect is not None else content_rect.y0
            y1 = float(rect[3]) if rect is not None else content_rect.y0

            if page_first_y0 is None or y0 < page_first_y0:
                page_first_y0 = y0

            tracked = elem_by_id[eid]
            if tracked.kind in _LEAF_CONTENT_KINDS and y1 >= page_last_leaf_y1:
                page_last_leaf_y1 = y1
                page_last_leaf_id = eid

            pos = positions.get(eid)
            if pos is None:
                positions[eid] = _ElemPos(
                    start_page=current_page,
                    end_page=current_page,
                    start_y=y0,
                    end_y=y1,
                )
            else:
                if current_page < pos.start_page:
                    pos.start_page = current_page
                    pos.start_y = y0
                elif current_page == pos.start_page:
                    pos.start_y = min(pos.start_y, y0)
                if current_page > pos.end_page:
                    pos.end_page = current_page
                    pos.end_y = y1
                elif current_page == pos.end_page:
                    pos.end_y = max(pos.end_y, y1)

        story.element_positions(_record)

        # Detect mid-element continuation overflow from the previous page with ZERO extra DOM tags:
        # On pages >= 2, PyMuPDF strips top margins at clean page breaks so the first newly opened
        # element begins at content_rect.y0. If content was placed above page_first_y0 (or no new
        # element opened on a non-empty page), it is overflow from prev_page_last_leaf_id.
        if current_page > 1 and prev_page_last_leaf_id is not None:
            filled_height = float(filled[3]) - float(filled[1]) if filled is not None else 0.0
            overflow_detected = (
                (page_first_y0 is None and filled_height > 1.0)
                or (page_first_y0 is not None and page_first_y0 > (content_rect.y0 + 2.0))
            )
            if overflow_detected and prev_page_last_leaf_id in positions:
                prev_pos = positions[prev_page_last_leaf_id]
                prev_pos.end_page = max(prev_pos.end_page, current_page)
                if page_first_y0 is not None:
                    prev_pos.end_y = max(content_rect.y0, page_first_y0)
                elif filled is not None:
                    prev_pos.end_y = float(filled[3])

        if page_last_leaf_id is not None:
            prev_page_last_leaf_id = page_last_leaf_id

        story.draw(None)

    # Propagate descendant spans up to each entry_group container
    for elem in elements:
        if elem.kind == "entry_group" and elem.elem_id in positions:
            eg_pos = positions[elem.elem_id]
            for desc_id in elem.descendant_ids:
                desc_pos = positions.get(desc_id)
                if desc_pos is not None:
                    if desc_pos.end_page > eg_pos.end_page:
                        eg_pos.end_page = desc_pos.end_page
                        eg_pos.end_y = desc_pos.end_y
                    elif desc_pos.end_page == eg_pos.end_page:
                        eg_pos.end_y = max(eg_pos.end_y, desc_pos.end_y)

    return positions


def _is_at_page_top(pos: _ElemPos, content_rect: pymupdf.Rect) -> bool:
    """Return True if the element already begins at the top of its page."""
    return pos.start_y <= (content_rect.y0 + _PAGE_TOP_TOLERANCE_PT)


def _find_earliest_pagination_violation(
    elements: list[_TrackedElement],
    elem_by_id: dict[str, _TrackedElement],
    positions: dict[str, _ElemPos],
    forced_break_set: set[str],
    content_rect: pymupdf.Rect,
) -> Optional[str]:
    """Return the element ID to receive `page-break-before: always` for the earliest violation."""
    best: Optional[tuple[int, int, str]] = None

    def _consider(page: int, order: int, target_id: str) -> None:
        nonlocal best
        if target_id in forced_break_set:
            return
        candidate = (page, order, target_id)
        if best is None or candidate < best:
            best = candidate

    for elem in elements:
        pos = positions.get(elem.elem_id)
        if pos is None:
            continue

        # Rule 1: Orphan <h2> (heading on page P, first following sibling block on page > P)
        if elem.kind == "h2":
            child_id = elem.first_content_id or elem.first_child_id
            child_pos = positions.get(child_id) if child_id else None
            if (
                child_pos is not None
                and child_pos.start_page > pos.start_page
                and not _is_at_page_top(pos, content_rect)
            ):
                _consider(pos.start_page, elem.order, elem.elem_id)
            continue

        # Rule 2: Split .entry-group
        if elem.kind == "entry_group":
            if pos.end_page <= pos.start_page:
                continue

            h2_id = elem.preceding_h2_id
            h2_pos = positions.get(h2_id) if h2_id else None
            same_page_as_h2 = h2_pos is not None and h2_pos.start_page == pos.start_page

            if same_page_as_h2 and h2_id is not None and h2_pos is not None:
                # Move the preceding <h2> together with its first entry so <h2> is never orphaned
                if h2_id not in forced_break_set and not _is_at_page_top(h2_pos, content_rect):
                    _consider(h2_pos.start_page, elem_by_id[h2_id].order, h2_id)
                    continue
                # <h2> is already at the top of this page: treat entry-group as oversized/anchored
            elif elem.elem_id not in forced_break_set and not _is_at_page_top(pos, content_rect):
                # Move the entire .entry-group to a fresh page
                _consider(pos.start_page, elem.order, elem.elem_id)
                continue

            # Oversized .entry-group (already at page top or anchored to page-top <h2>):
            # 1) Keep .entry-heading attached to its first child block
            if elem.heading_id and elem.first_content_id:
                eh_pos = positions.get(elem.heading_id)
                fc_pos = positions.get(elem.first_content_id)
                if (
                    eh_pos is not None
                    and fc_pos is not None
                    and fc_pos.start_page > eh_pos.start_page
                    and not _is_at_page_top(eh_pos, content_rect)
                ):
                    _consider(eh_pos.start_page, elem_by_id[elem.heading_id].order, elem.heading_id)

            # 2) Break strictly between bullets (never mid-bullet) inside oversized entry
            for li_id in elem.child_li_ids:
                li_pos = positions.get(li_id)
                if (
                    li_pos is not None
                    and li_pos.end_page > li_pos.start_page
                    and not _is_at_page_top(li_pos, content_rect)
                ):
                    _consider(li_pos.start_page, elem_by_id[li_id].order, li_id)
            continue

        # Rule 3: Split standalone <li> outside any .entry-group
        if elem.kind == "li" and elem.parent_group_id is None:
            if pos.end_page > pos.start_page and not _is_at_page_top(pos, content_rect):
                _consider(pos.start_page, elem.order, elem.elem_id)

    return best[2] if best is not None else None


def _enforce_pagination(
    pdf_html: str,
    base_user_css: Optional[str],
    archive: Optional[pymupdf.Archive],
    content_rect: pymupdf.Rect,
) -> tuple[str, Optional[str], tuple[str, ...]]:
    """Deterministically enforce entry-boundary pagination on an in-memory HTML copy.

    Uses the exact same instrumented HTML (IDs only, zero extra sentinel elements) for both
    dry-layout passes and final PDF rendering to guarantee 0.00 pt vertical layout drift.
    Never mutates the caller's intermediate HTML file.
    """
    instrumented_html, elements, elem_by_id = _instrument_html_for_pagination(pdf_html)
    if not elements:
        return pdf_html, base_user_css, ()

    forced_breaks: list[str] = []
    forced_break_set: set[str] = set()
    warnings: list[str] = []

    for _pass in range(_MAX_PAGINATION_PASSES):
        pass_css = _compose_user_css(base_user_css, forced_breaks)
        positions = _measure_story_positions(
            instrumented_html,
            pass_css,
            archive,
            content_rect,
            elements,
            elem_by_id,
        )
        target_id = _find_earliest_pagination_violation(
            elements,
            elem_by_id,
            positions,
            forced_break_set,
            content_rect,
        )
        if target_id is None:
            return instrumented_html, pass_css, ()
        forced_breaks.append(target_id)
        forced_break_set.add(target_id)

    # One final check after hitting the safety pass limit
    final_css = _compose_user_css(base_user_css, forced_breaks)
    final_positions = _measure_story_positions(
        instrumented_html,
        final_css,
        archive,
        content_rect,
        elements,
        elem_by_id,
    )
    remaining = _find_earliest_pagination_violation(
        elements,
        elem_by_id,
        final_positions,
        forced_break_set,
        content_rect,
    )
    if remaining is not None:
        warnings.append(
            f"Warning: PDF pagination reached the {_MAX_PAGINATION_PASSES}-pass limit "
            f"with a remaining break adjustment on element '{remaining}'."
        )
    return instrumented_html, final_css, tuple(warnings)


def css_length_to_points(value: str) -> float:
    """Convert a validated CSS length string (`mm`, `cm`, `in`, `pt`, `px`) to PDF points."""
    m = _CSS_LENGTH_RE.match(value.strip())
    if not m:
        raise ValidationError(f"invalid CSS length '{value}'")
    return float(m.group(1)) * _UNIT_TO_PT[m.group(2)]


def page_size_to_points(page_size: str) -> tuple[float, float]:
    """Convert configured `page_size` to portrait `(width_pt, height_pt)`."""
    cleaned = page_size.strip()
    lowered = cleaned.lower()
    if lowered == "a4":
        return 210.0 * _UNIT_TO_PT["mm"], 297.0 * _UNIT_TO_PT["mm"]
    if lowered == "letter":
        return 8.5 * _UNIT_TO_PT["in"], 11.0 * _UNIT_TO_PT["in"]

    m = _CUSTOM_PAGE_SIZE_RE.match(cleaned)
    if m:
        w = float(m.group(1)) * _UNIT_TO_PT[m.group(2)]
        h = float(m.group(3)) * _UNIT_TO_PT[m.group(4)]
        if w > 0.0 and h > 0.0:
            return w, h

    raise ValidationError(f"invalid page_size '{page_size}'")


def compute_page_geometry(
    config: ResolvedConfig,
) -> tuple[pymupdf.Rect, pymupdf.Rect, tuple[float, float, float, float]]:
    """Compute `(mediabox, content_rect, (top_pt, right_pt, bottom_pt, left_pt))`.

    Raises `ValidationError` (exit code 2) if margins leave no printable content area.
    """
    width_pt, height_pt = page_size_to_points(config.page_size)
    top_pt = css_length_to_points(config.margins.top)
    right_pt = css_length_to_points(config.margins.right)
    bottom_pt = css_length_to_points(config.margins.bottom)
    left_pt = css_length_to_points(config.margins.left)

    mediabox = pymupdf.Rect(0.0, 0.0, width_pt, height_pt)
    x0 = left_pt
    y0 = top_pt
    x1 = width_pt - right_pt
    y1 = height_pt - bottom_pt

    if (x1 - x0) <= 1.0 or (y1 - y0) <= 1.0:
        raise ValidationError(
            "page margins exceed configured page size; no printable content area remains"
        )

    content_rect = pymupdf.Rect(x0, y0, x1, y1)
    return mediabox, content_rect, (top_pt, right_pt, bottom_pt, left_pt)


def _scan_pdf_id_span(pdf_bytes: bytes) -> Optional[tuple[int, int]]:
    """Locate the byte span `(start, end)` of the `/ID [...]` array inside the PDF trailer.

    Handles both hex strings (`<...>`) and PDF literal strings (`(...)` with escaped
    characters and nested balanced parentheses), since MuPDF randomly selects either
    encoding per 16-byte ID depending on printable ASCII density.
    """
    trailer_pos = pdf_bytes.rfind(b"trailer")
    search_from = trailer_pos if trailer_pos != -1 else 0
    id_pos = pdf_bytes.find(b"/ID", search_from)
    if id_pos == -1:
        return None

    n = len(pdf_bytes)
    i = id_pos + 3
    while i < n and pdf_bytes[i] in b" \t\r\n":
        i += 1
    if i >= n or pdf_bytes[i : i + 1] != b"[":
        return None
    array_start = i
    i += 1

    items_parsed = 0
    while i < n and items_parsed < 2:
        while i < n and pdf_bytes[i] in b" \t\r\n":
            i += 1
        if i >= n:
            return None
        ch = pdf_bytes[i : i + 1]
        if ch == b"<":
            end_hex = pdf_bytes.find(b">", i + 1)
            if end_hex == -1:
                return None
            i = end_hex + 1
            items_parsed += 1
        elif ch == b"(":
            depth = 1
            i += 1
            while i < n and depth > 0:
                c = pdf_bytes[i : i + 1]
                if c == b"\\":
                    i += 2
                    continue
                if c == b"(":
                    depth += 1
                elif c == b")":
                    depth -= 1
                i += 1
            if depth != 0:
                return None
            items_parsed += 1
        else:
            return None

    while i < n and pdf_bytes[i] in b" \t\r\n":
        i += 1
    if i >= n or pdf_bytes[i : i + 1] != b"]":
        return None
    return array_start, i + 1


def _normalize_pdf_ids(pdf_bytes: bytes) -> bytes:
    """Deterministically normalize PDF trailer `/ID [<id1><id2>]` to fixed 32-char uppercase hex.

    Because the PDF trailer follows the `xref` table, replacing the `/ID [...]` array inside
    the trailer preserves all xref byte offsets while eliminating MuPDF's random hex-vs-literal
    `/ID` encoding variance.
    """
    span = _scan_pdf_id_span(pdf_bytes)
    if span is None:
        return pdf_bytes

    start, end = span
    placeholder = b"[<" + (b"0" * 32) + b"><" + (b"0" * 32) + b">]"
    scrubbed = pdf_bytes[:start] + placeholder + pdf_bytes[end:]
    digest = hashlib.sha256(scrubbed).hexdigest().upper()[:32].encode("ascii")
    deterministic_id = b"[<" + digest + b"><" + digest + b">]"
    return pdf_bytes[:start] + deterministic_id + pdf_bytes[end:]


def _resolve_furniture_font(config: ResolvedConfig) -> pymupdf.Font:
    """Select an offline Unicode-capable font for header/footer margin-box drawing."""
    if config.font_file_path is not None and config.font_file_path.is_file():
        try:
            return pymupdf.Font(fontfile=str(config.font_file_path))
        except Exception:
            pass

    for candidate in _SYSTEM_UNICODE_FONT_CANDIDATES:
        if candidate.is_file():
            try:
                return pymupdf.Font(fontfile=str(candidate))
            except Exception:
                continue

    return pymupdf.Font("helv")


_STYLE_BLOCK_RE = re.compile(r"(<style\b[^>]*>)(.*?)(</style>)", re.IGNORECASE | re.DOTALL)


def _strip_at_page_from_css(css: str) -> str:
    """Remove `@page { ... }` blocks (including nested margin boxes) from CSS."""
    result: list[str] = []
    i = 0
    length = len(css)
    lower = css.lower()

    while i < length:
        idx = lower.find("@page", i)
        if idx == -1:
            result.append(css[i:])
            break
        result.append(css[i:idx])
        brace_open = css.find("{", idx)
        if brace_open == -1:
            result.append(css[idx:])
            break
        depth = 0
        j = brace_open
        while j < length:
            ch = css[j]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    j += 1
                    break
            j += 1
        i = j

    return "".join(result)


def _strip_at_page_blocks(html: str) -> str:
    """Strip `@page { ... }` only inside `<style>...</style>` blocks on an in-memory HTML copy."""
    return _STYLE_BLOCK_RE.sub(
        lambda m: f"{m.group(1)}{_strip_at_page_from_css(m.group(2))}{m.group(3)}",
        html,
    )


def _build_story_assets(
    html: str,
    config: ResolvedConfig,
) -> tuple[str, Optional[str], Optional[pymupdf.Archive]]:
    """Prepare `(pdf_html, user_css, archive)` for offline `pymupdf.Story` rendering.

    Leaves the caller's intermediate HTML completely untouched on disk while routing
    local `.ttf`/`.otf` fonts cleanly through `pymupdf.Archive`.
    """
    pdf_html = _strip_at_page_blocks(html)

    if config.font_file_path is not None:
        resolved = config.font_file_path.resolve()
        font_uri = resolved.as_uri()
        font_name = resolved.name
        fmt = "truetype" if resolved.suffix.lower() == ".ttf" else "opentype"
        # Rewrite the file:// URI only in the in-memory copy passed to Story so MuPDF
        # resolves the font cleanly from Archive with zero stderr warnings.
        pdf_html = pdf_html.replace(f"url('{font_uri}')", f"url('{font_name}')")
        user_css = (
            "@font-face {\n"
            "  font-family: 'mdcv2pdf-custom-font';\n"
            f"  src: url('{font_name}') format('{fmt}');\n"
            "}"
        )
        archive = pymupdf.Archive(str(resolved.parent))
        return pdf_html, user_css, archive

    # Mount offline system DejaVu font directory if present so Unicode characters
    # (em-dash, accented names, etc.) render cleanly offline in Story.
    if _DEJAVU_FONT_DIR.is_dir():
        css_rules: list[str] = []
        font_map = (
            ("DejaVu Sans", "normal", "DejaVuSans.ttf"),
            ("DejaVu Sans", "bold", "DejaVuSans-Bold.ttf"),
            ("DejaVu Serif", "normal", "DejaVuSerif.ttf"),
            ("DejaVu Serif", "bold", "DejaVuSerif-Bold.ttf"),
            ("DejaVu Sans Mono", "normal", "DejaVuSansMono.ttf"),
            ("DejaVu Sans Mono", "bold", "DejaVuSansMono-Bold.ttf"),
        )
        for family, weight, filename in font_map:
            if (_DEJAVU_FONT_DIR / filename).is_file():
                css_rules.append(
                    f"@font-face {{ font-family: '{family}'; font-weight: {weight}; "
                    f"src: url('{filename}') format('truetype'); }}"
                )
        if css_rules:
            return pdf_html, "\n".join(css_rules), pymupdf.Archive(str(_DEJAVU_FONT_DIR))

    return pdf_html, None, None


def _draw_margin_furniture(
    doc: pymupdf.Document,
    document: Document,
    config: ResolvedConfig,
    margins_pt: tuple[float, float, float, float],
) -> None:
    """Draw centred 8pt `#666666` header/footer furniture inside PDF top/bottom margin bands."""
    header_enabled = config.header.lower() != "none"
    footer_enabled = config.footer != "none"
    if not header_enabled and not footer_enabled:
        return

    top_pt, right_pt, bottom_pt, left_pt = margins_pt
    total_pages = doc.page_count
    font_obj = _resolve_furniture_font(config)

    for idx in range(total_pages):
        page = doc[idx]
        page_num = idx + 1
        page_width = page.rect.width
        page_height = page.rect.height
        content_width = max(1.0, page_width - left_pt - right_pt)
        center_x = left_pt + (content_width / 2.0)

        tw = pymupdf.TextWriter(page.rect, color=_FURNITURE_COLOR)
        drew_any = False

        if header_enabled and top_pt >= _MIN_MARGIN_BAND_PT:
            header_text = config.header
            text_w = font_obj.text_length(header_text, fontsize=_FURNITURE_FONT_SIZE)
            x = max(left_pt, center_x - (text_w / 2.0))
            # Vertically centred inside top margin band [0, top_pt], strictly above content_rect.y0
            y = min(top_pt - 3.0, (top_pt / 2.0) + (_FURNITURE_FONT_SIZE * 0.35))
            if y >= _FURNITURE_FONT_SIZE:
                tw.append((x, y), header_text, font=font_obj, fontsize=_FURNITURE_FONT_SIZE)
                drew_any = True

        if footer_enabled and bottom_pt >= _MIN_MARGIN_BAND_PT:
            if config.footer == "name-and-page-numbers":
                footer_text = f"{document.name} \u2014 page {page_num} of {total_pages}"
            else:
                footer_text = f"page {page_num} of {total_pages}"

            text_w = font_obj.text_length(footer_text, fontsize=_FURNITURE_FONT_SIZE)
            x = max(left_pt, center_x - (text_w / 2.0))
            # Vertically centred inside bottom margin band [page_height - bottom_pt, page_height]
            band_top = page_height - bottom_pt
            y = max(
                band_top + _FURNITURE_FONT_SIZE + 2.0,
                band_top + (bottom_pt / 2.0) + (_FURNITURE_FONT_SIZE * 0.35),
            )
            if y <= page_height - 2.0:
                tw.append((x, y), footer_text, font=font_obj, fontsize=_FURNITURE_FONT_SIZE)
                drew_any = True

        if drew_any:
            # Wrap Story/DocumentWriter's page stream in q...Q so its inverted
            # Y-axis CTM does not flip appended TextWriter margin-box furniture.
            page.wrap_contents()
            tw.write_text(page)


class PyMuPdfBackend:
    """Offline PDF backend powered by PyMuPDF (`pymupdf.Story`)."""

    name: str = "pymupdf"

    def render(self, html: str, document: Document, config: ResolvedConfig) -> PdfOutput:
        mediabox, content_rect, margins_pt = compute_page_geometry(config)

        try:
            pdf_html, base_user_css, archive = _build_story_assets(html, config)
            paginated_html, final_user_css, pagination_warnings = _enforce_pagination(
                pdf_html,
                base_user_css,
                archive,
                content_rect,
            )

            buf = io.BytesIO()
            writer = pymupdf.DocumentWriter(buf)
            story = pymupdf.Story(html=paginated_html, user_css=final_user_css, archive=archive)

            more = 1
            pages_written = 0
            while more:
                pages_written += 1
                if pages_written > _MAX_PAGES_SAFETY_CAP:
                    writer.close()
                    raise RenderError(
                        f"PDF layout exceeded safety cap of {_MAX_PAGES_SAFETY_CAP} pages"
                    )
                device = writer.begin_page(mediabox)
                more, _ = story.place(content_rect)
                story.draw(device)
                writer.end_page()
            writer.close()

            raw_story_bytes = buf.getvalue()
            doc = pymupdf.open(stream=raw_story_bytes, filetype="pdf")
            try:
                page_count = doc.page_count
                _draw_margin_furniture(doc, document, config, margins_pt)

                # Subset embedded TrueType fonts for compact deterministic output
                try:
                    doc.subset_fonts()
                except Exception:
                    pass

                doc.set_metadata(
                    {
                        "title": document.name,
                        "author": document.name,
                        "subject": document.get_metadata("subject") or "",
                        "keywords": "",
                        "creator": "mdcv2pdf",
                        "producer": "mdcv2pdf",
                        "creationDate": _PINNED_PDF_DATE,
                        "modDate": _PINNED_PDF_DATE,
                    }
                )
                doc.del_xml_metadata()
                serialized = doc.tobytes(garbage=3, deflate=True, clean=True)
            finally:
                doc.close()

            final_bytes = _normalize_pdf_ids(serialized)

            # Verify final normalized bytes re-open cleanly
            verify_doc = pymupdf.open(stream=final_bytes, filetype="pdf")
            try:
                verified_count = verify_doc.page_count
            finally:
                verify_doc.close()

            return PdfOutput(
                pdf_bytes=final_bytes,
                page_count=verified_count if verified_count else page_count,
                backend=self.name,
                warnings=pagination_warnings,
            )
        except (ValidationError, RenderError):
            raise
        except Exception as exc:
            raise RenderError(f"PyMuPDF failed to render PDF: {exc}") from exc


def get_pdf_backend(name: str, template_name: str) -> PdfBackend:
    """Resolve PDF rendering backend by name, reporting optional unavailable backends clearly."""
    cleaned = name.strip().lower()
    if cleaned == "pymupdf":
        return PyMuPdfBackend()
    if cleaned == "weasyprint":
        raise RenderError(
            f"template '{template_name}' requires optional PDF backend 'weasyprint', "
            "which is not enabled/installed in this build"
        )
    raise ValidationError(
        f"invalid pdf_backend '{name}': expected 'pymupdf' or 'weasyprint'"
    )


def render_pdf(
    html: str,
    document: Document,
    config: ResolvedConfig,
    template_name: str,
) -> PdfOutput:
    """Render Stage 1 HTML to deterministic offline PDF using the configured backend."""
    backend = get_pdf_backend(config.pdf_backend, template_name)
    return backend.render(html, document, config)
