"""Tests for HTML rendering determinism, CSS invariants, print furniture, cover letters, and filtering."""

from __future__ import annotations

import html as html_lib
from pathlib import Path

import pytest

from mdcv2pdf.config import resolve_config
from mdcv2pdf.parser import parse_text
from mdcv2pdf.renderer import escape_css_string, render_html
from mdcv2pdf.validator import validate_document
from conftest import extract_body_html, extract_style_css, strip_html_tags


def _render(
    md_text: str,
    *,
    cli_overrides: dict | None = None,
    config_data: dict | None = None,
) -> str:
    doc = parse_text(md_text, source_name="doc.md")
    cfg, tpl = resolve_config(
        document=doc,
        config_data=config_data,
        cli_overrides=cli_overrides,
    )
    validated = validate_document(doc, cfg)
    return render_html(validated, cfg, tpl)


class TestDeterminismAndCssInvariants:
    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact", "srinath"])
    def test_byte_identical_html_determinism_cv(self, sample_cv_md: str, template_name: str) -> None:
        out1 = _render(sample_cv_md, cli_overrides={"template": template_name}).encode("utf-8")
        out2 = _render(sample_cv_md, cli_overrides={"template": template_name}).encode("utf-8")
        assert out1 == out2

    def test_byte_identical_html_determinism_letter(self, sample_letter_md: str) -> None:
        out1 = _render(sample_letter_md, cli_overrides={"template": "letter"}).encode("utf-8")
        out2 = _render(sample_letter_md, cli_overrides={"template": "letter"}).encode("utf-8")
        assert out1 == out2

    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact", "letter", "srinath"])
    def test_hyphens_none_in_all_templates(
        self, sample_cv_md: str, sample_letter_md: str, template_name: str
    ) -> None:
        md = sample_letter_md if template_name == "letter" else sample_cv_md
        rendered = _render(md, cli_overrides={"template": template_name})
        css = extract_style_css(rendered)
        assert "hyphens: none;" in css
        assert "-webkit-hyphens: none;" in css
        assert "-moz-hyphens: none;" in css

    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact", "letter", "srinath"])
    def test_zero_template_injected_dashes_or_pipes_in_body(self, template_name: str) -> None:
        """Author content containing ZERO dashes or pipes must render ZERO dashes or pipes in `<body>` text."""
        if template_name == "letter":
            md = (
                "# Alex Morgan\n"
                "Data Engineer\n"
                "\n"
                "alex@example.com Singapore\n"
                "\n"
                "## Metadata\n"
                "Date: 13 December 2026\n"
                "Recipient: Hiring Manager\n"
                "Organisation: Example Bank\n"
                "Address: 1 Example Way Singapore\n"
                "Subject: Application for Data Engineer\n"
                "Reference: REQ402\n"
                "\n"
                "## Salutation\n"
                "Dear Hiring Manager,\n"
                "\n"
                "## Body\n"
                "I am applying for the Data Engineer role.\n"
                "\n"
                "## Closing\n"
                "Yours faithfully,\n"
                "Alex Morgan\n"
            )
        else:
            md = (
                "# Alex Morgan\n"
                "Data Engineer\n"
                "\n"
                "alex@example.com Singapore\n"
                "\n"
                "## Experience\n"
                "### Lead Engineer | Example Bank | 2025 to Present | Singapore\n"
                "- Built governed tables.\n"
                "\n"
                "### Analyst | Example Corp | 2021 to 2025\n"
                "- Maintained daily checks.\n"
                "\n"
                "## Projects\n"
                "### Open Validator | 2024\n"
                "- Checked schemas.\n"
            )

        rendered = _render(md, cli_overrides={"template": template_name})
        body_text = strip_html_tags(extract_body_html(rendered))

        for forbidden in ("—", "–", "-", "|", "\u00ad"):
            assert forbidden not in body_text, (
                f"Template '{template_name}' injected forbidden character {forbidden!r} into <body> text"
            )


