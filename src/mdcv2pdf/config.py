"""Two-phase 5-layer configuration cascade, schema validation, and section control."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Optional

import yaml

from mdcv2pdf.errors import ValidationError
from mdcv2pdf.models import Document
from mdcv2pdf.templates import TemplateInfo, get_template

_LENGTH_RE = re.compile(r"^(\d+(?:\.\d+)?)(mm|cm|in|pt|px)$")
_FONT_SIZE_RE = re.compile(r"^(\d+(?:\.\d+)?)(pt|px|mm|em|rem)$")
_SPACING_LEN_RE = re.compile(r"^(\d+(?:\.\d+)?)(pt|mm|px|em|rem)$")
_CUSTOM_PAGE_SIZE_RE = re.compile(
    r"^(\d+(?:\.\d+)?)(mm|cm|in|pt|px)\s*(?:[xX]|\s)\s*(\d+(?:\.\d+)?)(mm|cm|in|pt|px)$"
)
_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

_MARGIN_SIDES = frozenset({"top", "right", "bottom", "left"})
_FOOTER_MODES = frozenset({"name-and-page-numbers", "page-numbers", "none"})
_DOCUMENT_TYPES = frozenset({"cv", "letter"})
_RECOGNISED_PDF_BACKENDS = frozenset({"pymupdf", "weasyprint"})

BUILTIN_DEFAULTS: dict[str, Any] = {
    "template": "classic",
    "page_size": "A4",
    "margins": {"top": "15mm", "right": "15mm", "bottom": "15mm", "left": "15mm"},
    "font": "DejaVu Sans",
    "font_size": "10pt",
    "line_height": 1.35,
    "spacing": "normal",
    "accent_color": "#1f4e79",
    "section_order": [],
    "include_sections": [],
    "exclude_sections": [],
    "page_count_target": 2,
    "output": None,
    "footer": "name-and-page-numbers",
    "header": "none",
    "document_type": "cv",
    "pdf_backend": "pymupdf",
}

RECOGNISED_CONFIG_KEYS = frozenset(BUILTIN_DEFAULTS.keys())


@dataclass(frozen=True)
class Margins:
    """Resolved four-sided page margins."""

    top: str
    right: str
    bottom: str
    left: str


@dataclass(frozen=True)
class SpacingTokens:
    """Derived CSS spacing variables from the spacing preset or explicit length."""

    section_gap: str
    entry_gap: str
    paragraph_gap: str
    bullet_gap: str


@dataclass(frozen=True)
class ResolvedConfig:
    """Fully validated configuration merged across all 5 cascade layers."""

    template: str
    page_size: str
    css_page_size: str
    margins: Margins
    font: str
    css_font_family: str
    font_face_css: Optional[str]
    font_size: str
    line_height: float
    spacing: str
    spacing_tokens: SpacingTokens
    accent_color: str
    section_order: tuple[str, ...]
    include_sections: tuple[str, ...]
    exclude_sections: tuple[str, ...]
    page_count_target: Optional[int]
    output: Optional[str]
    footer: str
    header: str
    document_type: str
    font_file_path: Optional[Path] = None
    pdf_backend: str = "pymupdf"


_SPACING_PRESETS: dict[str, SpacingTokens] = {
    "compact": SpacingTokens(
        section_gap="8pt",
        entry_gap="3pt",
        paragraph_gap="3pt",
        bullet_gap="1.5pt",
    ),
    "normal": SpacingTokens(
        section_gap="12pt",
        entry_gap="6pt",
        paragraph_gap="5pt",
        bullet_gap="2.5pt",
    ),
    "relaxed": SpacingTokens(
        section_gap="16pt",
        entry_gap="9pt",
        paragraph_gap="7pt",
        bullet_gap="4pt",
    ),
}


def _safe_is_file(candidate: str) -> Optional[Path]:
    """Guard filesystem `stat()` against newlines, excessive lengths, and OS errors."""
    if "\n" in candidate or "\r" in candidate or len(candidate) >= 1024:
        return None
    try:
        path = Path(candidate)
        if path.is_file():
            return path
    except (OSError, ValueError):
        return None
    return None


def _validate_css_length(
    value: Any,
    *,
    pattern: re.Pattern[str],
    allow_zero: bool,
    field_name: str,
    source: Optional[str],
    line: Optional[int],
) -> str:
    if not isinstance(value, str):
        raise ValidationError(
            f"invalid {field_name}: expected a CSS length string",
            source=source,
            line=line,
        )
    cleaned = value.strip()
    m = pattern.match(cleaned)
    if not m:
        raise ValidationError(
            f"invalid {field_name} '{value}': expected a valid CSS length",
            source=source,
            line=line,
        )
    num = float(m.group(1))
    if not allow_zero and num <= 0:
        raise ValidationError(
            f"invalid {field_name} '{value}': value must be greater than 0",
            source=source,
            line=line,
        )
    if allow_zero and num < 0:
        raise ValidationError(
            f"invalid {field_name} '{value}': value must be >= 0",
            source=source,
            line=line,
        )
    return cleaned


def _validate_page_size(
    value: Any,
    *,
    source: Optional[str],
    line: Optional[int],
) -> tuple[str, str]:
    """Validate `page_size` and return `(normalized_display, css_page_size)`."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(
            "invalid page_size: expected 'A4', 'Letter', or '<W><unit> x <H><unit>'",
            source=source,
            line=line,
        )
    cleaned = value.strip()
    lowered = cleaned.lower()
    if lowered == "a4":
        return "A4", "A4"
    if lowered == "letter":
        return "Letter", "Letter"

    m = _CUSTOM_PAGE_SIZE_RE.match(cleaned)
    if m:
        w, wu, h, hu = m.group(1), m.group(2), m.group(3), m.group(4)
        if float(w) > 0 and float(h) > 0:
            css_val = f"{w}{wu} {h}{hu}"
            return cleaned, css_val

    raise ValidationError(
        f"invalid page_size '{value}': expected 'A4', 'Letter', or '<W><unit> x <H><unit>'",
        source=source,
        line=line,
    )


