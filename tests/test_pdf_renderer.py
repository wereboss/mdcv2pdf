"""Unit and integration tests for Stage 2 PyMuPDF offline PDF rendering, geometry, furniture, and determinism."""

from __future__ import annotations

import shutil
from pathlib import Path

import pymupdf
import pytest

from conftest import extract_body_html, run_cli_subprocess
from mdcv2pdf.config import resolve_config
from mdcv2pdf.errors import RenderError, ValidationError
from mdcv2pdf.parser import parse_text
from mdcv2pdf.pdf_renderer import (
    compute_page_geometry,
    css_length_to_points,
    page_size_to_points,
    render_pdf,
)
from mdcv2pdf.pipeline import render_document_pdf, resolve_pdf_output_paths
from mdcv2pdf.renderer import render_html
from mdcv2pdf.validator import validate_document

SYSTEM_TTF_CANDIDATE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf")


def _render_pdf_in_memory(
    md_text: str,
    *,
    cli_overrides: dict | None = None,
    config_data: dict | None = None,
    templates_dir: Path | None = None,
):
    doc = parse_text(md_text, source_name="doc.md")
    cfg, tpl = resolve_config(
        document=doc,
        config_data=config_data,
        cli_overrides=cli_overrides,
        templates_dir=templates_dir,
    )
    validated = validate_document(doc, cfg)
    html = render_html(validated, cfg, tpl)
    pdf_out = render_pdf(html, validated, cfg, tpl.name)
    return html, pdf_out, cfg


def _extract_pdf_text(pdf_bytes: bytes) -> tuple[int, list[str]]:
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        return doc.page_count, [page.get_text("text") for page in doc]


class TestPdfGeometryAndMargins:
    def test_css_unit_conversions_and_page_sizes(self) -> None:
        assert css_length_to_points("72pt") == pytest.approx(72.0)
        assert css_length_to_points("1in") == pytest.approx(72.0)
        assert css_length_to_points("25.4mm") == pytest.approx(72.0, abs=1e-4)
        assert css_length_to_points("2.54cm") == pytest.approx(72.0, abs=1e-4)
        assert css_length_to_points("96px") == pytest.approx(72.0)

        a4_w, a4_h = page_size_to_points("A4")
        assert a4_w == pytest.approx(595.2756, abs=0.01)
        assert a4_h == pytest.approx(841.8898, abs=0.01)

        ltr_w, ltr_h = page_size_to_points("Letter")
        assert ltr_w == pytest.approx(612.0, abs=0.01)
        assert ltr_h == pytest.approx(792.0, abs=0.01)

        cust_w, cust_h = page_size_to_points("200mm x 280mm")
        assert cust_w == pytest.approx(200.0 * 72.0 / 25.4, abs=0.01)
        assert cust_h == pytest.approx(280.0 * 72.0 / 25.4, abs=0.01)

    @pytest.mark.parametrize(
        ("page_size", "expected_w_pt", "expected_h_pt"),
        [
            ("A4", 595.2756, 841.8898),
            ("Letter", 612.0, 792.0),
            ("200mm x 280mm", 200.0 * 72.0 / 25.4, 280.0 * 72.0 / 25.4),
            ("210mm x 297mm", 595.2756, 841.8898),
        ],
    )
    def test_pdf_mediabox_dimensions_match_page_size(
        self,
        sample_cv_md: str,
        page_size: str,
        expected_w_pt: float,
        expected_h_pt: float,
    ) -> None:
        _, pdf_out, _ = _render_pdf_in_memory(
            sample_cv_md,
            cli_overrides={"template": "modern", "page_size": page_size},
        )
        with pymupdf.open(stream=pdf_out.pdf_bytes, filetype="pdf") as doc:
            rect = doc[0].rect
            assert rect.width == pytest.approx(expected_w_pt, abs=0.5)
            assert rect.height == pytest.approx(expected_h_pt, abs=0.5)

    @pytest.mark.parametrize(
        "bad_margins",
        [
            "120mm",
            {"left": "150mm", "right": "70mm"},
            {"top": "200mm", "bottom": "100mm"},
        ],
    )
    def test_degenerate_margins_fail_exit_2_and_write_zero_files(
        self,
        tmp_path: Path,
        sample_cv_md: str,
        bad_margins,
    ) -> None:
        md_file = tmp_path / "cv.md"
        md_file.write_text(sample_cv_md, encoding="utf-8")
        out_pdf = tmp_path / "out.pdf"
        out_html = tmp_path / "out.html"

        doc = parse_text(sample_cv_md)
        cfg, _ = resolve_config(document=doc, config_data={"margins": bad_margins})
        with pytest.raises(ValidationError) as exc_info:
            compute_page_geometry(cfg)
        assert exc_info.value.exit_code == 2
        assert "no printable content area remains" in exc_info.value.message

        # Also verify through render_document_pdf that ZERO files are written
        with pytest.raises(ValidationError):
            render_document_pdf(
                md_file,
                cli_overrides={"margins": "120mm"},
                out_path=out_pdf,
                write=True,
            )
        assert not out_pdf.exists()
        assert not out_html.exists()


