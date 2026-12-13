"""Jinja2 HTML renderer and `@page` print furniture CSS builder."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from jinja2 import Environment, FileSystemLoader, TemplateError
from markupsafe import Markup

from mdcv2pdf.config import ResolvedConfig
from mdcv2pdf.errors import RenderError
from mdcv2pdf.models import Document
from mdcv2pdf.templates import TemplateInfo


@dataclass(frozen=True)
class PrintFurniture:
    """CSS `content:` expressions for `@page` top/bottom margin boxes."""

    header_css: Optional[Markup]
    footer_css: Optional[Markup]


def escape_css_string(value: str) -> str:
    """Escape a string for safe inclusion inside a double-quoted CSS string literal."""
    out: list[str] = []
    for ch in value:
        code = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\r":
            continue
        elif ch == "\n":
            out.append("\\A ")
        elif code < 0x20 or code == 0x7F:
            out.append(f"\\{code:x} ")
        else:
            out.append(ch)
    escaped = "".join(out)
    # Prevent closing `<style>` tag injection inside HTML `<style>` blocks
    return escaped.replace("</", "<\\/")


def _sanitize_css_font_family(value: str) -> Markup:
    """Return a Markup-wrapped CSS font-family declaration value safe inside `<style>`."""
    cleaned = value.replace("\r", "").replace("\n", " ").replace(";", "").replace("{", "").replace("}", "")
    cleaned = cleaned.replace("</", "<\\/")
    return Markup(cleaned)


def build_print_furniture(document: Document, config: ResolvedConfig) -> PrintFurniture:
    """Build CSS `content:` expressions for `@top-center` and `@bottom-center` margin boxes."""
    header_css: Optional[Markup] = None
    if config.header.lower() != "none":
        header_css = Markup(f'"{escape_css_string(config.header)}"')

    footer_css: Optional[Markup] = None
    if config.footer == "name-and-page-numbers":
        escaped_name = escape_css_string(document.name)
        footer_css = Markup(f'"{escaped_name} \u2014 page " counter(page) " of " counter(pages)')
    elif config.footer == "page-numbers":
        footer_css = Markup('"page " counter(page) " of " counter(pages)')

    return PrintFurniture(header_css=header_css, footer_css=footer_css)


def render_html(
    document: Document,
    config: ResolvedConfig,
    template_info: TemplateInfo,
) -> str:
    """Render a validated Document to standalone HTML using the selected Jinja2 template."""
    env = Environment(
        loader=FileSystemLoader(str(template_info.path)),
        autoescape=True,
        keep_trailing_newline=True,
    )

    css_font_family = _sanitize_css_font_family(config.css_font_family)
    font_face_css = Markup(config.font_face_css) if config.font_face_css else Markup("")
    print_furniture = build_print_furniture(document, config)

    context = {
        "document": document,
        "config": config,
        "spacing": config.spacing_tokens,
        "css_page_size": config.css_page_size,
        "css_font_family": css_font_family,
        "font_face_css": font_face_css,
        "print_furniture": print_furniture,
    }

    try:
        template = env.get_template("template.html")
        return template.render(**context)
    except TemplateError as exc:
        raise RenderError(
            f"failed to render template '{template_info.name}': {exc}",
            source=str(template_info.template_file),
        ) from exc
    except Exception as exc:
        raise RenderError(
            f"unexpected error rendering template '{template_info.name}': {exc}",
            source=str(template_info.template_file),
        ) from exc
