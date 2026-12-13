"""Command-line interface (`cv2pdf`) for mdcv2pdf."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Optional, Sequence

from mdcv2pdf import __version__
from mdcv2pdf.errors import MdCv2PdfError, ValidationError
from mdcv2pdf.pipeline import check_document, render_document_html, render_document_pdf
from mdcv2pdf.templates import discover_templates


def _parse_csv_sections(raw: str, flag_name: str) -> list[str]:
    """Parse a comma-separated list of section titles from a CLI flag."""
    items = [part.strip() for part in raw.split(",") if part.strip()]
    if not items:
        raise ValidationError(f"{flag_name} requires at least one section name")
    return items


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cv2pdf",
        description=(
            "Convert a Markdown CV or cover letter into printable HTML/PDF "
            "using configurable HTML templates."
        ),
    )
    parser.add_argument(
        "input",
        nargs="?",
        metavar="INPUT",
        help="Path to input Markdown CV or cover letter",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"cv2pdf {__version__}",
    )
    parser.add_argument("--config", metavar="PATH", help="Variant config file (.yaml, .yml, .json)")
    parser.add_argument("--template", metavar="NAME", help="Override template name")
    parser.add_argument("--out", metavar="PATH", help="Output file path")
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
                "MVP 2 (Stage 2: PyMuPDF PDF). Use --check, --html-only, or standard PDF conversion."
            )

        if args.list_templates:
            templates = discover_templates(templates_dir=templates_dir)
            for name, info in templates.items():
                print(_format_template_summary(name, info.defaults))
            return 0

        if not args.input:
            raise ValidationError(
                "missing required INPUT Markdown file "
                "(use --list-templates to list templates or --help for usage)"
            )

        cli_overrides = _collect_cli_overrides(args)
        input_path = Path(args.input)
        config_path = Path(args.config) if args.config else None

        if args.check:
            result = check_document(
                input_path,
                config_path=config_path,
                cli_overrides=cli_overrides,
                templates_dir=templates_dir,
            )
            sections_str = ", ".join(result.section_titles)
            print(f"Valid. Template: {result.template.name}. Sections: {sections_str}. No files written.")
            return 0

        if args.html_only:
            out_path = Path(args.out) if args.out else None
            render_res = render_document_html(
                input_path,
                config_path=config_path,
                cli_overrides=cli_overrides,
                templates_dir=templates_dir,
                out_path=out_path,
                write=True,
            )
            print(f"Wrote {render_res.output_path}")
            return 0

        out_path = Path(args.out) if args.out else None
        pdf_res = render_document_pdf(
            input_path,
            config_path=config_path,
            cli_overrides=cli_overrides,
            templates_dir=templates_dir,
            out_path=out_path,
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

    except MdCv2PdfError as exc:
        print(exc.format_error(), file=sys.stderr)
        return exc.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
