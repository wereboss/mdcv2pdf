"""Shared core pipeline orchestration for checking, HTML rendering, and offline PDF rendering."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from mdcv2pdf.config import ResolvedConfig, load_config_file, resolve_config
from mdcv2pdf.errors import RenderError
from mdcv2pdf.models import Document
from mdcv2pdf.parser import parse_file
from mdcv2pdf.pdf_renderer import render_pdf
from mdcv2pdf.renderer import render_html
from mdcv2pdf.templates import TemplateInfo
from mdcv2pdf.validator import validate_document


@dataclass(frozen=True)
class CheckResult:
    """Result of parsing, resolving configuration, and validating a document."""

    document: Document
    config: ResolvedConfig
    template: TemplateInfo
    section_titles: tuple[str, ...]


@dataclass(frozen=True)
class HtmlRenderResult:
    """Result of rendering a document to intermediate HTML."""

    html: str
    output_path: Optional[Path]
    check: CheckResult


@dataclass(frozen=True)
class PdfRenderResult:
    """Result of rendering a document to intermediate HTML and offline PDF."""

    html: str
    pdf_bytes: bytes
    page_count: int
    page_count_target: Optional[int]
    target_exceeded: bool
    warning: Optional[str]
    html_output_path: Optional[Path]
    pdf_output_path: Optional[Path]
    backend: str
    check: CheckResult
    pagination_warnings: tuple[str, ...] = ()


def check_document(
    input_path: Path,
    *,
    config_path: Optional[Path] = None,
    cli_overrides: Optional[dict[str, Any]] = None,
    templates_dir: Optional[Path] = None,
) -> CheckResult:
    """Parse, resolve 5-layer config, and validate a Markdown document without writing files."""
    document = parse_file(Path(input_path))

    config_data: Optional[dict[str, Any]] = None
    config_source: Optional[str] = None
    config_dir: Optional[Path] = None
    if config_path is not None:
        cfg_file = Path(config_path)
        config_data = load_config_file(cfg_file)
        config_source = str(cfg_file)
        config_dir = cfg_file.parent

    resolved_config, template_info = resolve_config(
        document=document,
        config_data=config_data,
        config_source=config_source,
        config_dir=config_dir,
        cli_overrides=cli_overrides,
        templates_dir=templates_dir,
    )

    validated_doc = validate_document(document, resolved_config)
    section_titles = tuple(sec.title for sec in validated_doc.sections)

    return CheckResult(
        document=validated_doc,
        config=resolved_config,
        template=template_info,
        section_titles=section_titles,
    )


def resolve_html_output_path(
    input_path: Path,
    config: ResolvedConfig,
    out_path: Optional[Path] = None,
) -> Path:
    """Determine the target `.html` output path following spec Section 9 rules."""
    if out_path is not None:
        return Path(out_path)
    if config.output:
        configured = Path(config.output)
        if configured.suffix.lower() == ".pdf":
            return configured.with_suffix(".html")
        return configured
    return Path(f"{Path(input_path).stem}.html")


def resolve_pdf_output_paths(
    input_path: Path,
    config: ResolvedConfig,
    out_path: Optional[Path] = None,
) -> tuple[Path, Path]:
    """Determine `(html_path, pdf_path)` for PDF rendering with co-emitted intermediate HTML."""
    if out_path is not None:
        pdf_path = Path(out_path)
    elif config.output:
        pdf_path = Path(config.output)
    else:
        pdf_path = Path(f"{Path(input_path).stem}.pdf")

    if pdf_path.suffix.lower() == ".pdf":
        html_path = pdf_path.with_suffix(".html")
    else:
        html_path = pdf_path.with_name(f"{pdf_path.name}.html")

    return html_path, pdf_path


def render_document_html(
    input_path: Path,
    *,
    config_path: Optional[Path] = None,
    cli_overrides: Optional[dict[str, Any]] = None,
    templates_dir: Optional[Path] = None,
    out_path: Optional[Path] = None,
    write: bool = True,
) -> HtmlRenderResult:
    """Validate and render a Markdown document to HTML, writing only after full in-memory success."""
    check_result = check_document(
        input_path,
        config_path=config_path,
        cli_overrides=cli_overrides,
        templates_dir=templates_dir,
    )

    html = render_html(check_result.document, check_result.config, check_result.template)
    target_path: Optional[Path] = None

    if write:
        target_path = resolve_html_output_path(
            Path(input_path),
            check_result.config,
            out_path=out_path,
        )
        try:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(html, encoding="utf-8")
        except OSError as exc:
            raise RenderError(
                f"failed to write HTML output: {exc}",
                source=str(target_path),
            ) from exc

    return HtmlRenderResult(
        html=html,
        output_path=target_path,
        check=check_result,
    )


def render_document_pdf(
    input_path: Path,
    *,
    config_path: Optional[Path] = None,
    cli_overrides: Optional[dict[str, Any]] = None,
    templates_dir: Optional[Path] = None,
    out_path: Optional[Path] = None,
    write: bool = True,
) -> PdfRenderResult:
    """Validate, render HTML + PDF in memory, and atomically write both outputs on success."""
    check_result = check_document(
        input_path,
        config_path=config_path,
        cli_overrides=cli_overrides,
        templates_dir=templates_dir,
    )

    html = render_html(check_result.document, check_result.config, check_result.template)
    pdf_output = render_pdf(
        html,
        check_result.document,
        check_result.config,
        check_result.template.name,
    )

    target = check_result.config.page_count_target
    target_exceeded = target is not None and pdf_output.page_count > target
    warning: Optional[str] = None
    if target_exceeded:
        warning = (
            f"Warning: page count {pdf_output.page_count} exceeds target {target}. "
            "Full content rendered."
        )

    html_output_path: Optional[Path] = None
    pdf_output_path: Optional[Path] = None

    if write:
        html_output_path, pdf_output_path = resolve_pdf_output_paths(
            Path(input_path),
            check_result.config,
            out_path=out_path,
        )
        try:
            html_output_path.parent.mkdir(parents=True, exist_ok=True)
            pdf_output_path.parent.mkdir(parents=True, exist_ok=True)
            html_output_path.write_text(html, encoding="utf-8")
            pdf_output_path.write_bytes(pdf_output.pdf_bytes)
        except OSError as exc:
            raise RenderError(
                f"failed to write output files: {exc}",
                source=str(pdf_output_path),
            ) from exc

    return PdfRenderResult(
        html=html,
        pdf_bytes=pdf_output.pdf_bytes,
        page_count=pdf_output.page_count,
        page_count_target=target,
        target_exceeded=target_exceeded,
        warning=warning,
        html_output_path=html_output_path,
        pdf_output_path=pdf_output_path,
        backend=pdf_output.backend,
        check=check_result,
        pagination_warnings=pdf_output.warnings,
    )
