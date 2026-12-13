"""Tests for structured Markdown parsing, hybrid Form 1/Form 2 entries, and YAML frontmatter."""

from __future__ import annotations

from pathlib import Path

import pytest

from mdcv2pdf.errors import ValidationError
from mdcv2pdf.models import BulletList, Entry, MetadataBlock, Paragraph
from mdcv2pdf.parser import parse_file, parse_text


class TestForm1Entries:
    def test_two_three_and_four_field_entries(self, sample_cv_md: str) -> None:
        doc = parse_text(sample_cv_md, source_name="cv.md")
        assert doc.name == "Alex Morgan"
        assert doc.headline == "Data Engineer"
        assert doc.contact_lines == ("alex@example.com | +65 9000 0000 | Singapore",)
        assert doc.contact == "alex@example.com | +65 9000 0000 | Singapore"

        exp = doc.get_section("Experience")
        assert exp is not None
        entries = [b for b in exp.blocks if isinstance(b, Entry)]
        assert len(entries) == 2

        # 4-field entry
        e4 = entries[0]
        assert e4.source_form == "pipe"
        assert e4.title == "Data Engineering Lead"
        assert e4.organisation == "Example Bank"
        assert e4.dates == "2025 to Present"
        assert e4.location == "Singapore"
        assert e4.raw_bold is None

        # 3-field entry
        e3 = entries[1]
        assert e3.source_form == "pipe"
        assert e3.title == "Senior Analyst"
        assert e3.organisation == "Example Corp"
        assert e3.dates == "2021 to 2025"
        assert e3.location is None

        # 2-field entry
        proj = doc.get_section("Projects")
        assert proj is not None
        p_entries = [b for b in proj.blocks if isinstance(b, Entry)]
        assert len(p_entries) == 1
        e2 = p_entries[0]
        assert e2.source_form == "pipe"
        assert e2.title == "Open Data Validator"
        assert e2.organisation is None
        assert e2.dates == "2024"
        assert e2.location is None

    def test_consecutive_form1_entries_without_blank_lines(self) -> None:
        md = (
            "# Alex Morgan\n"
            "\n"
            "## Education\n"
            "### MSc Data Science | Example Institute | 2020\n"
            "### BEng Software | Example University | 2016\n"
        )
        doc = parse_text(md, source_name="edu.md")
        edu = doc.get_section("Education")
        assert edu is not None
        assert len(edu.blocks) == 2
        assert all(isinstance(b, Entry) for b in edu.blocks)
        assert edu.blocks[0].title == "MSc Data Science"
        assert edu.blocks[0].line_number == 4
        assert edu.blocks[1].title == "BEng Software"
        assert edu.blocks[1].line_number == 5