class TestPrintFurnitureAtPageOnly:
    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact", "letter", "srinath"])
    def test_footer_modes_and_header_exclusively_in_style(
        self, sample_cv_md: str, sample_letter_md: str, template_name: str
    ) -> None:
        md = sample_letter_md if template_name == "letter" else sample_cv_md

        # 1. Default footer: name-and-page-numbers, header: none
        html_default = _render(md, cli_overrides={"template": template_name})
        css_default = extract_style_css(html_default)
        body_default = extract_body_html(html_default)
        assert "@bottom-center" in css_default
        assert '"Alex Morgan — page " counter(page) " of " counter(pages)' in css_default
        assert "@top-center" not in css_default
        assert "counter(page)" not in body_default
        assert "— page " not in body_default

        # 2. footer: page-numbers + custom header
        html_custom = _render(
            md,
            cli_overrides={
                "template": template_name,
                "footer": "page-numbers",
                "header": "Confidential Running Header",
            },
        )
        css_custom = extract_style_css(html_custom)
        body_custom = extract_body_html(html_custom)
        assert "@bottom-center" in css_custom
        assert '"page " counter(page) " of " counter(pages)' in css_custom
        assert "@top-center" in css_custom
        assert '"Confidential Running Header"' in css_custom
        assert "Confidential Running Header" not in body_custom

        # 3. footer: none + header: none
        html_none = _render(
            md,
            cli_overrides={"template": template_name, "footer": "none", "header": "none"},
        )
        css_none = extract_style_css(html_none)
        assert "@bottom-center" not in css_none
        assert "@top-center" not in css_none

    def test_css_escaping_in_print_furniture(self) -> None:
        escaped = escape_css_string('Alex "A" \\ </style> \x07')
        assert '\\"' in escaped
        assert "\\\\" in escaped
        assert "</style>" not in escaped
        assert "<\\/style>" in escaped

        md = '# Alex "Quote" \\ Morgan\n\n## Summary\nHello.\n'
        rendered = _render(
            md,
            cli_overrides={
                "template": "modern",
                "header": 'Header "One" \\ </style>',
                "footer": "name-and-page-numbers",
            },
        )
        css = extract_style_css(rendered)
        body = extract_body_html(rendered)
        assert 'content: "Header \\"One\\" \\\\ <\\/style>";' in css
        assert 'content: "Alex \\"Quote\\" \\\\ Morgan — page " counter(page) " of " counter(pages);' in css
        assert 'Header "One"' not in body