def _merge_margins(
    current: dict[str, str],
    incoming: Any,
    *,
    source: Optional[str],
    line: Optional[int],
) -> dict[str, str]:
    """Deep-merge scalar or partial-dict margins onto the current margins mapping."""
    updated = dict(current)
    if isinstance(incoming, str):
        val = _validate_css_length(
            incoming,
            pattern=_LENGTH_RE,
            allow_zero=True,
            field_name="margins",
            source=source,
            line=line,
        )
        for side in _MARGIN_SIDES:
            updated[side] = val
        return updated

    if isinstance(incoming, dict):
        for k, v in incoming.items():
            side = str(k).strip().lower()
            if side not in _MARGIN_SIDES:
                raise ValidationError(
                    f"invalid margin side '{k}': expected top, right, bottom, or left",
                    source=source,
                    line=line,
                )
            updated[side] = _validate_css_length(
                v,
                pattern=_LENGTH_RE,
                allow_zero=True,
                field_name=f"margins.{side}",
                source=source,
                line=line,
            )
        return updated

    raise ValidationError(
        "invalid margins: expected a CSS length string (e.g. '15mm') or a mapping of sides",
        source=source,
        line=line,
    )


def _resolve_font(
    value: Any,
    *,
    base_dir: Optional[Path],
    source: Optional[str],
    line: Optional[int],
) -> tuple[str, str, Optional[str], Optional[Path]]:
    """Validate `font` as a system font family or local `.ttf`/`.otf` file.

    Returns `(raw_font, css_font_family, optional_font_face_css, optional_font_file_path)`.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(
            "invalid font: expected a font family name or local .ttf/.otf file path",
            source=source,
            line=line,
        )
    cleaned = value.strip()
    lowered = cleaned.lower()
    is_font_file_ref = lowered.endswith((".ttf", ".otf"))

    if is_font_file_ref:
        font_path = _safe_is_file(cleaned)
        if font_path is None and base_dir is not None and "\n" not in cleaned and len(cleaned) < 1024:
            try:
                candidate = base_dir / cleaned
                if candidate.is_file():
                    font_path = candidate
            except (OSError, ValueError):
                font_path = None

        if font_path is None:
            raise ValidationError(
                f"font file not found: {cleaned}",
                source=source,
                line=line,
            )

        resolved = font_path.resolve()
        fmt = "truetype" if resolved.suffix.lower() == ".ttf" else "opentype"
        uri = resolved.as_uri()
        font_face = (
            "@font-face {\n"
            "  font-family: 'mdcv2pdf-custom-font';\n"
            f"  src: url('{uri}') format('{fmt}');\n"
            "}"
        )
        return cleaned, "'mdcv2pdf-custom-font', sans-serif", font_face, resolved

    # System font stack / family name
    return cleaned, cleaned, None, None


def _validate_line_height(
    value: Any,
    *,
    source: Optional[str],
    line: Optional[int],
) -> float:
    if isinstance(value, bool):
        raise ValidationError(
            "invalid line_height: expected a number between 0.8 and 3.5",
            source=source,
            line=line,
        )
    try:
        lh = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            f"invalid line_height '{value}': expected a number between 0.8 and 3.5",
            source=source,
            line=line,
        ) from exc

    if not (0.8 <= lh <= 3.5):
        raise ValidationError(
            f"invalid line_height '{value}': must be between 0.8 and 3.5",
            source=source,
            line=line,
        )
    return lh


def _validate_spacing(
    value: Any,
    *,
    source: Optional[str],
    line: Optional[int],
) -> tuple[str, SpacingTokens]:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(
            "invalid spacing: expected 'compact', 'normal', 'relaxed', or a CSS length",
            source=source,
            line=line,
        )
    cleaned = value.strip()
    lowered = cleaned.lower()
    if lowered in _SPACING_PRESETS:
        return lowered, _SPACING_PRESETS[lowered]

    m = _SPACING_LEN_RE.match(cleaned)
    if m:
        num = float(m.group(1))
        unit = m.group(2)
        if num > 0:
            def _fmt(v: float) -> str:
                return f"{v:g}{unit}"

            return cleaned, SpacingTokens(
                section_gap=_fmt(num),
                entry_gap=_fmt(num * 0.5),
                paragraph_gap=_fmt(num * 0.4),
                bullet_gap=_fmt(num * 0.2),
            )

    raise ValidationError(
        f"invalid spacing '{value}': expected 'compact', 'normal', 'relaxed', or positive CSS length",
        source=source,
        line=line,
    )


def _validate_accent_color(
    value: Any,
    *,
    source: Optional[str],
    line: Optional[int],
) -> str:
    if not isinstance(value, str) or not _HEX_COLOR_RE.match(value.strip()):
        raise ValidationError(
            f"invalid accent_color '{value}': expected CSS hex color #RGB or #RRGGBB",
            source=source,
            line=line,
        )
    return value.strip()


def _validate_section_list(
    value: Any,
    *,
    field_name: str,
    source: Optional[str],
    line: Optional[int],
) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, (list, tuple)):
        raise ValidationError(
            f"invalid {field_name}: expected a list of section names",
            source=source,
            line=line,
        )
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValidationError(
                f"invalid {field_name}: each section name must be a non-empty string",
                source=source,
                line=line,
            )
        result.append(item.strip())
    return tuple(result)


def _validate_page_count_target(
    value: Any,
    *,
    source: Optional[str],
    line: Optional[int],
) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, bool) or isinstance(value, float):
        raise ValidationError(
            f"invalid page_count_target '{value}': expected a positive integer",
            source=source,
            line=line,
        )
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            f"invalid page_count_target '{value}': expected a positive integer",
            source=source,
            line=line,
        ) from exc
    if parsed < 1:
        raise ValidationError(
            f"invalid page_count_target '{value}': must be >= 1",
            source=source,
            line=line,
        )
    return parsed


def _validate_footer(
    value: Any,
    *,
    source: Optional[str],
    line: Optional[int],
) -> str:
    if not isinstance(value, str) or value.strip().lower() not in _FOOTER_MODES:
        raise ValidationError(
            f"invalid footer '{value}': expected 'name-and-page-numbers', 'page-numbers', or 'none'",
            source=source,
            line=line,
        )
    return value.strip().lower()


def _validate_header(
    value: Any,
    *,
    source: Optional[str],
    line: Optional[int],
) -> str:
    if value is None:
        return "none"
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(
            "invalid header: expected 'none' or a non-empty header text string",
            source=source,
            line=line,
        )
    cleaned = value.strip()
    if cleaned.lower() == "none":
        return "none"
    return cleaned


def _validate_document_type(
    value: Any,
    *,
    source: Optional[str],
    line: Optional[int],
) -> str:
    if not isinstance(value, str) or value.strip().lower() not in _DOCUMENT_TYPES:
        raise ValidationError(
            f"invalid document_type '{value}': expected 'cv' or 'letter'",
            source=source,
            line=line,
        )
    return value.strip().lower()


def _validate_output(
    value: Any,
    *,
    source: Optional[str],
    line: Optional[int],
) -> Optional[str]:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(
            "invalid output: expected a non-empty file path string",
            source=source,
            line=line,
        )
    return value.strip()


def _validate_pdf_backend(
    value: Any,
    *,
    source: Optional[str],
    line: Optional[int],
) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(
            "invalid pdf_backend: expected 'pymupdf' or 'weasyprint'",
            source=source,
            line=line,
        )
    cleaned = value.strip().lower()
    if cleaned not in _RECOGNISED_PDF_BACKENDS:
        raise ValidationError(
            f"invalid pdf_backend '{value}': expected 'pymupdf' or 'weasyprint'",
            source=source,
            line=line,
        )
    return cleaned


def load_config_file(path: Path) -> dict[str, Any]:
    """Load and validate a YAML (`.yaml`/`.yml`) or JSON (`.json`) configuration file."""
    cfg_path = Path(path)
    source_name = str(cfg_path)

    if not cfg_path.exists():
        raise ValidationError(
            f"configuration file not found: {source_name}",
            source=source_name,
        )
    if cfg_path.is_dir():
        raise ValidationError(
            f"configuration path is a directory, not a file: {source_name}",
            source=source_name,
        )

    try:
        raw_text = cfg_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValidationError(
            f"unable to read configuration file: {exc}",
            source=source_name,
            line=1,
        ) from exc

    if cfg_path.suffix.lower() == ".json":
        try:
            loaded = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise ValidationError(
                f"invalid JSON in configuration file: {exc.msg}",
                source=source_name,
                line=exc.lineno,
            ) from exc
    else:
        try:
            loaded = yaml.safe_load(raw_text)
        except yaml.YAMLError as exc:
            mark = getattr(exc, "problem_mark", None)
            line_no = (mark.line + 1) if mark is not None else 1
            detail = getattr(exc, "problem", None) or str(exc)
            raise ValidationError(
                f"invalid YAML in configuration file: {detail}",
                source=source_name,
                line=line_no,
            ) from exc

    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ValidationError(
            "configuration file must be a key-value mapping",
            source=source_name,
            line=1,
        )

    for key in loaded:
        if key not in RECOGNISED_CONFIG_KEYS:
            raise ValidationError(
                f"unknown configuration key '{key}'",
                source=source_name,
            )

    return dict(loaded)


def resolve_config(
    *,
    document: Document,
    config_data: Optional[dict[str, Any]] = None,
    config_source: Optional[str] = None,
    config_dir: Optional[Path] = None,
    cli_overrides: Optional[dict[str, Any]] = None,
    templates_dir: Optional[Path] = None,
) -> tuple[ResolvedConfig, TemplateInfo]:
    """Run two-phase 5-layer config cascade and return `(ResolvedConfig, TemplateInfo)`."""
    doc_source = str(document.source_path) if document.source_path is not None else "<input>"
    doc_dir = document.source_path.parent if document.source_path is not None else None
    cfg_dict = dict(config_data or {})
    cli_dict = {k: v for k, v in (cli_overrides or {}).items() if v is not None}

    # Check unknown CLI override keys defensively
    for key in cli_dict:
        if key not in RECOGNISED_CONFIG_KEYS:
            raise ValidationError(f"unknown configuration key '{key}'")

    # --- Phase 1: Resolve Effective Template Name ---
    effective_template: str = BUILTIN_DEFAULTS["template"]
    fm = document.frontmatter
    fm_lines = document.frontmatter_lines

    if "template" in fm and fm["template"] is not None:
        if not isinstance(fm["template"], str) or not fm["template"].strip():
            raise ValidationError(
                "invalid template: expected a non-empty template name",
                source=doc_source,
                line=fm_lines.get("template"),
            )
        effective_template = fm["template"].strip()

    if "template" in cfg_dict and cfg_dict["template"] is not None:
        if not isinstance(cfg_dict["template"], str) or not cfg_dict["template"].strip():
            raise ValidationError(
                "invalid template: expected a non-empty template name",
                source=config_source,
            )
        effective_template = cfg_dict["template"].strip()

    if "template" in cli_dict:
        if not isinstance(cli_dict["template"], str) or not cli_dict["template"].strip():
            raise ValidationError("invalid template: expected a non-empty template name")
        effective_template = cli_dict["template"].strip()

    template_info = get_template(effective_template, templates_dir=templates_dir)

    # --- Phase 2: Merge All 5 Layers (Lowest -> Highest Priority) ---
    # Track provenance `(source, line, base_dir)` per key for accurate error reporting
    merged: dict[str, Any] = dict(BUILTIN_DEFAULTS)
    margins_dict: dict[str, str] = dict(BUILTIN_DEFAULTS["margins"])
    provenance: dict[str, tuple[Optional[str], Optional[int], Optional[Path]]] = {
        k: (None, None, None) for k in BUILTIN_DEFAULTS
    }

    layers: list[tuple[dict[str, Any], Optional[str], Optional[dict[str, int]], Optional[Path], bool]] = [
        (
            template_info.defaults,
            str(template_info.defaults_file) if template_info.defaults_file else None,
            None,
            template_info.path,
            False,
        ),
        (
            {k: v for k, v in fm.items() if k in RECOGNISED_CONFIG_KEYS},
            doc_source,
            fm_lines,
            doc_dir,
            False,
        ),
        (
            cfg_dict,
            config_source,
            None,
            config_dir,
            True,
        ),
        (
            cli_dict,
            None,
            None,
            Path.cwd(),
            True,
        ),
    ]

    for layer_data, layer_source, layer_lines, layer_base_dir, strict_keys in layers:
        for key, value in layer_data.items():
            if key not in RECOGNISED_CONFIG_KEYS:
                if strict_keys:
                    raise ValidationError(
                        f"unknown configuration key '{key}'",
                        source=layer_source,
                    )
                continue
            key_line = layer_lines.get(key) if layer_lines else None
            if key == "margins":
                if value is not None:
                    margins_dict = _merge_margins(
                        margins_dict,
                        value,
                        source=layer_source,
                        line=key_line,
                    )
                    provenance["margins"] = (layer_source, key_line, layer_base_dir)
            else:
                # Allow explicit `page_count_target: null` or `output: null` to clear defaults
                if value is None and key not in {"page_count_target", "output", "header"}:
                    continue
                merged[key] = value
                provenance[key] = (layer_source, key_line, layer_base_dir)

    # Validate every merged field with exact provenance
    def _prov(key: str) -> tuple[Optional[str], Optional[int], Optional[Path]]:
        return provenance.get(key, (None, None, None))

    ps_src, ps_line, _ = _prov("page_size")
    page_size, css_page_size = _validate_page_size(
        merged["page_size"], source=ps_src, line=ps_line
    )

    f_src, f_line, f_base = _prov("font")
    font, css_font_family, font_face_css, font_file_path = _resolve_font(
        merged["font"], base_dir=f_base, source=f_src, line=f_line
    )

    fs_src, fs_line, _ = _prov("font_size")
    font_size = _validate_css_length(
        merged["font_size"],
        pattern=_FONT_SIZE_RE,
        allow_zero=False,
        field_name="font_size",
        source=fs_src,
        line=fs_line,
    )

    lh_src, lh_line, _ = _prov("line_height")
    line_height = _validate_line_height(
        merged["line_height"], source=lh_src, line=lh_line
    )

    sp_src, sp_line, _ = _prov("spacing")
    spacing, spacing_tokens = _validate_spacing(
        merged["spacing"], source=sp_src, line=sp_line
    )

    ac_src, ac_line, _ = _prov("accent_color")
    accent_color = _validate_accent_color(
        merged["accent_color"], source=ac_src, line=ac_line
    )

    so_src, so_line, _ = _prov("section_order")
    section_order = _validate_section_list(
        merged["section_order"], field_name="section_order", source=so_src, line=so_line
    )

    inc_src, inc_line, _ = _prov("include_sections")
    include_sections = _validate_section_list(
        merged["include_sections"], field_name="include_sections", source=inc_src, line=inc_line
    )

    exc_src, exc_line, _ = _prov("exclude_sections")
    exclude_sections = _validate_section_list(
        merged["exclude_sections"], field_name="exclude_sections", source=exc_src, line=exc_line
    )

    pt_src, pt_line, _ = _prov("page_count_target")
    page_count_target = _validate_page_count_target(
        merged["page_count_target"], source=pt_src, line=pt_line
    )

    out_src, out_line, _ = _prov("output")
    output = _validate_output(merged["output"], source=out_src, line=out_line)

    ft_src, ft_line, _ = _prov("footer")
    footer = _validate_footer(merged["footer"], source=ft_src, line=ft_line)

    hd_src, hd_line, _ = _prov("header")
    header = _validate_header(merged["header"], source=hd_src, line=hd_line)

    dt_src, dt_line, _ = _prov("document_type")
    document_type = _validate_document_type(
        merged["document_type"], source=dt_src, line=dt_line
    )

    pb_src, pb_line, _ = _prov("pdf_backend")
    pdf_backend = _validate_pdf_backend(
        merged["pdf_backend"], source=pb_src, line=pb_line
    )

    resolved = ResolvedConfig(
        template=template_info.name,
        page_size=page_size,
        css_page_size=css_page_size,
        margins=Margins(
            top=margins_dict["top"],
            right=margins_dict["right"],
            bottom=margins_dict["bottom"],
            left=margins_dict["left"],
        ),
        font=font,
        css_font_family=css_font_family,
        font_face_css=font_face_css,
        font_size=font_size,
        line_height=line_height,
        spacing=spacing,
        spacing_tokens=spacing_tokens,
        accent_color=accent_color,
        section_order=section_order,
        include_sections=include_sections,
        exclude_sections=exclude_sections,
        page_count_target=page_count_target,
        output=output,
        footer=footer,
        header=header,
        document_type=document_type,
        font_file_path=font_file_path,
        pdf_backend=pdf_backend,
    )
    return resolved, template_info


def apply_section_control(document: Document, config: ResolvedConfig) -> Document:
    """Filter and reorder `document.sections` deterministically according to `config`."""
    include_lower = {s.strip().lower() for s in config.include_sections}
    exclude_lower = {s.strip().lower() for s in config.exclude_sections}

    active = list(document.sections)

    # For letter templates, ## Metadata is consumed into document.letter_metadata
    # and omitted from rendered body sections unless explicitly included.
    if config.document_type == "letter" and "metadata" not in include_lower:
        active = [s for s in active if s.title.strip().lower() != "metadata"]

    if include_lower:
        active = [s for s in active if s.title.strip().lower() in include_lower]

    if exclude_lower:
        active = [s for s in active if s.title.strip().lower() not in exclude_lower]

    if config.section_order:
        ordered = []
        used_indices: set[int] = set()
        for wanted in config.section_order:
            wanted_lower = wanted.strip().lower()
            for idx, sec in enumerate(active):
                if idx not in used_indices and sec.title.strip().lower() == wanted_lower:
                    ordered.append(sec)
                    used_indices.add(idx)
        for idx, sec in enumerate(active):
            if idx not in used_indices:
                ordered.append(sec)
        active = ordered

    return replace(document, sections=tuple(active))
