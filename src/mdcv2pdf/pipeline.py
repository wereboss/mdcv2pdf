"""Shared core pipeline orchestration for checking, HTML rendering, offline PDF rendering, and batch runs."""

from __future__ import annotations

import glob
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Optional, Sequence

from mdcv2pdf.config import ResolvedConfig, load_config_file, resolve_config
from mdcv2pdf.errors import RenderError, ValidationError
from mdcv2pdf.models import Document
from mdcv2pdf.parser import parse_file
from mdcv2pdf.pdf_renderer import render_pdf
from mdcv2pdf.renderer import render_html
from mdcv2pdf.templates import TemplateInfo
from mdcv2pdf.validator import validate_document


def _is_safe_path_str(raw: str) -> bool:
    """Return True if raw path string is safe to pass to filesystem stat/glob calls."""
    return (
        bool(raw)
        and "\x00" not in raw
        and "\n" not in raw
        and "\r" not in raw
        and len(raw) < 4096
    )


def _safe_is_dir(raw: str) -> bool:
    """Safely check whether a raw path string points to an existing directory."""
    if not _is_safe_path_str(raw):
        return False
    try:
        return Path(raw).is_dir()
    except (OSError, ValueError):
        return False


def _safe_is_file(raw: str) -> bool:
    """Safely check whether a raw path string points to an existing regular file."""
    if not _is_safe_path_str(raw):
        return False
    try:
        return Path(raw).is_file()
    except (OSError, ValueError):
        return False


def _safe_resolve(path: Path) -> Path:
    """Resolve a path to an absolute canonical key, falling back safely on OS errors."""
    try:
        return path.resolve()
    except (OSError, ValueError):
        return path


@dataclass(frozen=True)
class ResolvedInputs:
    """Resolved Markdown input paths and whether batch mode is active."""

    files: tuple[Path, ...]
    is_batch_mode: bool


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


@dataclass(frozen=True)
class BatchJob:
    """Single document job inside a batch check/HTML/PDF run."""

    input_path: Path
    config_path: Optional[Path] = None
    cli_overrides: Optional[dict[str, Any]] = None
    templates_dir: Optional[Path] = None
    out_path: Optional[Path] = None
    out_dir: Optional[Path] = None
    use_source_dir: bool = False


@dataclass(frozen=True)
class BatchItemResult:
    """Outcome for one document in a batch run."""

    job: BatchJob
    mode: Literal["check", "html", "pdf"]
    status: Literal["ok", "validation_error", "render_error"]
    exit_code: int
    template_name: Optional[str] = None
    section_titles: tuple[str, ...] = ()
    html_output_path: Optional[Path] = None
    pdf_output_path: Optional[Path] = None
    page_count: Optional[int] = None
    page_count_target: Optional[int] = None
    warning: Optional[str] = None
    pagination_warnings: tuple[str, ...] = ()
    error_message: Optional[str] = None
    backend: Optional[str] = None


@dataclass(frozen=True)
class BatchSummary:
    """Aggregate summary for a multi-document batch run."""

    mode: Literal["check", "html", "pdf"]
    items: tuple[BatchItemResult, ...]
    total: int
    succeeded: int
    failed: int
    warnings: int
    total_pages: int
    exit_code: int


