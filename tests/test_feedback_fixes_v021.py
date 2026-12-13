"""Comprehensive tests for MVP 2.1 (v0.2.1) feedback fixes:

- Fix 1: Entry-boundary page breaks, orphan heading prevention, oversized-entry handling,
         clean intermediate HTML, and byte-identical PDF determinism.
- Fix 2: Inline Markdown rendering & strict validation in header headline and contact lines.
- Fix 3: Single-line entry heading + dates geometry across all CV templates with zero
         template-injected punctuation.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pymupdf
import pytest

from conftest import extract_body_html, extract_style_css, run_cli_subprocess, strip_html_tags
from mdcv2pdf.config import resolve_config
from mdcv2pdf.errors import ValidationError
from mdcv2pdf.models import BulletList, Entry, EntryGroup, Header, Paragraph
from mdcv2pdf.parser import parse_text
from mdcv2pdf.pdf_renderer import render_pdf
from mdcv2pdf.pipeline import render_document_pdf
from mdcv2pdf.renderer import render_html
from mdcv2pdf.validator import validate_document

CV_TEMPLATES = ("srinath", "classic", "compact", "modern")
ALL_TEMPLATES = ("srinath", "classic", "compact", "modern", "letter")


def _render_all(
    md_text: str,
    *,
    template: str,
    extra_overrides: dict | None = None,
) -> tuple[str, bytes, int]:
    overrides = {"template": template, "footer": "none", "header": "none"}
    if extra_overrides:
        overrides.update(extra_overrides)
    doc = parse_text(md_text, source_name="test-doc.md")
    cfg, tpl = resolve_config(document=doc, cli_overrides=overrides)
    validated = validate_document(doc, cfg)
    html = render_html(validated, cfg, tpl)
    pdf_out = render_pdf(html, validated, cfg, tpl.name)
    return html, pdf_out.pdf_bytes, pdf_out.page_count


def _extract_pages_text(pdf_bytes: bytes) -> list[str]:
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        return [unicodedata.normalize("NFKC", page.get_text("text")) for page in doc]


def _pages_containing(pages: list[str], needle: str) -> list[int]:
    return [idx + 1 for idx, text in enumerate(pages) if needle in text]


def _make_straddling_multipage_cv() -> tuple[str, list[dict]]:
    """Build a generic multi-page CV whose Experience, Projects, and Education entries
    span multiple page boundaries."""
    lines: list[str] = [
        "# Alex Morgan",
        "Principal Data Engineering Lead",
        "",
        "alex@example.com | +65 9000 0000 | Singapore",
        "",
        "## Summary",
        "Hands-on technical leader building governed analytical platforms, deterministic data pipelines, "
        "and resilient reporting architectures across regulated financial and enterprise environments.",
        "",
        "## Experience",
    ]

    entries_meta: list[dict] = []

    # 8 Experience entries (mix of Form 1 and Form 2) with 4 multi-line bullets each
    for idx in range(1, 9):
        heading_tag = f"EXP_ROLE_{idx:02d}"
        org_tag = f"Example Bank Division {idx:02d}"
        if idx % 2 == 1:
            lines.append(
                f"**{org_tag} — {heading_tag} Lead** — Jan {2017 + idx} – Dec {2018 + idx}"
            )
        else:
            lines.append(
                f"### {heading_tag} Architect | {org_tag} | {2017 + idx} to {2018 + idx} | Singapore"
            )
        bullet_tags: list[str] = []
        for b_idx in range(1, 5):
            start_tok = f"EXP{idx:02d}B{b_idx:02d}START"
            end_tok = f"EXP{idx:02d}B{b_idx:02d}END"
            bullet_tags.append(start_tok)
            bullet_tags.append(end_tok)
            lines.append(
                f"- {start_tok} Designed and operated deterministic ingestion workflows for regulated "
                f"analytical zone {idx}.{b_idx} with automated schema contract validation, lineage capture, "
                f"and reproducible release governance {end_tok}."
            )
        lines.append("")
        entries_meta.append(
            {
                "section": "Experience",
                "heading": heading_tag,
                "tokens": bullet_tags,
                "first_token": f"EXP{idx:02d}B01START",
            }
        )

    lines.append("## Projects")
    for idx in range(1, 5):
        heading_tag = f"PROJ_ITEM_{idx:02d}"
        lines.append(f"### {heading_tag} Platform | Example Open Lab | 202{idx}")
        bullet_tags = []
        for b_idx in range(1, 4):
            start_tok = f"PRJ{idx:02d}B{b_idx:02d}START"
            end_tok = f"PRJ{idx:02d}B{b_idx:02d}END"
            bullet_tags.append(start_tok)
            bullet_tags.append(end_tok)
            lines.append(
                f"- {start_tok} Implemented offline verification tooling for tabular contract {idx}.{b_idx} "
                f"covering schema evolution checks, metric reconciliation, and deterministic output audits {end_tok}."
            )
        lines.append("")
        entries_meta.append(
            {
                "section": "Projects",
                "heading": heading_tag,
                "tokens": bullet_tags,
                "first_token": f"PRJ{idx:02d}B01START",
            }
        )

    lines.append("## Education")
    for idx in range(1, 4):
        heading_tag = f"EDU_DEGREE_{idx:02d}"
        lines.append(f"### {heading_tag} in Computer Science | Example University {idx:02d} | 201{4 + idx}")
        bullet_tags = []
        for b_idx in range(1, 4):
            start_tok = f"EDU{idx:02d}B{b_idx:02d}START"
            end_tok = f"EDU{idx:02d}B{b_idx:02d}END"
            bullet_tags.append(start_tok)
            bullet_tags.append(end_tok)
            lines.append(
                f"- {start_tok} Completed graduate coursework and research thesis module {idx}.{b_idx} "
                f"focused on distributed storage engines, query optimisation, and formal verification {end_tok}."
            )
        lines.append("")
        entries_meta.append(
            {
                "section": "Education",
                "heading": heading_tag,
                "tokens": bullet_tags,
                "first_token": f"EDU{idx:02d}B01START",
            }
        )

    return "\n".join(lines), entries_meta


def _make_oversized_entry_cv(bullet_count: int = 34) -> tuple[str, list[tuple[str, str]]]:
    """Build a generic CV containing a single entry genuinely longer than one full A4 page."""
    lines: list[str] = [
        "# Jordan Rivera",
        "Distinguished Systems Architect",
        "",
        "jordan@example.org | Remote",
        "",
        "## Experience",
        "### OVERSIZED_PRINCIPAL_ROLE | Example Global Systems | 2020 to Present | Remote",
    ]
    bullet_pairs: list[tuple[str, str]] = []
    for idx in range(1, bullet_count + 1):
        start_tok = f"OVB{idx:02d}START"
        end_tok = f"OVB{idx:02d}END"
        bullet_pairs.append((start_tok, end_tok))
        lines.append(
            f"- {start_tok} Architected multi-region deterministic analytical control plane milestone {idx:02d} "
            "delivering automated contract validation, zero-downtime schema migration, full lineage telemetry, "
            f"and repeatable offline audit snapshots across business domains {end_tok}."
        )
    lines.append("")
    lines.append("## Education")
    lines.append("### MSc Distributed Systems | Example Institute | 2019")
    lines.append("- EDU_AFTER_OVERSIZED_BULLET Thesis on deterministic query execution.")
    return "\n".join(lines), bullet_pairs


# =============================================================================
# FIX 1: ENTRY-BOUNDARY PAGE BREAKS
# =============================================================================


class TestFix1EntryBoundaryPagination:
    def test_section_grouped_blocks_groups_entries_and_preserves_preamble(self) -> None:
        md = (
            "# Alex Morgan\n"
            "\n"
            "## Experience\n"
            "Introductory overview paragraph.\n"
            "\n"
            "### Role One | Example Bank | 2023 to Present\n"
            "Role context summary.\n"
            "- Bullet A.\n"
            "- Bullet B.\n"
            "\n"
            "### Role Two | Example Corp | 2020 to 2023\n"
            "\n"
            "### Role Three | Example Labs | 2018 to 2020\n"
            "- Bullet C.\n"
        )
        doc = parse_text(md)
        exp = doc.get_section("Experience")
        assert exp is not None
        grouped = exp.grouped_blocks
        assert len(grouped) == 4
        assert isinstance(grouped[0], Paragraph)
        assert isinstance(grouped[1], EntryGroup)
        assert grouped[1].entry.title == "Role One"
        assert len(grouped[1].children) == 2
        assert isinstance(grouped[1].children[0], Paragraph)
        assert isinstance(grouped[1].children[1], BulletList)
        assert isinstance(grouped[2], EntryGroup)
        assert grouped[2].entry.title == "Role Two"
        assert grouped[2].children == ()
        assert isinstance(grouped[3], EntryGroup)
        assert grouped[3].entry.title == "Role Three"
        assert len(grouped[3].children) == 1

    @pytest.mark.parametrize("template_name", CV_TEMPLATES)
    def test_no_entry_split_and_no_orphan_h2_or_entry_heading_across_pages(
        self, template_name: str
    ) -> None:
        md, entries_meta = _make_straddling_multipage_cv()
        html, pdf_bytes, page_count = _render_all(md, template=template_name)

        assert page_count >= 2, f"Expected multi-page CV for template '{template_name}', got {page_count}"
        pages = _extract_pages_text(pdf_bytes)
        assert len(pages) == page_count

        # 1. Every entry (Experience, Projects, Education) that fits on one page stays 100% intact
        for entry in entries_meta:
            heading_pages = _pages_containing(pages, entry["heading"])
            assert len(heading_pages) == 1, (
                f"[{template_name}] Entry heading {entry['heading']!r} expected on 1 page, found on {heading_pages}"
            )
            entry_page = heading_pages[0]

            # Entry heading shares page with its first bullet
            first_pages = _pages_containing(pages, entry["first_token"])
            assert first_pages == [entry_page], (
                f"[{template_name}] Entry heading {entry['heading']!r} (page {entry_page}) "
                f"separated from first bullet {entry['first_token']!r} (pages {first_pages})"
            )

            # ALL bullets of this entry stay on the exact same page as its heading
            for tok in entry["tokens"]:
                tok_pages = _pages_containing(pages, tok)
                assert tok_pages == [entry_page], (
                    f"[{template_name}] Entry {entry['heading']!r} ({entry['section']}) split across pages: "
                    f"heading on page {entry_page}, token {tok!r} on {tok_pages}"
                )

        # 2. Zero orphaned <h2> section headings: every <h2> shares its page with its first entry/content
        section_first_items = [
            ("Summary", "Hands-on technical leader"),
            ("Experience", "EXP_ROLE_01"),
            ("Projects", "PROJ_ITEM_01"),
            ("Education", "EDU_DEGREE_01"),
        ]
        for sec_title, first_child_marker in section_first_items:
            # Match section title case-insensitively because classic/modern/compact uppercase <h2>
            h2_pages = [
                idx + 1
                for idx, page_text in enumerate(pages)
                if re.search(rf"(?im)^\s*{re.escape(sec_title)}\s*$", page_text)
            ]
            assert len(h2_pages) == 1, (
                f"[{template_name}] Section heading {sec_title!r} not uniquely located: {h2_pages}"
            )
            child_pages = _pages_containing(pages, first_child_marker)
            assert child_pages == h2_pages, (
                f"[{template_name}] Orphaned <h2> {sec_title!r} on page {h2_pages} "
                f"while first child {first_child_marker!r} is on page {child_pages}"
            )

        # 3. Verify intermediate HTML has .entry-group & CSS paged-media rules, ZERO internal IDs
        assert '<div class="entry-group">' in html
        css = extract_style_css(html)
        assert "break-inside: avoid;" in css
        assert "break-after: avoid;" in css
        assert "mdcv-pg-" not in html
        assert "__end" not in html

    @pytest.mark.parametrize("template_name", CV_TEMPLATES)
    def test_orphan_h2_stress_sweep_for_entry_and_bullet_sections(self, template_name: str) -> None:
        """Sweep filler counts so a following <h2> lands right at the bottom edge of page 1,
        verifying neither entry-based nor bullet-based <h2> headings are ever orphaned."""
        saw_multipage = False
        sweep_range = range(28, 42, 2) if template_name == "compact" else range(14, 26, 2)
        for filler_count in sweep_range:
            lines = [
                "# Alex Morgan",
                "Data Engineer",
                "",
                "alex@example.com | Singapore",
                "",
                "## Background",
            ]
            for i in range(1, filler_count + 1):
                lines.append(
                    f"- FILLER_{i:02d} Delivered automated pipeline checks and governance telemetry "
                    "across enterprise storage zones with strict schema validation."
                )
            lines.extend(
                [
                    "",
                    "## Certifications",
                    "- CERT_FIRST_ITEM Certified Cloud Data Architect, Example Institute.",
                    "- CERT_SECOND_ITEM Certified Distributed Systems Specialist.",
                    "",
                    "## Projects",
                    "### SWEEP_PROJ_HEADING | Example Lab | 2025",
                    "- SWEEP_PROJ_BULLET_1 Built offline compliance verification tool.",
                    "- SWEEP_PROJ_BULLET_2 Published deterministic test harness.",
                ]
            )
            _, pdf_bytes, page_count = _render_all("\n".join(lines), template=template_name)
            pages = _extract_pages_text(pdf_bytes)
            if page_count >= 2:
                saw_multipage = True

            # Check Certifications <h2> shares page with CERT_FIRST_ITEM
            cert_h2_pages = [
                idx + 1
                for idx, txt in enumerate(pages)
                if re.search(r"(?im)^\s*Certifications\s*$", txt)
            ]
            cert_item_pages = _pages_containing(pages, "CERT_FIRST_ITEM")
            assert cert_h2_pages == cert_item_pages, (
                f"[{template_name} filler={filler_count}] Orphaned Certifications <h2> on "
                f"{cert_h2_pages} vs first bullet on {cert_item_pages}"
            )

            # Check Projects <h2> shares page with SWEEP_PROJ_HEADING and all its bullets
            proj_h2_pages = [
                idx + 1
                for idx, txt in enumerate(pages)
                if re.search(r"(?im)^\s*Projects\s*$", txt)
            ]
            proj_head_pages = _pages_containing(pages, "SWEEP_PROJ_HEADING")
            proj_b1_pages = _pages_containing(pages, "SWEEP_PROJ_BULLET_1")
            proj_b2_pages = _pages_containing(pages, "SWEEP_PROJ_BULLET_2")
            assert proj_h2_pages == proj_head_pages == proj_b1_pages == proj_b2_pages

        assert saw_multipage, f"Stress sweep did not trigger >=2 pages for '{template_name}'"

    @pytest.mark.parametrize("template_name", CV_TEMPLATES)
    def test_oversized_single_entry_renders_completely_breaks_between_bullets_and_no_heading_repeat(
        self, template_name: str
    ) -> None:
        md, bullet_pairs = _make_oversized_entry_cv(bullet_count=34)
        _, pdf_bytes, page_count = _render_all(md, template=template_name)
        pages = _extract_pages_text(pdf_bytes)

        assert page_count >= 2, (
            f"[{template_name}] Oversized entry must span >=2 pages, got {page_count}"
        )

        # 1. Entry heading appears ONCE (never repeated on continuation page)
        full_text = "\n".join(pages)
        assert full_text.count("OVERSIZED_PRINCIPAL_ROLE") == 1, (
            f"[{template_name}] Oversized entry heading repeated or missing: "
            f"count={full_text.count('OVERSIZED_PRINCIPAL_ROLE')}"
        )
        heading_pages = _pages_containing(pages, "OVERSIZED_PRINCIPAL_ROLE")
        assert len(heading_pages) == 1

        # 2. Entry heading shares page with its first bullet
        first_bullet_pages = _pages_containing(pages, bullet_pairs[0][0])
        assert first_bullet_pages == heading_pages

        # 3. ZERO truncation & ZERO mid-bullet splits across all bullets
        observed_bullet_pages: set[int] = set()
        for start_tok, end_tok in bullet_pairs:
            start_pages = _pages_containing(pages, start_tok)
            end_pages = _pages_containing(pages, end_tok)
            assert len(start_pages) == 1, f"[{template_name}] Missing or duplicated {start_tok}"
            assert len(end_pages) == 1, f"[{template_name}] Missing or duplicated {end_tok}"
            assert start_pages == end_pages, (
                f"[{template_name}] Single bullet split across pages: "
                f"{start_tok} on {start_pages}, {end_tok} on {end_pages}"
            )
            observed_bullet_pages.add(start_pages[0])

        # Confirm the oversized entry genuinely flowed across >= 2 pages
        assert len(observed_bullet_pages) >= 2, (
            f"[{template_name}] Oversized entry bullets only occupied pages {observed_bullet_pages}"
        )

        # Confirm trailing Education entry after oversized entry also rendered completely & intact
        assert _pages_containing(pages, "MSc Distributed Systems") == _pages_containing(
            pages, "EDU_AFTER_OVERSIZED_BULLET"
        )

    @pytest.mark.parametrize("template_name", CV_TEMPLATES)
    def test_disk_intermediate_html_has_entry_group_and_zero_pagination_ids(
        self, tmp_path: Path, template_name: str
    ) -> None:
        md, _ = _make_straddling_multipage_cv()
        md_file = tmp_path / f"cv_{template_name}.md"
        md_file.write_text(md, encoding="utf-8")
        out_pdf = tmp_path / f"cv_{template_name}.pdf"

        res = render_document_pdf(
            md_file,
            cli_overrides={"template": template_name},
            out_path=out_pdf,
            write=True,
        )
        assert res.html_output_path is not None and res.html_output_path.is_file()
        assert res.pdf_output_path is not None and res.pdf_output_path.is_file()
        disk_html = res.html_output_path.read_text(encoding="utf-8")

        assert '<div class="entry-group">' in disk_html
        assert "break-inside: avoid;" in disk_html
        assert "break-after: avoid;" in disk_html
        assert "mdcv-pg-" not in disk_html
        assert "__end" not in disk_html
        assert "page-break-before: always" not in disk_html

    @pytest.mark.parametrize("template_name", CV_TEMPLATES)
    def test_byte_identical_pdf_determinism_with_pagination_enforcement(
        self, template_name: str
    ) -> None:
        md_multi, _ = _make_straddling_multipage_cv()
        _, bytes_a, pages_a = _render_all(md_multi, template=template_name)
        _, bytes_b, pages_b = _render_all(md_multi, template=template_name)
        assert pages_a == pages_b >= 2
        assert bytes_a == bytes_b, (
            f"Non-deterministic PDF bytes with pagination enabled for '{template_name}'"
        )

        md_over, _ = _make_oversized_entry_cv(bullet_count=34)
        _, over_a, over_pages_a = _render_all(md_over, template=template_name)
        _, over_b, over_pages_b = _render_all(md_over, template=template_name)
        assert over_pages_a == over_pages_b >= 2
        assert over_a == over_b, (
            f"Non-deterministic PDF bytes on oversized entry for '{template_name}'"
        )


# =============================================================================
# FIX 2: HEADLINE & CONTACT INLINE MARKDOWN RENDERING
# =============================================================================


class TestFix2HeadlineAndContactInlineMarkdown:
    @pytest.mark.parametrize("template_name", ALL_TEMPLATES)
    def test_inline_markdown_in_headline_and_contact_across_all_templates(
        self, template_name: str
    ) -> None:
        if template_name == "letter":
            body_sections = (
                "## Metadata\n"
                "Date: 13 December 2026\n"
                "Recipient: Hiring Manager\n"
                "Organisation: Example Bank\n"
                "Subject: Application for Data Engineer\n"
                "\n"
                "## Salutation\n"
                "Dear Hiring Manager,\n"
                "\n"
                "## Body\n"
                "Interested in the platform role.\n"
                "\n"
                "## Closing\n"
                "Yours faithfully,\n"
                "Alex Morgan\n"
            )
        else:
            body_sections = (
                "## Experience\n"
                "### Data Engineer | Example Bank | 2023 to Present\n"
                "- Built reliable analytical pipelines.\n"
            )

        md = (
            "# Alex Morgan\n"
            "*Italic headline text* with **Bold Lead** and `PySpark` and [Portfolio](https://example.com/work)\n"
            "\n"
            "*Singapore* | **Available** | `UTC+8` | [alex@example.com](mailto:alex@example.com) | [Site](https://example.com)\n"
            "\n"
            f"{body_sections}"
        )

        html, pdf_bytes, _ = _render_all(md, template=template_name)
        body_html = extract_body_html(html)
        visible_html_text = strip_html_tags(body_html)
        pdf_text = "\n".join(_extract_pages_text(pdf_bytes))

        # Expected rendered inline HTML tags in header
        assert "<em>Italic headline text</em>" in body_html
        assert "<strong>Bold Lead</strong>" in body_html
        assert "<code>PySpark</code>" in body_html
        assert '<a href="https://example.com/work">Portfolio</a>' in body_html

        assert "<em>Singapore</em>" in body_html
        assert "<strong>Available</strong>" in body_html
        assert "<code>UTC+8</code>" in body_html
        assert '<a href="mailto:alex@example.com">alex@example.com</a>' in body_html
        assert '<a href="https://example.com">Site</a>' in body_html

        # ZERO literal '*' asterisks in visible HTML text OR extracted PDF text
        assert "*" not in visible_html_text, (
            f"[{template_name}] Literal '*' leaked into visible HTML text: {visible_html_text!r}"
        )
        assert "*" not in pdf_text, (
            f"[{template_name}] Literal '*' leaked into PDF text: {pdf_text!r}"
        )

        # Clean rendered text present in PDF
        for expected in ("Italic headline text", "Bold Lead", "PySpark", "Portfolio", "Singapore", "Available", "UTC+8"):
            assert expected in pdf_text

    def test_srinath_italic_headline_renders_without_nested_em_and_zero_asterisks(self) -> None:
        md = (
            "# Alex Morgan\n"
            "*Data Engineering Lead with 15 years in regulated banking platforms*\n"
            "\n"
            "alex@example.com | +65 9000 0000 | Singapore\n"
            "\n"
            "## Summary\n"
            "Building reliable data platforms.\n"
        )
        html, pdf_bytes, _ = _render_all(md, template="srinath")
        body_html = extract_body_html(html)
        visible_text = strip_html_tags(body_html)
        pdf_text = "\n".join(_extract_pages_text(pdf_bytes))

        assert (
            '<p class="headline"><em>Data Engineering Lead with 15 years in regulated banking platforms</em></p>'
            in body_html
        )
        assert "<em><em>" not in body_html
        assert "</em></em>" not in body_html
        assert "*" not in visible_text
        assert "*" not in pdf_text
        assert "Data Engineering Lead with 15 years in regulated banking platforms" in pdf_text

    @pytest.mark.parametrize(
        ("md_content", "expected_line", "expected_error_substr"),
        [
            # Unclosed italic in immediate headline (line 2)
            (
                "# Alex Morgan\n*unclosed headline\nalex@example.com | Singapore\n\n## Summary\nHi.\n",
                2,
                "unclosed",
            ),
            # Unclosed bold in blank-separated headline (line 3)
            (
                "# Alex Morgan\n\n**unclosed bold headline\n\nalex@example.com | Singapore\n\n## Summary\nHi.\n",
                3,
                "unclosed",
            ),
            # Unclosed code in contact line (line 4)
            (
                "# Alex Morgan\nData Engineer\n\nalex@example.com | `unclosed\n\n## Summary\nHi.\n",
                4,
                "unclosed",
            ),
            # Unsafe javascript: URL in headline (line 2)
            (
                "# Alex Morgan\n[bad](javascript:alert(1))\nalex@example.com | Singapore\n\n## Summary\nHi.\n",
                2,
                "unsafe or unsupported link scheme",
            ),
            # Unsafe javascript: URL in contact line (line 4)
            (
                "# Alex Morgan\nData Engineer\n\nalex@example.com | [bad](javascript:alert(1))\n\n## Summary\nHi.\n",
                4,
                "unsafe or unsupported link scheme",
            ),
            # Unsafe data: URL in second contact line (line 5)
            (
                "# Alex Morgan\nData Engineer\n\nalex@example.com | Singapore\n[click](data:text/html,xss)\n\n## Summary\nHi.\n",
                5,
                "unsafe or unsupported link scheme",
            ),
        ],
    )
    def test_malformed_headline_or_contact_fails_exit_2_with_exact_line_and_zero_files(
        self,
        tmp_path: Path,
        md_content: str,
        expected_line: int,
        expected_error_substr: str,
    ) -> None:
        # 1. Unit check via parse_text
        with pytest.raises(ValidationError) as exc_info:
            parse_text(md_content, source_name="bad_header.md")
        assert exc_info.value.exit_code == 2
        assert exc_info.value.line == expected_line
        assert expected_error_substr in exc_info.value.message.lower()

        # 2. End-to-end CLI check: exit code 2, file:line: message, zero output files written
        md_file = tmp_path / "bad_header.md"
        md_file.write_text(md_content, encoding="utf-8")
        out_pdf = tmp_path / "should_not_exist.pdf"
        res = run_cli_subprocess([str(md_file), "--out", str(out_pdf)], cwd=tmp_path)
        assert res.returncode == 2
        assert f"{md_file}:{expected_line}:" in res.stderr
        assert expected_error_substr in res.stderr.lower()
        assert not out_pdf.exists()
        assert not (tmp_path / "should_not_exist.html").exists()

    def test_header_dataclass_fallback_escapes_html_when_constructed_directly(self) -> None:
        hdr = Header(
            name="Alex Morgan",
            headline="R&D <Lead>",
            contact_lines=("alex@example.com & <Singapore>",),
        )
        assert str(hdr.headline_html) == "R&amp;D &lt;Lead&gt;"
        assert len(hdr.contact_line_htmls) == 1
        assert str(hdr.contact_line_htmls[0]) == "alex@example.com &amp; &lt;Singapore&gt;"


# =============================================================================
# FIX 3: ENTRY HEADING AND DATES ON ONE LINE
# =============================================================================


def _find_single_rect(page: pymupdf.Page, query: str) -> pymupdf.Rect:
    hits = page.search_for(query)
    assert len(hits) >= 1, f"Text {query!r} not found on PDF page"
    return hits[0]


def _union_rects(rects: list[pymupdf.Rect]) -> pymupdf.Rect:
    assert rects
    x0 = min(r.x0 for r in rects)
    y0 = min(r.y0 for r in rects)
    x1 = max(r.x1 for r in rects)
    y1 = max(r.y1 for r in rects)
    return pymupdf.Rect(x0, y0, x1, y1)


class TestFix3EntryHeadingAndDatesOneLine:
    def test_srinath_form2_bold_and_form1_pipe_entries_share_single_line(self) -> None:
        md = (
            "# Alex Morgan\n"
            "Data Engineering Lead\n"
            "\n"
            "alex@example.com | Singapore\n"
            "\n"
            "## Experience\n"
            "**Example Bank, Singapore — Data Engineering Lead (SVP)** — Apr 2025 – Present\n"
            "- Delivered governed banking data products.\n"
            "\n"
            "### Senior Platform Engineer | Example Fintech | 2022 to 2025\n"
            "- Built streaming risk pipelines.\n"
            "\n"
            "### Lead Systems Engineer | Example Systems | 2019 to 2022 | Singapore\n"
            "- Led batch data platform migration.\n"
            "\n"
            "## Projects\n"
            "### Open Schema Validator | 2024\n"
            "- Published offline validation CLI.\n"
        )

        _, pdf_bytes, page_count = _render_all(md, template="srinath")
        assert page_count == 1

        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
            page = doc[0]
            plain_lines = [
                unicodedata.normalize("NFKC", ln).strip()
                for ln in page.get_text("text").splitlines()
                if ln.strip()
            ]

            checks = [
                ("Example Bank, Singapore", "Data Engineering Lead (SVP)", "Apr 2025 – Present"),
                ("Senior Platform Engineer", "Example Fintech", "2022 to 2025"),
                ("Lead Systems Engineer", "Example Systems", "2019 to 2022"),
                ("Open Schema Validator", "Open Schema Validator", "2024"),
            ]
            for left_text, mid_text, date_text in checks:
                r_left = _find_single_rect(page, left_text)
                r_mid = _find_single_rect(page, mid_text)
                r_date = _find_single_rect(page, date_text)

                # Same single line in PDF bounding-box coordinates
                assert abs(r_left.y0 - r_date.y0) <= 2.5, (
                    f"[srinath] Heading {left_text!r} (y0={r_left.y0:.2f}) and dates {date_text!r} "
                    f"(y0={r_date.y0:.2f}) are NOT on the same line"
                )
                assert abs(r_left.y1 - r_date.y1) <= 2.5
                # Dates strictly to the right of heading with zero overlap
                assert r_date.x0 >= r_mid.x1 - 0.5, (
                    f"[srinath] Dates {date_text!r} (x0={r_date.x0:.2f}) overlap heading {mid_text!r} (x1={r_mid.x1:.2f})"
                )

                # Same single line in plain extracted text
                matching_lines = [
                    ln for ln in plain_lines if left_text in ln and date_text in ln
                ]
                assert len(matching_lines) == 1, (
                    f"[srinath] Heading {left_text!r} and dates {date_text!r} not on same plain-text line. "
                    f"Extracted lines: {plain_lines}"
                )

    def test_srinath_overlong_heading_wraps_naturally_inline_with_dates_following(self) -> None:
        md = (
            "# Alex Morgan\n"
            "Principal Architect\n"
            "\n"
            "alex@example.com | Singapore\n"
            "\n"
            "## Experience\n"
            "**Example International Financial Services Group, Asia Pacific Regional Hub — "
            "Executive Director of Enterprise Data Architecture and Governance** — Jan 2023 – Present\n"
            "- Led cross-regional modernisation programme.\n"
        )
        _, pdf_bytes, _ = _render_all(md, template="srinath")

        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
            page = doc[0]
            r_start = _find_single_rect(page, "Example International Financial Services")
            r_tail = _find_single_rect(page, "Architecture and Governance")
            r_dates = _find_single_rect(page, "Jan 2023 – Present")

            # Confirm the heading genuinely wrapped onto >= 2 lines
            assert r_tail.y0 > r_start.y0 + 5.0, "Expected over-long heading to wrap onto 2+ lines"
            # Dates follow inline on the SAME wrapped line as the heading tail (NOT a separate block below)
            assert abs(r_tail.y0 - r_dates.y0) <= 2.5, (
                f"Over-long heading tail (y0={r_tail.y0:.2f}) and dates (y0={r_dates.y0:.2f}) "
                "should share the wrapped line inline"
            )
            assert r_dates.x0 > r_tail.x1 - 0.5

    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact"])
    def test_table_templates_render_heading_and_right_aligned_dates_same_top_baseline_zero_overlap(
        self, template_name: str
    ) -> None:
        md = (
            "# Alex Morgan\n"
            "Data Engineering Lead\n"
            "\n"
            "alex@example.com | Singapore\n"
            "\n"
            "## Experience\n"
            # Short entry
            "### Analytics Engineer | Example Co | 2024 to Present\n"
            "- Short entry bullet.\n"
            "\n"
            # Medium entry (Form 2 bold)
            "**Example Bank, Singapore — Senior Data Lead (SVP)** — Apr 2025 – Present\n"
            "- Medium Form 2 entry bullet.\n"
            "\n"
            # Medium-long entry with location
            "### Principal Analytics Architect | Example Financial Holdings | 2020 to 2024 | Singapore\n"
            "- Entry with location bullet.\n"
            "\n"
            # Very long heading that wraps inside left column
            "### Global Head of Enterprise Data Platform Engineering and Regulatory Reporting Systems "
            "| Example International Banking Corporation | 2016 to 2020\n"
            "- Very long heading bullet.\n"
        )

        _, pdf_bytes, page_count = _render_all(md, template=template_name)
        assert page_count == 1

        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
            page = doc[0]
            page_w = page.rect.width

            entries = [
                ("Analytics Engineer", "Example Co", "2024 to Present"),
                ("Senior Data Lead (SVP)", "Example Bank, Singapore", "Apr 2025 – Present"),
                ("Principal Analytics Architect", "Example Financial Holdings", "2020 to 2024"),
                ("Global Head of Enterprise Data", "Example International Banking", "2016 to 2020"),
            ]
            for title_probe, org_probe, date_probe in entries:
                title_hits = page.search_for(title_probe)
                org_hits = page.search_for(org_probe)
                date_hits = page.search_for(date_probe)
                assert title_hits, f"[{template_name}] Missing title {title_probe!r}"
                assert org_hits, f"[{template_name}] Missing org {org_probe!r}"
                assert date_hits, f"[{template_name}] Missing date {date_probe!r}"

                r_title_top = title_hits[0]
                r_main_all = _union_rects(title_hits + org_hits)
                r_date = _union_rects(date_hits)

                # 1. Same top baseline y-coordinate (dates NEVER orphaned beneath the heading!)
                assert abs(r_title_top.y0 - r_date.y0) <= 3.0, (
                    f"[{template_name}] Heading {title_probe!r} top y0={r_title_top.y0:.2f} vs "
                    f"dates {date_probe!r} top y0={r_date.y0:.2f} — dates not aligned on top line"
                )
                assert r_date.y0 < r_main_all.y1, (
                    f"[{template_name}] Dates {date_probe!r} orphaned below heading {title_probe!r}"
                )

                # 2. ZERO horizontal bounding-box overlap between left column and right column
                assert r_main_all.x1 <= r_date.x0 + 0.5, (
                    f"[{template_name}] Horizontal overlap on {title_probe!r}: "
                    f"main.x1={r_main_all.x1:.2f} > date.x0={r_date.x0:.2f}"
                )

                # 3. Dates are genuinely right-aligned
                assert r_date.x1 > page_w * 0.65, (
                    f"[{template_name}] Dates {date_probe!r} not right-aligned (x1={r_date.x1:.2f}, page_w={page_w:.2f})"
                )

    @pytest.mark.parametrize("template_name", ALL_TEMPLATES)
    def test_zero_template_injected_punctuation_in_html_body_and_pdf(
        self, template_name: str
    ) -> None:
        if template_name == "letter":
            md = (
                "# Alex Morgan\n"
                "*Data Engineer*\n"
                "\n"
                "alex@example.com Singapore\n"
                "\n"
                "## Metadata\n"
                "Date: 13 December 2026\n"
                "Recipient: Hiring Manager\n"
                "Organisation: Example Bank\n"
                "Address: 1 Example Way Singapore\n"
                "Subject: Application for Data Engineer\n"
                "\n"
                "## Salutation\n"
                "Dear Hiring Manager,\n"
                "\n"
                "## Body\n"
                "Applying for the Data Engineer role.\n"
                "\n"
                "## Closing\n"
                "Yours faithfully,\n"
                "Alex Morgan\n"
            )
        else:
            md = (
                "# Alex Morgan\n"
                "*Data Engineer*\n"
                "\n"
                "alex@example.com Singapore\n"
                "\n"
                "## Experience\n"
                "### Lead Engineer | Example Bank | 2025 to Present | Singapore\n"
                "- Built governed tables.\n"
                "\n"
                "### Senior Analyst | Example Corp | 2021 to 2025\n"
                "- Maintained daily checks.\n"
                "\n"
                "## Projects\n"
                "### Open Validator | 2024\n"
                "- Checked schemas.\n"
            )

        html, pdf_bytes, _ = _render_all(md, template=template_name)
        body_text = strip_html_tags(extract_body_html(html))
        pdf_text = "\n".join(_extract_pages_text(pdf_bytes))

        for forbidden in ("—", "–", "-", "|", "\u00ad", "*"):
            assert forbidden not in body_text, (
                f"[{template_name}] Injected {forbidden!r} into HTML <body> text"
            )
            assert forbidden not in pdf_text, (
                f"[{template_name}] Injected {forbidden!r} into PDF body text"
            )
