"""mdcv2pdf — Offline Markdown CV & Cover Letter to PDF converter (Stage 1: HTML First)."""

__version__ = "0.1.0"

from mdcv2pdf.errors import MdCv2PdfError, RenderError, ValidationError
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
from mdcv2pdf.parser import parse_file, parse_text
from mdcv2pdf.pipeline import CheckResult, HtmlRenderResult, check_document, render_document_html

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
    "MetadataBlock",
    "SectionBlock",
    "Section",
    "Document",
    "parse_file",
    "parse_text",
    "CheckResult",
    "HtmlRenderResult",
    "check_document",
    "render_document_html",
]
