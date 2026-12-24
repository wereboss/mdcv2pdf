"""Command-line interface (`cv2pdf`) for mdcv2pdf."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Literal, Optional, Sequence

from mdcv2pdf import __version__
from mdcv2pdf.config import load_config_file
from mdcv2pdf.errors import MdCv2PdfError, ValidationError
from mdcv2pdf.pipeline import (
    BatchJob,
    check_document,
    render_document_html,
    render_document_pdf,
    resolve_input_paths,
    run_batch,
)
from mdcv2pdf.templates import discover_templates


def _is_safe_path_str(raw: str) -> bool:
    """Return True if raw path string is safe to pass to filesystem stat calls."""
    return (
        bool(raw)
        and "\x00" not in raw
        and "\n" not in raw
        and "\r" not in raw
        and len(raw) < 4096
    )


def _safe_exists(raw: str) -> bool:
    if not _is_safe_path_str(raw):
        return False
    try:
        return Path(raw).exists()
    except (OSError, ValueError):
        return False


def _safe_is_dir(raw: str) -> bool:
    if not _is_safe_path_str(raw):
        return False
    try:
        return Path(raw).is_dir()
    except (OSError, ValueError):
        return False


def _safe_is_file(raw: str) -> bool:
    if not _is_safe_path_str(raw):
        return False
    try:
        return Path(raw).is_file()
    except (OSError, ValueError):
        return False


def _parse_csv_sections(raw: str, flag_name: str) -> list[str]:
    """Parse a comma-separated list of section titles from a CLI flag."""
    items = [part.strip() for part in raw.split(",") if part.strip()]
    if not items:
        raise ValidationError(f"{flag_name} requires at least one section name")
    return items


def _resolve_cli_output_routing(
    raw_out: Optional[str],
    raw_out_dir: Optional[str],
    *,
    is_batch_mode: bool,
) -> tuple[Optional[Path], Optional[Path], bool]:
    """Classify CLI --out / --out-dir before Path normalization into (out_path, out_dir, use_source_dir)."""
    if raw_out is not None and raw_out_dir is not None:
        raise ValidationError("--out and --out-dir cannot be used together")

    if raw_out_dir is not None:
        if not raw_out_dir:
            raise ValidationError("--out-dir cannot be empty")
        if _safe_exists(raw_out_dir) and not _safe_is_dir(raw_out_dir):
            raise ValidationError(
                f"--out-dir path exists and is not a directory: {raw_out_dir}"
            )
        return None, Path(raw_out_dir), False

    if raw_out is not None:
        if not raw_out:
            raise ValidationError("--out cannot be empty")
        is_existing_dir = _safe_is_dir(raw_out)
        is_existing_file = _safe_is_file(raw_out)
        has_trailing_sep = raw_out.endswith("/") or raw_out.endswith("\\")
        has_output_file_ext = Path(raw_out).suffix.lower() in {".pdf", ".html", ".htm"}

        if not is_batch_mode:
            if is_existing_file and has_trailing_sep:
                raise ValidationError(
                    f"--out path exists and is not a directory: {raw_out}"
                )
            if is_existing_dir or has_trailing_sep:
                return None, Path(raw_out), False
            return Path(raw_out), None, False

        if is_existing_file:
            raise ValidationError(
                f"--out must be a folder path (not a file like '{raw_out}') "
                "when converting multiple inputs or a directory"
            )
        if is_existing_dir or has_trailing_sep:
            return None, Path(raw_out), False
        if has_output_file_ext:
            raise ValidationError(
                f"--out must be a folder path (not a file like '{raw_out}') "
                "when converting multiple inputs or a directory"
            )
        return None, Path(raw_out), False

    if is_batch_mode:
        return None, None, True
    return None, None, False


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cv2pdf",
        description=(
            "Convert Markdown CVs or cover letters into printable HTML/PDF "
            "using configurable HTML templates."
        ),
    )
    parser.add_argument(
        "inputs",
        nargs="*",
        metavar="INPUT",
        help="Path(s) to input Markdown file(s), wildcard pattern(s), or directory/directories",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"cv2pdf {__version__}",
    )
    parser.add_argument("--config", metavar="PATH", help="Variant config file (.yaml, .yml, .json)")
    parser.add_argument("--template", metavar="NAME", help="Override template name")
    parser.add_argument(
        "--out",
        metavar="PATH",
        help="Output file path (single file) or output folder path (single or batch)",
    )
    parser.add_argument(
        "--out-dir",
        metavar="PATH",
        help="Output directory for generated HTML/PDF files (mutually exclusive with --out)",
    )
    parser.add_argument(
        "--html-only",
        action="store_true",
        help="Render and write intermediate HTML only",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate Markdown, config, and template without writing any files",
    )
    parser.add_argument(
        "--list-templates",
        action="store_true",
        help="List discovered templates and exit",
    )
    parser.add_argument(
        "--templates-dir",
        metavar="PATH",
        help="Additional or override templates directory",
    )
    parser.add_argument("--page-size", metavar="VALUE", help="Override page size (e.g. A4, Letter)")
    parser.add_argument("--margins", metavar="VALUE", help="Override margins (e.g. 15mm)")
    parser.add_argument("--font", metavar="VALUE", help="Override font family or local .ttf/.otf")
    parser.add_argument("--font-size", metavar="VALUE", help="Override base font size (e.g. 10pt)")
    parser.add_argument("--line-height", metavar="FLOAT", help="Override line height (e.g. 1.25)")
    parser.add_argument(
        "--spacing",
        metavar="VALUE",
        help="Override spacing (compact, normal, relaxed, or CSS length)",
    )
    parser.add_argument(
        "--accent-color",
        metavar="HEX",
        help="Override accent hex color (e.g. #1f4e79)",
    )
    parser.add_argument(
        "--section-order",
        metavar="LIST",
        help="Comma-separated section order override",
    )
    parser.add_argument(
        "--include",
        metavar="LIST",
        help="Comma-separated sections to include",
    )
    parser.add_argument(
        "--exclude",
        metavar="LIST",
        help="Comma-separated sections to omit",
    )
    parser.add_argument(
        "--page-target",
        metavar="INT",
        help="Override target page count",
    )
    parser.add_argument(
        "--footer",
        metavar="MODE",
        help="Override print footer (name-and-page-numbers, page-numbers, none)",
    )
    parser.add_argument(
        "--header",
        metavar="TEXT",
        help="Override print header text (or 'none')",
    )
    parser.add_argument(
        "--tui",
        action="store_true",
        help="Interactive terminal UI (planned for Stage 4)",
    )
    return parser


def _collect_cli_overrides(args: argparse.Namespace) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    if args.template is not None:
        overrides["template"] = args.template
    if args.page_size is not None:
        overrides["page_size"] = args.page_size
    if args.margins is not None:
        overrides["margins"] = args.margins
    if args.font is not None:
        overrides["font"] = args.font
    if args.font_size is not None:
        overrides["font_size"] = args.font_size
    if args.line_height is not None:
        try:
            overrides["line_height"] = float(args.line_height)
        except ValueError as exc:
            raise ValidationError(
                f"invalid --line-height '{args.line_height}': expected a number between 0.8 and 3.5"
            ) from exc
    if args.spacing is not None:
        overrides["spacing"] = args.spacing
    if args.accent_color is not None:
        overrides["accent_color"] = args.accent_color
    if args.section_order is not None:
        overrides["section_order"] = _parse_csv_sections(args.section_order, "--section-order")
    if args.include is not None:
        overrides["include_sections"] = _parse_csv_sections(args.include, "--include")
    if args.exclude is not None:
        overrides["exclude_sections"] = _parse_csv_sections(args.exclude, "--exclude")
    if args.page_target is not None:
        try:
            overrides["page_count_target"] = int(args.page_target)
        except ValueError as exc:
            raise ValidationError(
                f"invalid --page-target '{args.page_target}': expected a positive integer"
            ) from exc
    if args.footer is not None:
        overrides["footer"] = args.footer
    if args.header is not None:
        overrides["header"] = args.header
    return overrides


def _format_template_summary(name: str, defaults: dict[str, Any]) -> str:
    doc_type = defaults.get("document_type", "cv")
    font = defaults.get("font", "default")
    font_size = defaults.get("font_size", "default")
    margins = defaults.get("margins", "default")
    accent = defaults.get("accent_color", "default")
    return f"{name} ({doc_type}): font={font}, size={font_size}, margins={margins}, accent={accent}"


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point returning process exit code (0, 2, or 3)."""
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    templates_dir = Path(args.templates_dir) if args.templates_dir else None

    try:
        if args.tui:
            raise ValidationError(
                "interactive TUI (--tui) is planned for Stage 4 and is not available in "
                "MVP 3 (Stage 3: Quick Batch Handling). Use --check, --html-only, or standard single/batch PDF conversion."
            )

        if args.list_templates:
            templates = discover_templates(templates_dir=templates_dir)
            for name, info in templates.items():
                print(_format_template_summary(name, info.defaults))
            return 0

        if not args.inputs:
            raise ValidationError(
                "missing required INPUT Markdown file "
                "(use --list-templates to list templates or --help for usage)"
            )

        cli_overrides = _collect_cli_overrides(args)
        resolved = resolve_input_paths(args.inputs)
        out_path, out_dir, use_source_dir = _resolve_cli_output_routing(
            args.out,
            args.out_dir,
            is_batch_mode=resolved.is_batch_mode,
        )
        config_path = Path(args.config) if args.config else None

        if not resolved.is_batch_mode:
            input_path = resolved.files[0]

            if args.check:
                result = check_document(
                    input_path,
                    config_path=config_path,
                    cli_overrides=cli_overrides,
                    templates_dir=templates_dir,
                )
                sections_str = ", ".join(result.section_titles)
                print(
                    f"Valid. Template: {result.template.name}. "
                    f"Sections: {sections_str}. No files written."
                )
                return 0

            if args.html_only:
                render_res = render_document_html(
                    input_path,
                    config_path=config_path,
                    cli_overrides=cli_overrides,
                    templates_dir=templates_dir,
                    out_path=out_path,
                    out_dir=out_dir,
                    use_source_dir=use_source_dir,
                    write=True,
                )
                print(f"Wrote {render_res.output_path}")
                return 0

            pdf_res = render_document_pdf(
                input_path,
                config_path=config_path,
                cli_overrides=cli_overrides,
                templates_dir=templates_dir,
                out_path=out_path,
                out_dir=out_dir,
                use_source_dir=use_source_dir,
                write=True,
            )
            page_label = "page" if pdf_res.page_count == 1 else "pages"
            print(f"Wrote {pdf_res.html_output_path}")
            print(f"Wrote {pdf_res.pdf_output_path} ({pdf_res.page_count} {page_label})")
            if pdf_res.warning:
                print(pdf_res.warning)
            for pwarn in pdf_res.pagination_warnings:
                print(pwarn, file=sys.stderr)
            return 0

        # Batch mode: pre-validate explicit shared --config once before per-document processing
        if config_path is not None:
            load_config_file(config_path)

        mode: Literal["check", "html", "pdf"]
        if args.check:
            mode = "check"
        elif args.html_only:
            mode = "html"
        else:
            mode = "pdf"

        jobs = [
            BatchJob(
                input_path=file_path,
                config_path=config_path,
                cli_overrides=cli_overrides,
                templates_dir=templates_dir,
                out_path=out_path,
                out_dir=out_dir,
                use_source_dir=use_source_dir,
            )
            for file_path in resolved.files
        ]
        summary = run_batch(jobs, mode=mode, write=(mode != "check"))

        for item in summary.items:
            if item.status != "ok":
                print(item.error_message, file=sys.stderr)
                continue

            if mode == "check":
                sections_str = ", ".join(item.section_titles)
                print(
                    f"Valid: {item.job.input_path} "
                    f"(Template: {item.template_name}, Sections: {sections_str})"
                )
            elif mode == "html":
                print(f"Wrote {item.html_output_path}")
            else:
                page_count = item.page_count or 0
                page_label = "page" if page_count == 1 else "pages"
                print(f"Wrote {item.html_output_path}")
                print(f"Wrote {item.pdf_output_path} ({page_count} {page_label})")
                if item.warning:
                    print(f"{item.job.input_path}: {item.warning}")
                for pwarn in item.pagination_warnings:
                    print(f"{item.job.input_path}: {pwarn}", file=sys.stderr)

        if mode == "check":
            print(
                f"Batch summary: {summary.succeeded}/{summary.total} valid, "
                f"{summary.failed} failure(s). No files written."
            )
        elif mode == "html":
            print(
                f"Batch summary: {summary.succeeded}/{summary.total} rendered (HTML only), "
                f"{summary.failed} failure(s)."
            )
        else:
            total_page_label = "page" if summary.total_pages == 1 else "pages"
            print(
                f"Batch summary: {summary.succeeded}/{summary.total} rendered "
                f"({summary.total_pages} total {total_page_label}), "
                f"{summary.warnings} warning(s), {summary.failed} failure(s)."
            )

        return summary.exit_code

    except MdCv2PdfError as exc:
        print(exc.format_error(), file=sys.stderr)
        return exc.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