class TestForm2Entries:
    def test_form2a_unambiguous_separators_and_location(self) -> None:
        md = (
            "# Jordan Rivera\n"
            "\n"
            "## Experience\n"
            "**Example Bank, Singapore — Lead Engineer** — Apr 2025 – Present | Singapore\n"
            "- Delivered regulated tables.\n"
            "\n"
            "**Example Labs – Staff Engineer** – 2022 to 2025\n"
            "**Example Corp - Senior Engineer** - 2019 to 2022\n"
            "**Example Studio — Advisor** | 2018\n"
        )
        doc = parse_text(md, source_name="f2.md")
        exp = doc.get_section("Experience")
        assert exp is not None
        entries = [b for b in exp.blocks if isinstance(b, Entry)]
        assert len(entries) == 4

        assert entries[0].source_form == "bold"
        assert entries[0].organisation == "Example Bank, Singapore"
        assert entries[0].title == "Lead Engineer"
        assert entries[0].dates == "Apr 2025 – Present"
        assert entries[0].location == "Singapore"
        assert entries[0].raw_bold == "Example Bank, Singapore — Lead Engineer"

        assert entries[1].organisation == "Example Labs"
        assert entries[1].title == "Staff Engineer"
        assert entries[1].dates == "2022 to 2025"
        assert entries[1].location is None

        assert entries[2].organisation == "Example Corp"
        assert entries[2].title == "Senior Engineer"
        assert entries[2].dates == "2019 to 2022"

        assert entries[3].organisation == "Example Studio"
        assert entries[3].title == "Advisor"
        assert entries[3].dates == "2018"

    def test_form2_ambiguous_bold_spans_preserved_verbatim(self) -> None:
        md = (
            "# Jordan Rivera\n"
            "\n"
            "## Experience\n"
            "**Independent Consultant** — 2024\n"
            "**Alpha Group — Platform Division — Principal** — 2021 to 2024\n"
        )
        doc = parse_text(md, source_name="ambig.md")
        exp = doc.get_section("Experience")
        assert exp is not None
        entries = [b for b in exp.blocks if isinstance(b, Entry)]
        assert len(entries) == 2

        # 0 inner separators -> kept verbatim as title
        assert entries[0].title == "Independent Consultant"
        assert entries[0].organisation is None
        assert entries[0].dates == "2024"
        assert entries[0].raw_bold == "Independent Consultant"

        # >1 inner separators -> ambiguous -> kept verbatim as title
        assert entries[1].title == "Alpha Group — Platform Division — Principal"
        assert entries[1].organisation is None
        assert entries[1].dates == "2021 to 2024"
        assert entries[1].raw_bold == "Alpha Group — Platform Division — Principal"

    def test_form2b_and_non_entry_bold_paragraphs(self) -> None:
        md = (
            "# Jordan Rivera\n"
            "\n"
            "## Notes\n"
            "**Example Foundation — Board Member**\n"
            "\n"
            "**Note:** Available immediately.\n"
            "\n"
            "**Strong experience** in distributed systems.\n"
            "\n"
            "**Example Org — Summary.**\n"
            "\n"
            "**Example Org — Label:**\n"
        )
        doc = parse_text(md, source_name="f2b.md")
        notes = doc.get_section("Notes")
        assert notes is not None

        assert isinstance(notes.blocks[0], Entry)
        assert notes.blocks[0].organisation == "Example Foundation"
        assert notes.blocks[0].title == "Board Member"
        assert notes.blocks[0].dates is None
        assert notes.blocks[0].location is None

        # Remaining four blocks must be parsed as Paragraphs, NOT Entries
        for blk in notes.blocks[1:]:
            assert isinstance(blk, Paragraph)
        assert "<strong>Note:</strong> Available immediately." == str(notes.blocks[1].html)
        assert "<strong>Strong experience</strong> in distributed systems." == str(notes.blocks[2].html)

    def test_mixed_form1_and_form2_in_same_section(self, sample_hybrid_cv_md: str) -> None:
        doc = parse_text(sample_hybrid_cv_md, source_name="hybrid.md")
        exp = doc.get_section("Experience")
        assert exp is not None
        entries = [b for b in exp.blocks if isinstance(b, Entry)]
        assert len(entries) == 2
        assert entries[0].source_form == "bold"
        assert entries[0].organisation == "Example Systems"
        assert entries[0].title == "Principal Engineer"
        assert entries[0].location == "Remote"
        assert entries[1].source_form == "pipe"
        assert entries[1].organisation == "Example Labs"
        assert entries[1].title == "Staff Engineer"
        assert entries[1].location == "Berlin"


