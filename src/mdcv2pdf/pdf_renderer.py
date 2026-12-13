"""Offline deterministic PDF rendering via PyMuPDF (`pymupdf.Story`) with backend hook."""

from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Protocol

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
_FURNITURE_FONT_SIZE = 8.0
_FURNITURE_COLOR = (0.4, 0.4, 0.4)  # #666666
_MIN_MARGIN_BAND_PT = 12.0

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
    """In-memory deterministic PDF artifact and exact page count."""

    pdf_bytes: bytes
    page_count: int
    backend: str


class PdfBackend(Protocol):
    """Protocol for pluggable offline PDF rendering backends."""

    name: str

    def render(self, html: str, document: Document, config: ResolvedConfig) -> PdfOutput: ...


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


def _normalize_pdf_ids(pdf_bytes: bytes) -> bytes:
    """Deterministically normalize PDF trailer `/ID [<hex1> <hex2>]` in place.

    Preserves exact byte lengths of every hex token so all xref byte offsets stay 100% valid.
    """
    if not _PDF_ID_RE.search(pdf_bytes):
        return pdf_bytes

    def _zero_ids(match: re.Match[bytes]) -> bytes:
        return (
            match.group(1)
            + (b"0" * len(match.group(2)))
            + match.group(3)
            + (b"0" * len(match.group(4)))
            + match.group(5)
        )

    scrubbed = _PDF_ID_RE.sub(_zero_ids, pdf_bytes)
    digest_hex = hashlib.sha256(scrubbed).hexdigest().upper().encode("ascii")

    def _replace_deterministic(match: re.Match[bytes]) -> bytes:
        len1 = len(match.group(2))
        len2 = len(match.group(4))
        id1 = (digest_hex * ((len1 // len(digest_hex)) + 1))[:len1]
        id2 = (digest_hex * ((len2 // len(digest_hex)) + 1))[:len2]
        return match.group(1) + id1 + match.group(3) + id2 + match.group(5)

    return _PDF_ID_RE.sub(_replace_deterministic, pdf_bytes)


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
            pdf_html, user_css, archive = _build_story_assets(html, config)
            buf = io.BytesIO()
            writer = pymupdf.DocumentWriter(buf)
            story = pymupdf.Story(html=pdf_html, user_css=user_css, archive=archive)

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
