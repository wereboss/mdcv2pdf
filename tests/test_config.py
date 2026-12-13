"""Tests for two-phase 5-layer configuration cascade, section control, custom page size, and fonts."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mdcv2pdf.config import apply_section_control, load_config_file, resolve_config
from mdcv2pdf.errors import ValidationError
from mdcv2pdf.parser import parse_text


class TestTwoPhaseFiveLayerCascade:
    def test_precedence_builtin_template_frontmatter_config_cli(self, tmp_path: Path) -> None:
        # Layer 3 (frontmatter): sets template=modern, accent_color, font_size, line_height, footer
        md = (
            "---\n"
            "template: modern\n"
            "accent_color: \"#111111\"\n"
            "font_size: 11pt\n"
            "line_height: 1.5\n"
            "footer: page-numbers\n"
            "header: \"Frontmatter Header\"\n"
            "---\n"
            "# Alex Morgan\n\n## Summary\nHello.\n"
        )
        doc = parse_text(md, source_name="cv.md", source_path=tmp_path / "cv.md")

        # Layer 4 (--config YAML): overrides template -> compact, font_size -> 9.5pt, header -> Config Header
        cfg_file = tmp_path / "variant.yaml"
        cfg_file.write_text(
            "template: compact\n"
            "font_size: 9.5pt\n"
            "header: \"Config Header\"\n"
            "page_count_target: null\n",
            encoding="utf-8",
        )
        cfg_data = load_config_file(cfg_file)

        # Layer 5 (CLI): overrides accent_color -> #0b5345
        resolved, tpl = resolve_config(
            document=doc,
            config_data=cfg_data,
            config_source=str(cfg_file),
            config_dir=tmp_path,
            cli_overrides={"accent_color": "#0b5345"},
        )

        # Phase 1 selected `compact` (config beat frontmatter `modern`)
        assert resolved.template == "compact"
        assert tpl.name == "compact"
        # Inherited from Layer 2 (`compact/defaults.yaml`): margins=11mm, spacing=compact
        assert resolved.margins.top == "11mm"
        assert resolved.spacing == "compact"
        # Inherited from Layer 3 (frontmatter): line_height=1.5, footer=page-numbers
        assert resolved.line_height == 1.5
        assert resolved.footer == "page-numbers"
        # Overridden by Layer 4 (config YAML): font_size=9.5pt, header, page_count_target=None
        assert resolved.font_size == "9.5pt"
        assert resolved.header == "Config Header"
        assert resolved.page_count_target is None
        # Overridden by Layer 5 (CLI): accent_color
        assert resolved.accent_color == "#0b5345"

    def test_cli_template_override_reloads_selected_template_defaults(self, tmp_path: Path) -> None:
        md = "---\ntemplate: classic\n---\n# Alex Morgan\n\n## Summary\nHello.\n"
        doc = parse_text(md, source_name="cv.md", source_path=tmp_path / "cv.md")

        # JSON config sets template: modern; CLI overrides to compact -> compact defaults must load
        json_cfg = tmp_path / "variant.json"
        json_cfg.write_text(
            json.dumps({"template": "modern", "accent_color": "#224466"}),
            encoding="utf-8",
        )
        cfg_data = load_config_file(json_cfg)

        resolved, tpl = resolve_config(
            document=doc,
            config_data=cfg_data,
            config_source=str(json_cfg),
            config_dir=tmp_path,
            cli_overrides={"template": "compact"},
        )
        assert tpl.name == "compact"
        assert resolved.font_size == "9pt"
        assert resolved.margins.top == "11mm"
        assert resolved.line_height == 1.2
        assert resolved.accent_color == "#224466"

    def test_partial_margins_deep_merge_across_layers(self, tmp_path: Path) -> None:
        # Template `classic` defaults margins to 15mm all sides.
        # Frontmatter sets top=10mm, bottom=12mm.
        # Config sets left=18mm.
        md = (
            "---\n"
            "template: classic\n"
            "margins:\n"
            "  top: 10mm\n"
            "  bottom: 12mm\n"
            "---\n"
            "# Alex Morgan\n\n## Summary\nHi.\n"
        )
        doc = parse_text(md, source_name="cv.md")
        resolved, _ = resolve_config(
            document=doc,
            config_data={"margins": {"left": "18mm"}},
            config_source="variant.yaml",
        )
        assert resolved.margins.top == "10mm"
        assert resolved.margins.right == "15mm"
        assert resolved.margins.bottom == "12mm"
        assert resolved.margins.left == "18mm"

        # Scalar CLI override expands to all 4 sides
        resolved_scalar, _ = resolve_config(
            document=doc,
            config_data={"margins": {"left": "18mm"}},
            cli_overrides={"margins": "8mm"},
        )
        assert resolved_scalar.margins.top == "8mm"
        assert resolved_scalar.margins.right == "8mm"
        assert resolved_scalar.margins.bottom == "8mm"
        assert resolved_scalar.margins.left == "8mm"


class TestSectionControlAndNormalization:
    def test_case_insensitive_include_exclude_and_section_order(self) -> None:
        md = (
            "# Alex Morgan\n\n"
            "## Summary\nBio.\n"
            "## Experience\n### Role | Example Bank | 2024\n"
            "## Skills\nPython\n"
            "## Education\n### BSc | Example Uni | 2020\n"
        )
        doc = parse_text(md)
        cfg, _ = resolve_config(
            document=doc,
            cli_overrides={
                "include_sections": ["summary", "EXPERIENCE", "skills", "education"],
                "exclude_sections": ["EDUCATION"],
                "section_order": ["skills", "summary"],
            },
        )
        filtered = apply_section_control(doc, cfg)
        titles = [s.title for s in filtered.sections]
        # Ordered sections first, then remaining active sections in original Markdown order
        assert titles == ["Skills", "Summary", "Experience"]

    def test_letter_metadata_omitted_from_body_unless_explicitly_included(self, sample_letter_md: str) -> None:
        doc = parse_text(sample_letter_md)
        cfg, _ = resolve_config(document=doc, cli_overrides={"template": "letter"})
        filtered = apply_section_control(doc, cfg)
        assert [s.title for s in filtered.sections] == ["Salutation", "Body", "Closing"]
        assert filtered.get_metadata("recipient") == "Hiring Manager"

    @pytest.mark.parametrize(
        ("raw_size", "expected_css"),
        [
            ("a4", "A4"),
            ("A4", "A4"),
            ("letter", "Letter"),
            ("210mm x 297mm", "210mm 297mm"),
            ("210mm X 297mm", "210mm 297mm"),
            ("8.5in x 11in", "8.5in 11in"),
            ("210mm 297mm", "210mm 297mm"),
        ],
    )
    def test_page_size_css_normalization(self, raw_size: str, expected_css: str) -> None:
        doc = parse_text("# Alex Morgan\n\n## Summary\nHi.\n")
        cfg, _ = resolve_config(document=doc, cli_overrides={"page_size": raw_size})
        assert cfg.css_page_size == expected_css

    def test_explicit_spacing_length_derives_tokens(self) -> None:
        doc = parse_text("# Alex Morgan\n\n## Summary\nHi.\n")
        cfg, _ = resolve_config(document=doc, cli_overrides={"spacing": "10pt"})
        assert cfg.spacing == "10pt"
        assert cfg.spacing_tokens.section_gap == "10pt"
        assert cfg.spacing_tokens.entry_gap == "5pt"
        assert cfg.spacing_tokens.paragraph_gap == "4pt"
        assert cfg.spacing_tokens.bullet_gap == "2pt"


class TestLocalFontAndOSErrorGuard:
    def test_local_ttf_and_otf_generate_font_face(self, tmp_path: Path, dummy_ttf_file: Path) -> None:
        doc = parse_text("# Alex Morgan\n\n## Summary\nHi.\n", source_path=tmp_path / "cv.md")
        cfg_ttf, _ = resolve_config(document=doc, cli_overrides={"font": str(dummy_ttf_file)})
        assert cfg_ttf.font_face_css is not None
        assert "@font-face" in cfg_ttf.font_face_css
        assert "file://" in cfg_ttf.font_face_css
        assert "format('truetype')" in cfg_ttf.font_face_css
        assert "mdcv2pdf-custom-font" in cfg_ttf.css_font_family

        # Relative .otf file resolved relative to config_dir
        otf_file = tmp_path / "CustomSerif.otf"
        otf_file.write_bytes(b"OTTOdummy-otf-data")
        cfg_otf, _ = resolve_config(
            document=doc,
            config_data={"font": "CustomSerif.otf"},
            config_source=str(tmp_path / "variant.yaml"),
            config_dir=tmp_path,
        )
        assert cfg_otf.font_face_css is not None
        assert "format('opentype')" in cfg_otf.font_face_css

    def test_oserror_guard_on_long_and_multiline_font_strings(self) -> None:
        doc = parse_text("# Alex Morgan\n\n## Summary\nHi.\n")

        # Overlong .ttf path (>1024 chars) must raise ValidationError, NOT OSError
        long_ttf = ("a" * 1500) + ".ttf"
        with pytest.raises(ValidationError) as exc_info:
            resolve_config(document=doc, cli_overrides={"font": long_ttf})
        assert "font file not found" in exc_info.value.message.lower()

        # Multiline .ttf string must raise ValidationError, NOT OSError
        multiline_ttf = "line1\nline2.ttf"
        with pytest.raises(ValidationError):
            resolve_config(document=doc, cli_overrides={"font": multiline_ttf})

        # Overlong or multiline system font stack must not crash with OSError
        long_stack = "DejaVu Sans, " + ("FallbackFont, " * 100) + "sans-serif"
        cfg, _ = resolve_config(document=doc, cli_overrides={"font": long_stack})
        assert cfg.font_face_css is None
        assert "DejaVu Sans" in cfg.css_font_family