class TestBulletsProseClosingAndHeader:
    def test_wrapped_bullets_spaces_and_tabs(self) -> None:
        md = (
            "# Alex Morgan\n"
            "\n"
            "## Achievements\n"
            "- Migrated reporting tables in two\n"
            "  months against an eight-month estimate.\n"
            "* Maintained monitoring across\n"
            "\tthree core zones.\n"
        )
        doc = parse_text(md, source_name="bullets.md")
        sec = doc.get_section("Achievements")
        assert sec is not None
        assert len(sec.blocks) == 1
        blist = sec.blocks[0]
        assert isinstance(blist, BulletList)
        assert len(blist.items) == 2
        assert blist.items[0].text == "Migrated reporting tables in two months against an eight-month estimate."
        assert blist.items[0].line_number == 4
        assert blist.items[1].text == "Maintained monitoring across three core zones."
        assert blist.items[1].line_number == 6

    def test_prose_joining_and_closing_line_breaks(self, sample_letter_md: str) -> None:
        doc = parse_text(sample_letter_md, source_name="letter.md")
        body = doc.get_section("Body")
        assert body is not None
        assert len(body.blocks) == 2
        assert isinstance(body.blocks[0], Paragraph)
        assert body.blocks[0].text == (
            "I am applying for the Senior Data Engineer role. My work centres on "
            "reliable, well-governed data systems."
        )

        closing = doc.get_section("Closing")
        assert closing is not None
        assert len(closing.blocks) == 1
        c_para = closing.blocks[0]
        assert isinstance(c_para, Paragraph)
        assert c_para.lines == ("Yours faithfully,", "Alex Morgan")
        assert len(c_para.line_htmls) == 2

    def test_header_classification_variations_and_verbatim_spacing(self) -> None:
        # 1. Immediate single line with '@' -> contact_lines, no headline
        d1 = parse_text("# Alex Morgan\nalex@example.com  |  Singapore\n\n## Skills\nSQL\n")
        assert d1.headline is None
        assert d1.contact_lines == ("alex@example.com  |  Singapore",)

        # 2. Immediate single line without '@' or '|' -> headline, no contact
        d2 = parse_text("# Alex Morgan\nStaff Engineer\n\n## Skills\nSQL\n")
        assert d2.headline == "Staff Engineer"
        assert d2.contact_lines == ()

        # 3. Blank line then single block -> contact_lines, no headline
        d3 = parse_text("# Alex Morgan\n\nSingapore\nalex@example.com\n\n## Skills\nSQL\n")
        assert d3.headline is None
        assert d3.contact_lines == ("Singapore", "alex@example.com")

        # 4. Blank line then single-line headline block then blank then contact block
        d4 = parse_text("# Alex Morgan\n\nPrincipal Architect\n\nalex@example.com\n+65 9000 0000\n\n## Skills\nSQL\n")
        assert d4.headline == "Principal Architect"
        assert d4.contact_lines == ("alex@example.com", "+65 9000 0000")

        # 5. Blank line then block containing '|' then blank then second block -> all contact_lines
        d5 = parse_text("# Alex Morgan\n\nalex@example.com | Singapore\n\nhttps://example.com\n\n## Skills\nSQL\n")
        assert d5.headline is None
        assert d5.contact_lines == ("alex@example.com | Singapore", "https://example.com")