def resolve_input_paths(raw_inputs: Sequence[str]) -> ResolvedInputs:
    """Resolve positional CLI inputs (files, wildcards/globs, directories) deterministically."""
    if not raw_inputs:
        raise ValidationError(
            "missing required INPUT Markdown file "
            "(use --list-templates to list templates or --help for usage)"
        )

    candidates: list[Path] = []
    had_dir_or_glob = False

    for raw in raw_inputs:
        if not raw:
            raise ValidationError("input path cannot be empty")

        # 1. Existing directory (checked before glob expansion so literal dirs with '[' work)
        if _safe_is_dir(raw):
            had_dir_or_glob = True
            dir_path = Path(raw)
            try:
                children = list(dir_path.iterdir())
            except OSError as exc:
                raise ValidationError(
                    f"unable to read directory: {exc}",
                    source=raw,
                ) from exc

            matched_dir_files: list[Path] = []
            for entry in children:
                if entry.name.startswith("."):
                    continue
                try:
                    is_regular_file = entry.is_file()
                except OSError:
                    continue
                if is_regular_file and entry.suffix.lower() == ".md":
                    matched_dir_files.append(entry)

            matched_dir_files.sort(key=lambda p: p.name)
            if not matched_dir_files:
                raise ValidationError(f"{raw}: no Markdown (.md) files found in directory")
            candidates.extend(matched_dir_files)
            continue

        # 2. Existing regular file (checked before glob expansion so literal filenames with '[' or '?' work)
        if _safe_is_file(raw):
            candidates.append(Path(raw))
            continue

        # 3. Wildcard / glob pattern
        if glob.has_magic(raw):
            had_dir_or_glob = True
            if _is_safe_path_str(raw):
                try:
                    raw_matches = glob.glob(raw, recursive=True)
                except (OSError, ValueError):
                    raw_matches = []
            else:
                raw_matches = []

            matched_glob_files = [Path(match) for match in raw_matches if _safe_is_file(match)]
            matched_glob_files.sort(key=lambda p: str(p))
            if not matched_glob_files:
                raise ValidationError(f"no Markdown files matched pattern: {raw}")
            candidates.extend(matched_glob_files)
            continue

        # 4. Non-existent explicit directory hint (trailing separator)
        if raw.endswith("/") or raw.endswith("\\"):
            raise ValidationError(f"directory not found: {raw}")

        # 5. Explicit non-existent file path (preserved for single-file or batch continue-on-error)
        candidates.append(Path(raw))

    deduped_files: list[Path] = []
    seen_keys: set[Path] = set()
    for path in candidates:
        key = _safe_resolve(path)
        if key not in seen_keys:
            seen_keys.add(key)
            deduped_files.append(path)

    is_batch_mode = (len(deduped_files) > 1) or had_dir_or_glob
    return ResolvedInputs(files=tuple(deduped_files), is_batch_mode=is_batch_mode)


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
    *,
    out_dir: Optional[Path] = None,
    use_source_dir: bool = False,
) -> Path:
    """Determine the target `.html` output path following single-file and batch routing rules."""
    if out_path is not None and out_dir is not None:
        raise ValidationError("--out and --out-dir cannot be used together")
    src = Path(input_path)
    if out_dir is not None:
        return Path(out_dir) / f"{src.stem}.html"
    if out_path is not None:
        return Path(out_path)
    if use_source_dir:
        return src.parent / f"{src.stem}.html"
    if config.output:
        configured = Path(config.output)
        if configured.suffix.lower() == ".pdf":
            return configured.with_suffix(".html")
        return configured
    return Path(f"{src.stem}.html")


def resolve_pdf_output_paths(
    input_path: Path,
    config: ResolvedConfig,
    out_path: Optional[Path] = None,
    *,
    out_dir: Optional[Path] = None,
    use_source_dir: bool = False,
) -> tuple[Path, Path]:
    """Determine `(html_path, pdf_path)` for PDF rendering with co-emitted intermediate HTML."""
    if out_path is not None and out_dir is not None:
        raise ValidationError("--out and --out-dir cannot be used together")
    src = Path(input_path)
    if out_dir is not None:
        target_dir = Path(out_dir)
        return target_dir / f"{src.stem}.html", target_dir / f"{src.stem}.pdf"
    if out_path is not None:
        pdf_path = Path(out_path)
    elif use_source_dir:
        return src.parent / f"{src.stem}.html", src.parent / f"{src.stem}.pdf"
    elif config.output:
        pdf_path = Path(config.output)
    else:
        pdf_path = Path(f"{src.stem}.pdf")

    if pdf_path.suffix.lower() == ".pdf":
        html_path = pdf_path.with_suffix(".html")
    else:
        html_path = pdf_path.with_name(f"{pdf_path.name}.html")

    return html_path, pdf_path


def _render_checked_html(
    input_path: Path,
    check_result: CheckResult,
    *,
    out_path: Optional[Path] = None,
    out_dir: Optional[Path] = None,
    use_source_dir: bool = False,
    write: bool = True,
    target_path: Optional[Path] = None,
) -> HtmlRenderResult:
    """Render an already-checked document to HTML, writing only after full in-memory success."""
    if out_path is not None and out_dir is not None:
        raise ValidationError("--out and --out-dir cannot be used together")

    resolved_target: Optional[Path] = None
    if write:
        resolved_target = (
            target_path
            if target_path is not None
            else resolve_html_output_path(
                Path(input_path),
                check_result.config,
                out_path=out_path,
                out_dir=out_dir,
                use_source_dir=use_source_dir,
            )
        )

    html = render_html(check_result.document, check_result.config, check_result.template)

    if write and resolved_target is not None:
        try:
            resolved_target.parent.mkdir(parents=True, exist_ok=True)
            resolved_target.write_text(html, encoding="utf-8")
        except OSError as exc:
            raise RenderError(
                f"failed to write HTML output: {exc}",
                source=str(resolved_target),
            ) from exc

    return HtmlRenderResult(
        html=html,
        output_path=resolved_target,
        check=check_result,
    )


