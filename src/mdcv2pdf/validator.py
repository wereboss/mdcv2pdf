"""Template-aware semantic validation and section filtering."""

from __future__ import annotations

from mdcv2pdf.config import ResolvedConfig, apply_section_control
from mdcv2pdf.errors import ValidationError
from mdcv2pdf.models import Document


def validate_document(document: Document, config: ResolvedConfig) -> Document:
    """Apply template-specific structural rules and section control.

    Returns the filtered/reordered `Document` ready for rendering, or raises
    `ValidationError` (exit code 2) with a located plain-language message.
    """
    source_name = str(document.source_path) if document.source_path is not None else "<input>"

    if config.document_type == "letter":
        body_section = document.get_section("Body")
        if body_section is None or len(body_section.blocks) == 0:
            raise ValidationError(
                "letter template requires a '## Body' section",
                source=source_name,
                line=1,
            )

    filtered_doc = apply_section_control(document, config)

    if len(filtered_doc.sections) == 0:
        raise ValidationError(
            "no sections remain after applying include/exclude filters",
            source=source_name,
        )

    return filtered_doc