class TestFrontmatterAndLineNumbers:
    def test_frontmatter_preserves_unknown_keys_and_physical_lines(self) -> None:
        md = (
            "---\n"
            "template: modern\n"
            "accent_color: \"#1f4e79\"\n"
            "custom_applicant_id: APP-999\n"
            "tags:\n"
            "  - backend\n"
            "---\n"
            "# Alex Morgan\n"
            "Data Engineer\n"
            "\n"
            "## Experience\n"
            "### Engineer | Example Corp | 2024\n"
            "- Built reliable pipelines.\n"
        )
        doc = parse_text(md, source_name="fm.md")
        assert doc.frontmatter["template"] == "modern"
        assert doc.frontmatter["custom_applicant_id"] == "APP-999"
        assert doc.frontmatter["tags"] == ["backend"]
        assert doc.frontmatter_lines["template"] == 2
        assert doc.frontmatter_lines["accent_color"] == 3
        assert doc.frontmatter_lines["custom_applicant_id"] == 4
        assert doc.header.line_number == 8
        exp = doc.get_section("Experience")
        assert exp is not None
        assert exp.line_number == 11
        assert exp.blocks[0].line_number == 12
        assert exp.blocks[1].line_number == 13

    def test_error_after_frontmatter_reports_physical_line_number(self) -> None:
        md = (
            "---\n"
            "template: classic\n"
            "author_note: internal\n"
            "---\n"
            "# Alex Morgan\n"
            "\n"
            "## Experience\n"
            "### Missing Pipe Field\n"
        )
        with pytest.raises(ValidationError) as exc_info:
            parse_text(md, source_name="cv.md")
        assert exc_info.value.line == 8
        assert exc_info.value.format_error().startswith("cv.md:8:")

    def test_empty_frontmatter_is_valid(self) -> None:
        md = "---\n---\n# Alex Morgan\n\n## Summary\nHello.\n"
        doc = parse_text(md, source_name="empty-fm.md")
        assert doc.frontmatter == {}
        assert doc.header.line_number == 3

    def test_unclosed_frontmatter_fails_line_1(self) -> None:
        md = "---\ntemplate: modern\n# Alex Morgan\n\n## Summary\nText\n"
        with pytest.raises(ValidationError) as exc_info:
            parse_text(md, source_name="unclosed.md")
        assert exc_info.value.line == 1
        assert "unclosed YAML frontmatter" in exc_info.value.message

    def test_malformed_frontmatter_yaml_reports_physical_line(self) -> None:
        md = (
            "---\n"
            "template: modern\n"
            "bad: [unclosed\n"
            "---\n"
            "# Alex Morgan\n\n## Summary\nHi\n"
        )
        with pytest.raises(ValidationError) as exc_info:
            parse_text(md, source_name="bad.md")
        assert exc_info.value.line is not None
        assert exc_info.value.line >= 3
        assert "malformed YAML frontmatter" in exc_info.value.message

    def test_non_mapping_frontmatter_fails(self) -> None:
        md = "---\n- item1\n- item2\n---\n# Alex Morgan\n\n## Summary\nHi\n"
        with pytest.raises(ValidationError) as exc_info:
            parse_text(md, source_name="list-fm.md")
        assert exc_info.value.line == 1
        assert "key-value mapping" in exc_info.value.message

    def test_unified_letter_metadata_frontmatter_plus_section_override(self) -> None:
        md = (
            "---\n"
            "date: 1 January 2026\n"
            "recipient: Original Manager\n"
            "organisation: Original Org\n"
            "subject: Initial Subject\n"
            "---\n"
            "# Alex Morgan\n"
            "\n"
            "## Metadata\n"
            "Recipient: Updated Hiring Lead\n"
            "Reference: JOB-77\n"
            "\n"
            "## Body\n"
            "Hello.\n"
        )
        doc = parse_text(md, source_name="letter.md")
        assert doc.get_metadata("date") == "1 January 2026"
        assert doc.get_metadata("recipient") == "Updated Hiring Lead"
        assert doc.get_metadata("organisation") == "Original Org"
        assert doc.get_metadata("subject") == "Initial Subject"
        assert doc.get_metadata("reference") == "JOB-77"
        meta_sec = doc.get_section("Metadata")
        assert meta_sec is not None
        assert isinstance(meta_sec.blocks[0], MetadataBlock)
        assert meta_sec.blocks[0].as_dict["Reference"] == "JOB-77"

    def test_utf8_bom_and_crlf_preserve_physical_lines(self, tmp_path: Path) -> None:
        p = tmp_path / "bom_crlf.md"
        p.write_bytes("\ufeff# Alex Morgan\r\n\r\n## Summary\r\nLine four.\r\n".encode("utf-8"))
        doc = parse_file(p)
        assert doc.name == "Alex Morgan"
        assert doc.header.line_number == 1
        sec = doc.get_section("Summary")
        assert sec is not None
        assert sec.line_number == 3
        assert sec.blocks[0].line_number == 4
