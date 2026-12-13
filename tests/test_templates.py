"""Tests for template discovery, zero-code custom templates, and lossless template switching."""

from __future__ import annotations

from pathlib import Path

import pytest

from mdcv2pdf.config import resolve_config
from mdcv2pdf.parser import parse_text
from mdcv2pdf.renderer import render_html
from mdcv2pdf.templates import discover_templates, get_template
from mdcv2pdf.validator import validate_document


class TestTemplateDiscovery:
    def test_discovers_all_five_builtin_templates(self) -> None:
        discovered = discover_templates()
        expected = {"classic", "modern", "compact", "letter", "srinath"}
        assert expected.issubset(set(discovered.keys()))
        for name in expected:
            info = discovered[name]
            assert info.template_file.is_file()
            assert info.defaults_file is not None and info.defaults_file.is_file()

    def test_zero_code_custom_template_via_templates_dir(self, tmp_path: Path, sample_cv_md: str) -> None:
        custom_root = tmp_path / "custom_templates"
        brand_new = custom_root / "minimal_custom"
        brand_new.mkdir(parents=True)
        (brand_new / "template.html").write_text(
            "<!DOCTYPE html><html><head><style>@page{size:{{css_page_size}};}</style></head>"
            "<body><h1>{{ document.name }}</h1>"
            "{% for s in document.sections %}<h2>{{ s.title }}</h2>{% endfor %}"
            "<p data-custom='yes'>{{ config.accent_color }}</p></body></html>\n",
            encoding="utf-8",
        )
        # Deliberately omit defaults.yaml to confirm it is optional
        discovered = discover_templates(templates_dir=custom_root)
        assert "minimal_custom" in discovered
        assert discovered["minimal_custom"].defaults == {}
        # Built-in templates remain available too
        assert "classic" in discovered

        doc = parse_text(sample_cv_md)
        cfg, tpl = resolve_config(
            document=doc,
            cli_overrides={"template": "minimal_custom", "accent_color": "#336699"},
            templates_dir=custom_root,
        )
        validated = validate_document(doc, cfg)
        rendered = render_html(validated, cfg, tpl)
        assert "<h1>Alex Morgan</h1>" in rendered
        assert "data-custom='yes'>#336699</p>" in rendered

    def test_custom_templates_dir_can_override_builtin_name(self, tmp_path: Path) -> None:
        override_root = tmp_path / "override_templates"
        (override_root / "classic").mkdir(parents=True)
        (override_root / "classic" / "template.html").write_text(
            "<!DOCTYPE html><html><body><div>OVERRIDE {{ document.name }}</div></body></html>\n",
            encoding="utf-8",
        )
        tpl = get_template("classic", templates_dir=override_root)
        assert tpl.source_dir == override_root


class TestLosslessTemplateSwitching:
    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact", "srinath"])
    def test_switching_cv_templates_preserves_100_percent_of_fields(self, template_name: str) -> None:
        md = (
            "# Jordan Rivera\n"
            "Principal Platform Architect\n"
            "\n"
            "jordan@example.org | +44 20 7946 0000 | London\n"
            "https://example.org/jordan\n"
            "\n"
            "## Executive Profile\n"
            "Seasoned platform builder focused on deterministic infrastructure.\n"
            "\n"
            "## Career History\n"
            "### Principal Architect | Example Cloud | 2023 to Present | London\n"
            "- Owned global deployment orchestration.\n"
            "- Mentored senior reliability engineers.\n"
            "\n"
            "**Example Systems — Staff Engineer** — 2020 to 2023 | Zurich\n"
            "- Designed zero-downtime migration tooling.\n"
            "\n"
            "### Open Tooling Maintainer | 2019\n"
            "- Published schema validation library.\n"
            "\n"
            "## Qualifications\n"
            "### MSc Computer Science | Example University | 2018\n"
        )
        doc = parse_text(md, source_name="switch.md")
        cfg, tpl = resolve_config(document=doc, cli_overrides={"template": template_name})
        validated = validate_document(doc, cfg)
        rendered = render_html(validated, cfg, tpl)

        expected_fragments = [
            "Jordan Rivera",
            "Principal Platform Architect",
            "jordan@example.org | +44 20 7946 0000 | London",
            "https://example.org/jordan",
            "Executive Profile",
            "Seasoned platform builder focused on deterministic infrastructure.",
            "Career History",
            "Principal Architect",
            "Example Cloud",
            "2023 to Present",
            "London",
            "Owned global deployment orchestration.",
            "Mentored senior reliability engineers.",
            "Example Systems",
            "Staff Engineer",
            "2020 to 2023",
            "Zurich",
            "Designed zero-downtime migration tooling.",
            "Open Tooling Maintainer",
            "2019",
            "Published schema validation library.",
            "Qualifications",
            "MSc Computer Science",
            "Example University",
            "2018",
        ]
        for frag in expected_fragments:
            assert frag in rendered, f"Template '{template_name}' dropped content fragment: {frag!r}"
