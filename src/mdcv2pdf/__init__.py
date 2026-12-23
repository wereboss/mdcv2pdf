"""mdcv2pdf — Offline Markdown CV & Cover Letter to PDF converter (Stage 2: PyMuPDF PDF)."""

__version__ = "0.2.2"

from mdcv2pdf.errors import MdCv2PdfError, RenderError, ValidationError
from mdcv2pdf.models import (
    BulletItem,
    BulletList,
    Document,
    Entry,
    EntryGroup,
    GroupedSectionBlock,
    Header,
    MetadataBlock,
    MetadataItem,
    Paragraph,
    Section,
    SectionBlock,
)
from mdcv2pdf.parser import parse_file, parse_text
from mdcv2pdf.pdf_renderer import PdfOutput, render_pdf
from mdcv2pdf.pipeline import (
    CheckResult,
    HtmlRenderResult,
    PdfRenderResult,
    check_document,
    render_document_html,
    render_document_pdf,
)

__all__ = [
    "__version__",
    "MdCv2PdfError",
    "ValidationError",
    "RenderError",
    "Header",
    "MetadataItem",
    "BulletItem",
    "Paragraph",
    "BulletList",
    "Entry",
    "EntryGroup",
    "GroupedSectionBlock",
    "MetadataBlock",
    "SectionBlock",
    "Section",
    "Document",
    "parse_file",
    "parse_text",
    "PdfOutput",
    "render_pdf",
    "CheckResult",
    "HtmlRenderResult",
    "PdfRenderResult",
    "check_document",
    "render_document_html",
    "render_document_pdf",
]