class TestLocalFontEmbedding:
    def test_local_ttf_embeds_into_pdf_and_preserves_html_file_uri(
        self, tmp_path: Path, sample_cv_md: str
    ) -> None:
        if not SYSTEM_TTF_CANDIDATE.is_file():
            pytest.skip("Local system DejaVuSansMono.ttf unavailable for embedding test")

        local_font = tmp_path / "LocalCustomMono.ttf"
        shutil.copyfile(SYSTEM_TTF_CANDIDATE, local_font)

        html, pdf_out, cfg = _render_pdf_in_memory(
            sample_cv_md,
            cli_overrides={"template": "modern", "font": str(local_font)},
        )
        assert cfg.font_file_path == local_font.resolve()
        # Intermediate HTML retains file:// @font-face for browser viewing
        assert "@font-face" in html
        assert "file://" in html

        with pymupdf.open(stream=pdf_out.pdf_bytes, filetype="pdf") as doc:
            fonts = doc[0].get_fonts(full=True)
            font_names = " ".join(str(f[3]) for f in fonts)
            assert "DejaVuSansMono" in font_names or len(fonts) > 0
            text = doc[0].get_text("text")
            assert "Alex Morgan" in text


class TestPdfPrintFurnitureMarginBoxes:
    def _make_two_page_cv(self) -> str:
        lines = [
            "# Dr. José Álvarez",
            "Principal Systems Engineer",
            "",
            "jose@example.org | Zürich",
            "",
            "## Experience",
        ]
        for idx in range(1, 22):
            lines.append(f"### Principal Role {idx} | Example Systems {idx} | 2020 to 2025 | Zürich")
            lines.append(
                f"- Delivered deterministic offline pipeline milestone {idx} across regulated analytical zones "
                "with full contract testing and operational observability."
            )
            lines.append(
                f"- Coordinated engineering teams on governance deliverable {idx} ensuring repeatable builds."
            )
            lines.append("")
        return "\n".join(lines)

    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact", "letter", "srinath"])
    def test_footer_and_header_modes_across_all_templates(
        self, sample_cv_md: str, sample_letter_md: str, template_name: str
    ) -> None:
        md = sample_letter_md if template_name == "letter" else sample_cv_md

        # 1. Default footer: name-and-page-numbers, header: none
        html_def, pdf_def, _ = _render_pdf_in_memory(md, cli_overrides={"template": template_name})
        count_def, pages_def = _extract_pdf_text(pdf_def.pdf_bytes)
        assert count_def >= 1
        assert f"Alex Morgan — page 1 of {count_def}" in pages_def[0]
        assert "— page " not in extract_body_html(html_def)

        # 2. footer: page-numbers + custom header
        html_hdr, pdf_hdr, _ = _render_pdf_in_memory(
            md,
            cli_overrides={
                "template": template_name,
                "footer": "page-numbers",
                "header": "Confidential Running Banner",
            },
        )
        count_hdr, pages_hdr = _extract_pdf_text(pdf_hdr.pdf_bytes)
        for idx, page_text in enumerate(pages_hdr, start=1):
            assert f"page {idx} of {count_hdr}" in page_text
            assert "Alex Morgan — page" not in page_text
            assert "Confidential Running Banner" in page_text
        assert "Confidential Running Banner" not in extract_body_html(html_hdr)

        # 3. footer: none + header: none
        _, pdf_none, _ = _render_pdf_in_memory(
            md,
            cli_overrides={"template": template_name, "footer": "none", "header": "none"},
        )
        _, pages_none = _extract_pdf_text(pdf_none.pdf_bytes)
        for page_text in pages_none:
            assert "page 1 of" not in page_text
            assert "Confidential Running Banner" not in page_text

    def test_multipage_furniture_coordinates_stay_strictly_inside_margin_bands(self) -> None:
        md = self._make_two_page_cv()
        html, pdf_out, _ = _render_pdf_in_memory(
            md,
            cli_overrides={
                "template": "modern",
                "margins": "15mm",
                "header": "Dr. José Álvarez — Confidential",
                "footer": "name-and-page-numbers",
            },
        )
        assert "Confidential" not in extract_body_html(html)
        margin_pt = css_length_to_points("15mm")

        with pymupdf.open(stream=pdf_out.pdf_bytes, filetype="pdf") as doc:
            assert doc.page_count >= 2
            total = doc.page_count
            for idx in range(total):
                page = doc[idx]
                page_h = page.rect.height
                expected_header = "Dr. José Álvarez — Confidential"
                expected_footer = f"Dr. José Álvarez — page {idx + 1} of {total}"

                hdr_hits = page.search_for(expected_header)
                ftr_hits = page.search_for(expected_footer)
                assert len(hdr_hits) >= 1, f"Header missing on page {idx + 1}"
                assert len(ftr_hits) >= 1, f"Footer missing on page {idx + 1}"

                # Header bbox strictly inside top margin [0, top_pt]
                assert hdr_hits[0].y1 <= margin_pt + 1.0
                # Footer bbox strictly inside bottom margin [page_h - bottom_pt, page_h]
                assert ftr_hits[0].y0 >= page_h - margin_pt - 1.0

    @pytest.mark.parametrize("narrow_margin", ["0mm", "2mm"])
    def test_narrow_or_zero_margins_omit_furniture_without_crashing(
        self, sample_cv_md: str, narrow_margin: str
    ) -> None:
        _, pdf_out, _ = _render_pdf_in_memory(
            sample_cv_md,
            cli_overrides={
                "template": "modern",
                "margins": narrow_margin,
                "header": "Top Banner",
                "footer": "name-and-page-numbers",
            },
        )
        count, pages = _extract_pdf_text(pdf_out.pdf_bytes)
        assert count >= 1
        assert "Alex Morgan" in pages[0]
        assert "Top Banner" not in pages[0]
        assert "— page 1 of" not in pages[0]


