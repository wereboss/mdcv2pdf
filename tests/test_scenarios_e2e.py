"""End-to-end CLI verification covering Scenarios 1-10 and worked examples for MVP 2."""

from __future__ import annotations

import shutil
from pathlib import Path

import pymupdf
import pytest

from conftest import run_cli_subprocess

SYSTEM_TTF_CANDIDATE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf")


def _pdf_full_text(pdf_path: Path) -> tuple[int, str]:
    with pymupdf.open(pdf_path) as doc:
        return doc.page_count, "\n".join(page.get_text("text") for page in doc)


class TestDirectiveScenarios1Through10:
    def test_scenario_1_standard_conversion_example_a(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        res = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-cv.md"),
                "--config",
                str(examples_dir / "variant.yaml"),
            ],
            cwd=tmp_path,
        )
        assert res.returncode == 0
        assert res.stderr == ""

        html_path = tmp_path / "out" / "alex-morgan-cv.html"
        pdf_path = tmp_path / "out" / "alex-morgan-cv.pdf"
        assert html_path.is_file()
        assert pdf_path.is_file()
        assert "Wrote out/alex-morgan-cv.html" in res.stdout
        assert "Wrote out/alex-morgan-cv.pdf (1 page)" in res.stdout

        pages, text = _pdf_full_text(pdf_path)
        assert pages == 1
        for expected in (
            "Alex Morgan",
            "Data Engineer",
            "Selected Achievements",
            "88% expense saving",
            "Core Stack",
            "PySpark",
            "Experience",
            "Data Engineering Lead",
            "Example Bank",
            "Product Owner",
            "Education",
            "Postgraduate Diploma in Data Science",
            "Bachelor of Engineering",
            "Alex Morgan — page 1 of 1",
        ):
            assert expected in text

    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact", "srinath"])
    def test_scenario_2_template_switch_preserves_100_percent_content_in_pdf(
        self, tmp_path: Path, examples_dir: Path, template_name: str
    ) -> None:
        out_pdf = tmp_path / f"hybrid-{template_name}.pdf"
        res = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-hybrid-cv.md"),
                "--template",
                template_name,
                "--out",
                str(out_pdf),
            ],
            cwd=tmp_path,
        )
        assert res.returncode == 0
        assert out_pdf.is_file()
        assert out_pdf.with_suffix(".html").is_file()

        pages, text = _pdf_full_text(out_pdf)
        assert pages <= 2
        for expected in (
            "Alex Morgan",
            "Principal Data Platform Engineer",
            "Example Bank, Singapore",
            "Data Engineering Lead",
            "Apr 2025 – Present",
            "Senior Data Engineer",
            "Example Fintech",
            "2021 to 2025",
            "Singapore",
            "Open Data Quality CLI",
            "2024",
            "Example Institute",
            "Postgraduate Diploma in Data Science",
            "Bachelor of Engineering",
            "Example University",
            "2003",
        ):
            assert expected in text, f"Template '{template_name}' PDF missing: {expected!r}"

    def test_scenario_3_section_control_omits_and_reorders_in_html_and_pdf(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        out_pdf = tmp_path / "filtered.pdf"
        res = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-cv.md"),
                "--config",
                str(examples_dir / "variant.yaml"),
                "--exclude",
                "Education",
                "--section-order",
                "Experience,Core Stack,Selected Achievements",
                "--out",
                str(out_pdf),
            ],
            cwd=tmp_path,
        )
        assert res.returncode == 0
        html_text = out_pdf.with_suffix(".html").read_text(encoding="utf-8")
        _, pdf_text = _pdf_full_text(out_pdf)

        for content in (html_text, pdf_text):
            assert "Education" not in content
            assert "Example University" not in content
            idx_exp = content.lower().index("experience")
            idx_stack = content.lower().index("core stack")
            idx_ach = content.lower().index("selected achievements")
            assert idx_exp < idx_stack < idx_ach

    def test_scenario_4_styling_changes_affect_pdf_with_zero_template_edits(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        pdf_a4 = tmp_path / "a4.pdf"
        pdf_letter = tmp_path / "letter.pdf"

        r1 = run_cli_subprocess(
            [str(examples_dir / "alex-morgan-cv.md"), "--template", "modern", "--out", str(pdf_a4)],
            cwd=tmp_path,
        )
        assert r1.returncode == 0

        extra_args = [
            str(examples_dir / "alex-morgan-cv.md"),
            "--template",
            "modern",
            "--page-size",
            "Letter",
            "--margins",
            "22mm",
            "--font-size",
            "11.5pt",
            "--spacing",
            "relaxed",
            "--accent-color",
            "#0b5345",
            "--out",
            str(pdf_letter),
        ]
        if SYSTEM_TTF_CANDIDATE.is_file():
            custom_ttf = tmp_path / "CustomSerif.ttf"
            shutil.copyfile(SYSTEM_TTF_CANDIDATE, custom_ttf)
            extra_args.extend(["--font", str(custom_ttf)])

        r2 = run_cli_subprocess(extra_args, cwd=tmp_path)
        assert r2.returncode == 0
        assert pdf_a4.read_bytes() != pdf_letter.read_bytes()

        with pymupdf.open(pdf_letter) as doc:
            assert doc[0].rect.width == pytest.approx(612.0, abs=0.5)
            assert doc[0].rect.height == pytest.approx(792.0, abs=0.5)
            if SYSTEM_TTF_CANDIDATE.is_file():
                font_names = " ".join(str(f[3]) for f in doc[0].get_fonts(full=True)).lower()
                assert "dejavu serif" in font_names or "dejavuserif" in font_names

    @pytest.mark.parametrize("template_name", ["letter", "srinath"])
    def test_scenario_5_cover_letter_renders_clean_1_page_pdf(
        self, tmp_path: Path, examples_dir: Path, template_name: str
    ) -> None:
        out_pdf = tmp_path / f"letter-{template_name}.pdf"
        res = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-letter.md"),
                "--template",
                template_name,
                "--out",
                str(out_pdf),
            ],
            cwd=tmp_path,
        )
        assert res.returncode == 0
        assert f"Wrote {out_pdf} (1 page)" in res.stdout
        assert "Warning:" not in res.stdout

        pages, text = _pdf_full_text(out_pdf)
        assert pages == 1
        for expected in (
            "Alex Morgan",
            "13 December 2026",
            "Hiring Manager",
            "Example Bank",
            "Application for Senior Data Engineer",
            "Dear Hiring Manager,",
            "reliable, well-governed data",
            "Yours faithfully,",
        ):
            assert expected in text

        # Verify Closing stays on separate lines in extracted PDF text
        assert "Yours faithfully,\nAlex Morgan" in text

    def test_scenario_6_long_content_warns_non_blocking_with_zero_truncation(
        self, tmp_path: Path
    ) -> None:
        lines = [
            "# Alex Morgan",
            "Principal Data Engineer",
            "",
            "alex@example.com | Singapore",
            "",
            "## Career History",
        ]
        for idx in range(1, 28):
            lines.append(f"### Engineering Lead Role {idx} | Example Organisation {idx} | 2020 to 2025 | Singapore")
            lines.append(
                f"- Delivered end-to-end governed data platform initiative number {idx} across multiple regions "
                "with strict quality checks, automated lineage verification, and resilient scheduling."
            )
            lines.append(
                f"- Mentored cross-functional engineers on reliability standard {idx} and measurable SLA gains."
            )
            lines.append("")
        lines.append("## Final Verification")
        lines.append("- FINAL_NON_TRUNCATED_SENTINEL_MARKER_999")

        long_md = tmp_path / "long-cv.md"
        long_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
        out_pdf = tmp_path / "long-cv.pdf"

        res = run_cli_subprocess(
            [str(long_md), "--template", "modern", "--page-target", "2", "--out", str(out_pdf)],
            cwd=tmp_path,
        )
        assert res.returncode == 0
        assert out_pdf.is_file()
        assert out_pdf.with_suffix(".html").is_file()

        pages, text = _pdf_full_text(out_pdf)
        assert pages >= 3
        assert f"Wrote {out_pdf} ({pages} pages)" in res.stdout
        assert f"Warning: page count {pages} exceeds target 2. Full content rendered." in res.stdout
        assert "FINAL_NON_TRUNCATED_SENTINEL_MARKER_999" in text

    def test_scenarios_7_and_8_malformed_input_and_missing_resources_write_zero_files(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        # Scenario 7: malformed Markdown
        bad_md = tmp_path / "bad.md"
        bad_md.write_text("# Alex Morgan\n\n## Experience\n### OnlyTitle\n", encoding="utf-8")
        out_pdf_7 = tmp_path / "out7.pdf"
        r7 = run_cli_subprocess([str(bad_md), "--out", str(out_pdf_7)], cwd=tmp_path)
        assert r7.returncode == 2
        assert f"{bad_md}:4:" in r7.stderr
        assert not out_pdf_7.exists()
        assert not out_pdf_7.with_suffix(".html").exists()

        # Scenario 8a: missing config file
        out_pdf_8a = tmp_path / "out8a.pdf"
        r8a = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-cv.md"),
                "--config",
                str(tmp_path / "no-such.yaml"),
                "--out",
                str(out_pdf_8a),
            ],
            cwd=tmp_path,
        )
        assert r8a.returncode == 2
        assert not out_pdf_8a.exists()
        assert not out_pdf_8a.with_suffix(".html").exists()

        # Scenario 8b: missing template
        out_pdf_8b = tmp_path / "out8b.pdf"
        r8b = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-cv.md"),
                "--template",
                "nonexistent_tpl",
                "--out",
                str(out_pdf_8b),
            ],
            cwd=tmp_path,
        )
        assert r8b.returncode == 2
        assert not out_pdf_8b.exists()
        assert not out_pdf_8b.with_suffix(".html").exists()

    def test_scenario_9_check_writes_neither_html_nor_pdf(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        res = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-cv.md"),
                "--config",
                str(examples_dir / "variant.yaml"),
                "--check",
            ],
            cwd=tmp_path,
        )
        assert res.returncode == 0
        assert "Valid." in res.stdout
        assert "Template: modern." in res.stdout
        assert "No files written." in res.stdout
        assert list(tmp_path.iterdir()) == []

    def test_scenario_10_unfamiliar_content_and_unicode_renders_to_pdf(
        self, tmp_path: Path
    ) -> None:
        md = tmp_path / "marine.md"
        md.write_text(
            "# Dr. Priya Nair\n"
            "Marine Biologist & Acoustic Researcher\n"
            "\n"
            "priya@example.org | Łódź & Zürich\n"
            "\n"
            "## Research Expeditions\n"
            "### Chief Scientist | Southern Ocean Institute | 2023 to Present | Hobart\n"
            "- Deployed autonomous hydrophone arrays across *sub-Antarctic* transects.\n"
            "\n"
            "## Peer-Reviewed Publications\n"
            "### Acoustic Ecology of Pelagic Species | 2024\n"
            "- Published in Journal of Example Marine Science.\n",
            encoding="utf-8",
        )
        out_pdf = tmp_path / "marine.pdf"
        res = run_cli_subprocess(
            [str(md), "--template", "classic", "--out", str(out_pdf)],
            cwd=tmp_path,
        )
        assert res.returncode == 0
        pages, text = _pdf_full_text(out_pdf)
        assert pages == 1
        for expected in (
            "Dr. Priya Nair",
            "Marine Biologist & Acoustic Researcher",
            "Research Expeditions",
            "Chief Scientist",
            "Southern Ocean Institute",
            "Peer-Reviewed Publications",
            "Acoustic Ecology of Pelagic Species",
        ):
            assert expected in text

    def test_cli_pdf_byte_identical_determinism_across_repeated_runs(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        pdf_a = tmp_path / "run_a.pdf"
        pdf_b = tmp_path / "run_b.pdf"
        for out_path in (pdf_a, pdf_b):
            res = run_cli_subprocess(
                [
                    str(examples_dir / "alex-morgan-hybrid-cv.md"),
                    "--template",
                    "srinath",
                    "--out",
                    str(out_path),
                ],
                cwd=tmp_path,
            )
            assert res.returncode == 0
        assert pdf_a.read_bytes() == pdf_b.read_bytes()
        assert pdf_a.with_suffix(".html").read_bytes() == pdf_b.with_suffix(".html").read_bytes()
