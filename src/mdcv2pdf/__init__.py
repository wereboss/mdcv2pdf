"""mdcv2pdf — Offline Markdown CV & Cover Letter to PDF converter (Stage 3: Quick Batch Handling)."""

__version__ = "0.3.0"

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
    BatchItemResult,
    BatchJob,
    BatchSummary,
    CheckResult,
    HtmlRenderResult,
    PdfRenderResult,
    ResolvedInputs,
    check_document,
    render_document_html,
    render_document_pdf,
    resolve_input_paths,
    run_batch,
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
    "ResolvedInputs",
    "BatchJob",
    "BatchItemResult",
    "BatchSummary",
    "resolve_input_paths",
    "check_document",
    "render_document_html",
    "render_document_pdf",
    "run_batch",
]