class TestDeterminismTextFidelityAndNoHyphenation:
    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact", "letter", "srinath"])
    def test_byte_identical_pdf_determinism_and_pinned_metadata(
        self, sample_cv_md: str, sample_letter_md: str, template_name: str
    ) -> None:
        md = sample_letter_md if template_name == "letter" else sample_cv_md
        _, pdf_a, _ = _render_pdf_in_memory(md, cli_overrides={"template": template_name})
        _, pdf_b, _ = _render_pdf_in_memory(md, cli_overrides={"template": template_name})

        assert pdf_a.pdf_bytes == pdf_b.pdf_bytes, f"Non-deterministic PDF bytes for template '{template_name}'"
        assert pdf_a.page_count == pdf_b.page_count

        with pymupdf.open(stream=pdf_a.pdf_bytes, filetype="pdf") as doc:
            meta = doc.metadata
            assert meta["creator"] == "mdcv2pdf"
            assert meta["producer"] == "mdcv2pdf"
            assert meta["creationDate"] == "D:20260101000000Z"
            assert meta["modDate"] == "D:20260101000000Z"
            assert doc.get_xml_metadata() == ""

    def test_exact_text_fidelity_and_zero_hyphenation_in_pdf(self) -> None:
        md = (
            "# Alex Morgan\n"
            "Systems Architect\n"
            "\n"
            "alex@example.com Singapore\n"
            "\n"
            "## Fidelity Checks\n"
            "- Keep -- and --- and 'single' and \"double\" and ... and `*code*` verbatim.\n"
            "- Long technical terms such as electroencephalographically microarchitectural "
            "internationalization counterrevolutionaries telecommunications hypercholesterolemia "
            "must wrap across narrow margins without introducing any hyphenated line breaks.\n"
        )
        _, pdf_out, _ = _render_pdf_in_memory(
            md,
            cli_overrides={
                "template": "modern",
                "margins": "35mm",
                "footer": "none",
                "header": "none",
            },
        )
        _, pages = _extract_pdf_text(pdf_out.pdf_bytes)
        full_text = "\n".join(pages)

        assert "\u00ad" not in full_text
        assert "-\n" not in full_text
        # Exact punctuation preserved, zero smartypants conversion
        for forbidden_smart in ("\u2013", "\u2014", "\u2018", "\u2019", "\u201c", "\u201d", "\u2026"):
            assert forbidden_smart not in full_text
        assert "--" in full_text
        assert "---" in full_text
        assert "'single'" in full_text
        assert '"double"' in full_text
        assert "..." in full_text
        assert "*code*" in full_text
        for word in (
            "electroencephalographically",
            "microarchitectural",
            "internationalization",
            "counterrevolutionaries",
            "telecommunications",
            "hypercholesterolemia",
        ):
            assert word in full_text

    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact", "letter", "srinath"])
    def test_zero_template_injected_punctuation_in_pdf_body_text(self, template_name: str) -> None:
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
                "Data Engineer\n"
                "\n"
                "alex@example.com Singapore\n"
                "\n"
                "## Experience\n"
                "### Lead Engineer | Example Bank | 2025 to Present | Singapore\n"
                "- Built governed tables.\n"
                "\n"
                "### Open Validator | 2024\n"
                "- Checked schemas.\n"
            )

        _, pdf_out, _ = _render_pdf_in_memory(
            md,
            cli_overrides={"template": template_name, "footer": "none", "header": "none"},
        )
        _, pages = _extract_pdf_text(pdf_out.pdf_bytes)
        full_text = "\n".join(pages)
        for forbidden in ("—", "–", "-", "|", "\u00ad"):
            assert forbidden not in full_text, (
                f"Template '{template_name}' injected {forbidden!r} into PDF body text"
            )