class TestCoverLetterAndStylingOverrides:
    def test_cover_letter_renders_merged_metadata_and_closing_line_breaks(self) -> None:
        md = (
            "---\n"
            "date: 10 December 2026\n"
            "recipient: Default Recipient\n"
            "organisation: Example Bank\n"
            "address: 10 Marina Way\n"
            "subject: Principal Data Role\n"
            "---\n"
            "# Alex Morgan\n"
            "Data Engineer\n"
            "\n"
            "alex@example.com | Singapore\n"
            "\n"
            "## Metadata\n"
            "Recipient: VP of Data Platform\n"
            "Job Code: ENG-2026\n"
            "\n"
            "## Salutation\n"
            "Dear VP of Data Platform,\n"
            "\n"
            "## Body\n"
            "First paragraph with **bold** and `SQL`.\n"
            "\n"
            "Second paragraph.\n"
            "\n"
            "## Closing\n"
            "Yours sincerely,\n"
            "Alex Morgan\n"
            "Data Engineer\n"
        )
        rendered = _render(md, cli_overrides={"template": "letter"})
        body = extract_body_html(rendered)

        assert "10 December 2026" in body
        assert "VP of Data Platform" in body
        assert "Default Recipient" not in body
        assert "Example Bank" in body
        assert "10 Marina Way" in body
        assert "Principal Data Role" in body
        assert "Job Code" in body
        assert "ENG-2026" in body
        assert "Dear VP of Data Platform," in body
        assert "<strong>bold</strong>" in body
        assert "<code>SQL</code>" in body
        assert "Yours sincerely,<br>Alex Morgan<br>Data Engineer" in body

    def test_closing_line_breaks_preserved_in_srinath_template(self, sample_letter_md: str) -> None:
        rendered = _render(sample_letter_md, cli_overrides={"template": "srinath"})
        body = extract_body_html(rendered)
        assert "Yours faithfully,<br>Alex Morgan" in body

    def test_srinath_header_order_matches_starter_layout(self, sample_cv_md: str) -> None:
        rendered = _render(sample_cv_md, cli_overrides={"template": "srinath"})
        body = extract_body_html(rendered)
        css = extract_style_css(rendered)
        idx_name = body.index("<h1>Alex Morgan</h1>")
        idx_contact = body.index("alex@example.com | +65 9000 0000 | Singapore")
        idx_headline = body.index('<p class="headline">Data Engineer</p>')
        assert idx_name < idx_contact < idx_headline
        assert "font-style: italic;" in css
        assert "margin: 12.7mm 12.7mm 12.7mm 12.7mm;" in css
        assert "line-height: 1.25;" in css
        assert "border-bottom: 1px solid #444444;" in css

    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact", "srinath"])
    def test_styling_overrides_update_css_without_template_edits(
        self, sample_cv_md: str, template_name: str, dummy_ttf_file: Path
    ) -> None:
        rendered = _render(
            sample_cv_md,
            cli_overrides={
                "template": template_name,
                "page_size": "210mm x 297mm",
                "margins": "9mm",
                "font": str(dummy_ttf_file),
                "font_size": "11.5pt",
                "line_height": 1.48,
                "spacing": "relaxed",
                "accent_color": "#0b5345",
            },
        )
        css = extract_style_css(rendered)
        assert "size: 210mm 297mm;" in css
        assert "margin: 9mm 9mm 9mm 9mm;" in css
        assert "@font-face" in css
        assert "mdcv2pdf-custom-font" in css
        assert "font-size: 11.5pt;" in css
        assert "line-height: 1.48;" in css
        assert "#0b5345" in css
        assert "16pt" in css  # relaxed section_gap

    def test_section_filtering_leaves_zero_orphan_headings(self, sample_cv_md: str) -> None:
        rendered = _render(
            sample_cv_md,
            cli_overrides={
                "template": "modern",
                "include_sections": ["experience", "education"],
                "exclude_sections": ["education"],
            },
        )
        body = extract_body_html(rendered)
        assert body.count("<section ") == 1
        assert "Experience" in body
        assert "Summary" not in body
        assert "Projects" not in body
        assert "Education" not in body

    def test_section_order_controls_rendered_dom_order(self, sample_cv_md: str) -> None:
        rendered = _render(
            sample_cv_md,
            cli_overrides={
                "template": "classic",
                "section_order": ["Education", "Projects", "Summary"],
            },
        )
        body = extract_body_html(rendered)
        idx_edu = body.index("Education")
        idx_proj = body.index("Projects")
        idx_sum = body.index("Summary")
        idx_exp = body.index("Experience")
        assert idx_edu < idx_proj < idx_sum < idx_exp

    def test_exact_text_fidelity_and_html_escaping_in_rendered_html(self) -> None:
        md = (
            "# Alex & Morgan\n"
            "R&D <Lead>\n"
            "\n"
            "## Notes\n"
            "- Keep -- and --- and 'single' and \"double\" and ... and `*code*` with A & B < C > D.\n"
        )
        rendered = _render(md, cli_overrides={"template": "modern"})
        body = extract_body_html(rendered)
        assert "Alex &amp; Morgan" in body
        assert "R&amp;D &lt;Lead&gt;" in body
        assert "<code>*code*</code>" in body
        assert "A &amp; B &lt; C &gt; D" in body

        visible = strip_html_tags(body)
        assert "Keep -- and --- and 'single' and \"double\" and ... and *code* with A & B < C > D." in visible
        for forbidden in ("\u2013", "\u2014", "\u2018", "\u2019", "\u201c", "\u201d", "\u2026", "\u00ad"):
            assert forbidden not in html_lib.unescape(body)