def _render_checked_pdf(
    input_path: Path,
    check_result: CheckResult,
    *,
    out_path: Optional[Path] = None,
    out_dir: Optional[Path] = None,
    use_source_dir: bool = False,
    write: bool = True,
    target_paths: Optional[tuple[Path, Path]] = None,
) -> PdfRenderResult:
    """Render an already-checked document to HTML + PDF in memory and write both atomically."""
    if out_path is not None and out_dir is not None:
        raise ValidationError("--out and --out-dir cannot be used together")

    html_output_path: Optional[Path] = None
    pdf_output_path: Optional[Path] = None
    if write:
        if target_paths is not None:
            html_output_path, pdf_output_path = target_paths
        else:
            html_output_path, pdf_output_path = resolve_pdf_output_paths(
                Path(input_path),
                check_result.config,
                out_path=out_path,
                out_dir=out_dir,
                use_source_dir=use_source_dir,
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

    if write and html_output_path is not None and pdf_output_path is not None:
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


def render_document_html(
    input_path: Path,
    *,
    config_path: Optional[Path] = None,
    cli_overrides: Optional[dict[str, Any]] = None,
    templates_dir: Optional[Path] = None,
    out_path: Optional[Path] = None,
    out_dir: Optional[Path] = None,
    use_source_dir: bool = False,
    write: bool = True,
) -> HtmlRenderResult:
    """Validate and render a Markdown document to HTML, writing only after full in-memory success."""
    if out_path is not None and out_dir is not None:
        raise ValidationError("--out and --out-dir cannot be used together")

    check_result = check_document(
        input_path,
        config_path=config_path,
        cli_overrides=cli_overrides,
        templates_dir=templates_dir,
    )
    return _render_checked_html(
        input_path,
        check_result,
        out_path=out_path,
        out_dir=out_dir,
        use_source_dir=use_source_dir,
        write=write,
    )


def render_document_pdf(
    input_path: Path,
    *,
    config_path: Optional[Path] = None,
    cli_overrides: Optional[dict[str, Any]] = None,
    templates_dir: Optional[Path] = None,
    out_path: Optional[Path] = None,
    out_dir: Optional[Path] = None,
    use_source_dir: bool = False,
    write: bool = True,
) -> PdfRenderResult:
    """Validate, render HTML + PDF in memory, and atomically write both outputs on success."""
    if out_path is not None and out_dir is not None:
        raise ValidationError("--out and --out-dir cannot be used together")

    check_result = check_document(
        input_path,
        config_path=config_path,
        cli_overrides=cli_overrides,
        templates_dir=templates_dir,
    )
    return _render_checked_pdf(
        input_path,
        check_result,
        out_path=out_path,
        out_dir=out_dir,
        use_source_dir=use_source_dir,
        write=write,
    )


def run_batch(
    jobs: Sequence[BatchJob],
    *,
    mode: Literal["check", "html", "pdf"] = "pdf",
    write: bool = True,
) -> BatchSummary:
    """Run check, HTML, or PDF conversion across a sequence of BatchJob entries."""
    if mode not in {"check", "html", "pdf"}:
        raise ValidationError(
            f"unsupported batch mode '{mode}': expected 'check', 'html', or 'pdf'"
        )

    items: list[BatchItemResult] = []
    claimed_outputs: dict[Path, Path] = {}

    for job in jobs:
        try:
            check_result = check_document(
                job.input_path,
                config_path=job.config_path,
                cli_overrides=job.cli_overrides,
                templates_dir=job.templates_dir,
            )

            if mode == "check":
                items.append(
                    BatchItemResult(
                        job=job,
                        mode="check",
                        status="ok",
                        exit_code=0,
                        template_name=check_result.template.name,
                        section_titles=check_result.section_titles,
                    )
                )
                continue

            if mode == "html":
                target_html: Optional[Path] = None
                if write:
                    target_html = resolve_html_output_path(
                        Path(job.input_path),
                        check_result.config,
                        out_path=job.out_path,
                        out_dir=job.out_dir,
                        use_source_dir=job.use_source_dir,
                    )
                    resolved_html = _safe_resolve(target_html)
                    if resolved_html in claimed_outputs:
                        earlier = claimed_outputs[resolved_html]
                        raise ValidationError(
                            f"{job.input_path}: output path '{target_html}' collides with '{earlier}' "
                            "(use distinct filenames or separate output folders)"
                        )
                elif job.out_path is not None and job.out_dir is not None:
                    raise ValidationError("--out and --out-dir cannot be used together")

                html_res = _render_checked_html(
                    job.input_path,
                    check_result,
                    out_path=job.out_path,
                    out_dir=job.out_dir,
                    use_source_dir=job.use_source_dir,
                    write=write,
                    target_path=target_html,
                )
                if write and html_res.output_path is not None:
                    claimed_outputs[_safe_resolve(html_res.output_path)] = Path(job.input_path)

                items.append(
                    BatchItemResult(
                        job=job,
                        mode="html",
                        status="ok",
                        exit_code=0,
                        template_name=check_result.template.name,
                        section_titles=check_result.section_titles,
                        html_output_path=html_res.output_path,
                    )
                )
                continue

            # mode == "pdf"
            target_pair: Optional[tuple[Path, Path]] = None
            if write:
                target_html, target_pdf = resolve_pdf_output_paths(
                    Path(job.input_path),
                    check_result.config,
                    out_path=job.out_path,
                    out_dir=job.out_dir,
                    use_source_dir=job.use_source_dir,
                )
                for candidate_target in (target_pdf, target_html):
                    resolved_target = _safe_resolve(candidate_target)
                    if resolved_target in claimed_outputs:
                        earlier = claimed_outputs[resolved_target]
                        raise ValidationError(
                            f"{job.input_path}: output path '{candidate_target}' collides with '{earlier}' "
                            "(use distinct filenames or separate output folders)"
                        )
                target_pair = (target_html, target_pdf)
            elif job.out_path is not None and job.out_dir is not None:
                raise ValidationError("--out and --out-dir cannot be used together")

            pdf_res = _render_checked_pdf(
                job.input_path,
                check_result,
                out_path=job.out_path,
                out_dir=job.out_dir,
                use_source_dir=job.use_source_dir,
                write=write,
                target_paths=target_pair,
            )
            if write:
                if pdf_res.html_output_path is not None:
                    claimed_outputs[_safe_resolve(pdf_res.html_output_path)] = Path(job.input_path)
                if pdf_res.pdf_output_path is not None:
                    claimed_outputs[_safe_resolve(pdf_res.pdf_output_path)] = Path(job.input_path)

            items.append(
                BatchItemResult(
                    job=job,
                    mode="pdf",
                    status="ok",
                    exit_code=0,
                    template_name=check_result.template.name,
                    section_titles=check_result.section_titles,
                    html_output_path=pdf_res.html_output_path,
                    pdf_output_path=pdf_res.pdf_output_path,
                    page_count=pdf_res.page_count,
                    page_count_target=pdf_res.page_count_target,
                    warning=pdf_res.warning,
                    pagination_warnings=pdf_res.pagination_warnings,
                    backend=pdf_res.backend,
                )
            )
        except ValidationError as exc:
            items.append(
                BatchItemResult(
                    job=job,
                    mode=mode,
                    status="validation_error",
                    exit_code=exc.exit_code,
                    error_message=exc.format_error(),
                )
            )
        except RenderError as exc:
            items.append(
                BatchItemResult(
                    job=job,
                    mode=mode,
                    status="render_error",
                    exit_code=exc.exit_code,
                    error_message=exc.format_error(),
                )
            )

    total = len(items)
    succeeded = sum(1 for item in items if item.status == "ok")
    failed = total - succeeded
    warnings = sum(
        (1 if item.warning else 0) + len(item.pagination_warnings)
        for item in items
        if item.status == "ok"
    )
    total_pages = sum(item.page_count or 0 for item in items if item.status == "ok")
    if failed == 0:
        exit_code = 0
    elif any(item.exit_code == 3 for item in items):
        exit_code = 3
    else:
        exit_code = 2

    return BatchSummary(
        mode=mode,
        items=tuple(items),
        total=total,
        succeeded=succeeded,
        failed=failed,
        warnings=warnings,
        total_pages=total_pages,
        exit_code=exit_code,
    )