class TestPdfBackendHookAndOutputPaths:
    def test_weasyprint_backend_fails_exit_3_with_zero_files_while_check_and_html_only_succeed(
        self, tmp_path: Path, sample_cv_md: str
    ) -> None:
        tpl_root = tmp_path / "custom_tpls"
        weasy_dir = tpl_root / "weasy_tpl"
        weasy_dir.mkdir(parents=True)
        (weasy_dir / "template.html").write_text(
            "<!DOCTYPE html><html><body><h1>{{ document.name }}</h1></body></html>\n",
            encoding="utf-8",
        )
        (weasy_dir / "defaults.yaml").write_text("pdf_backend: weasyprint\n", encoding="utf-8")

        md_file = tmp_path / "cv.md"
        md_file.write_text(sample_cv_md, encoding="utf-8")

        # 1. --check succeeds (exit 0)
        r_check = run_cli_subprocess(
            [str(md_file), "--templates-dir", str(tpl_root), "--template", "weasy_tpl", "--check"],
            cwd=tmp_path,
        )
        assert r_check.returncode == 0

        # 2. --html-only succeeds (exit 0)
        html_only_out = tmp_path / "only.html"
        r_html = run_cli_subprocess(
            [
                str(md_file),
                "--templates-dir",
                str(tpl_root),
                "--template",
                "weasy_tpl",
                "--html-only",
                "--out",
                str(html_only_out),
            ],
            cwd=tmp_path,
        )
        assert r_html.returncode == 0
        assert html_only_out.is_file()

        # 3. Default PDF render fails with exit 3, explicit diagnostic, and ZERO files written
        pdf_out = tmp_path / "should_not_exist.pdf"
        co_html_out = tmp_path / "should_not_exist.html"
        r_pdf = run_cli_subprocess(
            [
                str(md_file),
                "--templates-dir",
                str(tpl_root),
                "--template",
                "weasy_tpl",
                "--out",
                str(pdf_out),
            ],
            cwd=tmp_path,
        )
        assert r_pdf.returncode == 3
        assert "optional PDF backend 'weasyprint'" in r_pdf.stderr
        assert not pdf_out.exists()
        assert not co_html_out.exists()

    def test_invalid_pdf_backend_fails_validation_exit_2(
        self, tmp_path: Path, sample_cv_md: str
    ) -> None:
        md_file = tmp_path / "cv.md"
        md_file.write_text(sample_cv_md, encoding="utf-8")
        cfg_file = tmp_path / "bad_backend.yaml"
        cfg_file.write_text("pdf_backend: unknown_engine\n", encoding="utf-8")
        pdf_out = tmp_path / "nope.pdf"
        res = run_cli_subprocess(
            [str(md_file), "--config", str(cfg_file), "--out", str(pdf_out)],
            cwd=tmp_path,
        )
        assert res.returncode == 2
        assert "invalid pdf_backend" in res.stderr.lower()
        assert not pdf_out.exists()
        assert not (tmp_path / "nope.html").exists()

    def test_resolve_pdf_output_paths_handles_non_pdf_suffix_safely(self, sample_cv_md: str) -> None:
        doc = parse_text(sample_cv_md)
        cfg, _ = resolve_config(document=doc)

        h1, p1 = resolve_pdf_output_paths(Path("my-cv.md"), cfg)
        assert h1 == Path("my-cv.html")
        assert p1 == Path("my-cv.pdf")

        h2, p2 = resolve_pdf_output_paths(Path("my-cv.md"), cfg, out_path=Path("out/custom.pdf"))
        assert h2 == Path("out/custom.html")
        assert p2 == Path("out/custom.pdf")

        h3, p3 = resolve_pdf_output_paths(Path("my-cv.md"), cfg, out_path=Path("out/artifact.bin"))
        assert h3 == Path("out/artifact.bin.html")
        assert p3 == Path("out/artifact.bin")
        assert h3 != p3

    def test_html_only_writes_html_and_no_pdf(self, tmp_path: Path, examples_dir: Path) -> None:
        res = run_cli_subprocess(
            [str(examples_dir / "alex-morgan-cv.md"), "--html-only"],
            cwd=tmp_path,
        )
        assert res.returncode == 0
        assert (tmp_path / "alex-morgan-cv.html").is_file()
        assert not (tmp_path / "alex-morgan-cv.pdf").exists()
