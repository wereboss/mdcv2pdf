"""End-to-end CLI tests (`cv2pdf` / `python -m mdcv2pdf`) including worked examples."""

from __future__ import annotations

from pathlib import Path

from mdcv2pdf.cli import main
from conftest import run_cli_subprocess


class TestCliEndToEnd:
    def test_list_templates_subprocess_exits_0_and_lists_all_five(self, tmp_path: Path) -> None:
        res = run_cli_subprocess(["--list-templates"], cwd=tmp_path)
        assert res.returncode == 0
        for tpl in ("classic", "modern", "compact", "letter", "srinath"):
            assert tpl in res.stdout

    def test_check_exits_0_and_writes_zero_files(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        before = set(tmp_path.iterdir())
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
        assert "Selected Achievements, Core Stack, Experience, Education" in res.stdout
        assert "No files written." in res.stdout
        assert set(tmp_path.iterdir()) == before

    def test_html_only_default_path_config_output_and_explicit_out(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        # 1. Default output path: <cwd>/<stem>.html
        res1 = run_cli_subprocess(
            [str(examples_dir / "alex-morgan-cv.md"), "--html-only"],
            cwd=tmp_path,
        )
        assert res1.returncode == 0
        default_html = tmp_path / "alex-morgan-cv.html"
        assert default_html.is_file()
        assert "Wrote" in res1.stdout
        assert "Alex Morgan" in default_html.read_text(encoding="utf-8")

        # 2. Config output (`out/alex-morgan-cv.pdf` -> `out/alex-morgan-cv.html`)
        res2 = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-cv.md"),
                "--config",
                str(examples_dir / "variant.yaml"),
                "--html-only",
            ],
            cwd=tmp_path,
        )
        assert res2.returncode == 0
        cfg_html = tmp_path / "out" / "alex-morgan-cv.html"
        assert cfg_html.is_file()
        assert not (tmp_path / "out" / "alex-morgan-cv.pdf").exists()

        # 3. Explicit --out nested path
        custom_out = tmp_path / "nested" / "dir" / "custom.html"
        res3 = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-cv.md"),
                "--html-only",
                "--out",
                str(custom_out),
            ],
            cwd=tmp_path,
        )
        assert res3.returncode == 0
        assert custom_out.is_file()
        assert str(custom_out) in res3.stdout

    def test_default_pdf_invocation_writes_html_and_pdf_and_exits_0(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        import pymupdf

        res = run_cli_subprocess([str(examples_dir / "alex-morgan-cv.md")], cwd=tmp_path)
        assert res.returncode == 0
        assert res.stderr == ""
        html_file = tmp_path / "alex-morgan-cv.html"
        pdf_file = tmp_path / "alex-morgan-cv.pdf"
        assert html_file.is_file()
        assert pdf_file.is_file()
        assert "Wrote alex-morgan-cv.html" in res.stdout
        assert "Wrote alex-morgan-cv.pdf (1 page)" in res.stdout
        with pymupdf.open(pdf_file) as doc:
            assert doc.page_count == 1
            text = doc[0].get_text()
            assert "Alex Morgan" in text
            assert "Data Engineering Lead" in text

    def test_version_reports_0_3_0(self, tmp_path: Path) -> None:
        res = run_cli_subprocess(["--version"], cwd=tmp_path)
        assert res.returncode == 0
        assert "cv2pdf 0.3.0" in res.stdout

    def test_default_pdf_invocation_still_exits_2_on_malformed_input(self, tmp_path: Path) -> None:
        bad = tmp_path / "broken.md"
        bad.write_text("# Alex Morgan\n\n## Experience\n### OnlyOneField\n", encoding="utf-8")
        res = run_cli_subprocess([str(bad)], cwd=tmp_path)
        assert res.returncode == 2
        assert f"{bad}:4:" in res.stderr
        assert set(tmp_path.iterdir()) == {bad}

    def test_tui_flag_exits_2_with_stage_4_notice(self, tmp_path: Path) -> None:
        res = run_cli_subprocess(["--tui"], cwd=tmp_path)
        assert res.returncode == 2
        assert "stage 4" in res.stderr.lower()
        assert list(tmp_path.iterdir()) == []

    def test_missing_required_input_exits_2(self, tmp_path: Path) -> None:
        res = run_cli_subprocess([], cwd=tmp_path)
        assert res.returncode == 2
        assert "input" in res.stderr.lower()

    def test_invalid_cli_flag_values_exit_2(self, tmp_path: Path, examples_dir: Path) -> None:
        cv = str(examples_dir / "alex-morgan-cv.md")
        assert main([cv, "--check", "--line-height", "not-a-float"]) == 2
        assert main([cv, "--check", "--page-target", "not-an-int"]) == 2
        assert main([cv, "--check", "--include", " , , "]) == 2

    def test_all_worked_examples_validate_and_render_cleanly(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        # 1. alex-morgan-cv.md + variant.yaml
        out_cv = tmp_path / "cv.html"
        r1 = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-cv.md"),
                "--config",
                str(examples_dir / "variant.yaml"),
                "--html-only",
                "--out",
                str(out_cv),
            ],
            cwd=tmp_path,
        )
        assert r1.returncode == 0
        assert "Data Engineering Lead" in out_cv.read_text(encoding="utf-8")

        # 2. alex-morgan-hybrid-cv.md (frontmatter + Form 1 + Form 2)
        out_hybrid = tmp_path / "hybrid.html"
        r2 = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-hybrid-cv.md"),
                "--html-only",
                "--out",
                str(out_hybrid),
            ],
            cwd=tmp_path,
        )
        assert r2.returncode == 0
        hybrid_text = out_hybrid.read_text(encoding="utf-8")
        assert "Example Bank, Singapore" in hybrid_text
        assert "Example Fintech" in hybrid_text
        assert "Open Data Quality CLI" in hybrid_text

        # 3. alex-morgan-letter.md with --template letter
        out_letter = tmp_path / "letter.html"
        r3 = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-letter.md"),
                "--template",
                "letter",
                "--html-only",
                "--out",
                str(out_letter),
            ],
            cwd=tmp_path,
        )
        assert r3.returncode == 0
        letter_text = out_letter.read_text(encoding="utf-8")
        assert "Dear Hiring Manager," in letter_text
        assert "Yours faithfully,<br>Alex Morgan" in letter_text

    def test_cli_determinism_across_repeated_html_only_runs(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        out_a = tmp_path / "run_a.html"
        out_b = tmp_path / "run_b.html"
        for out_path in (out_a, out_b):
            res = run_cli_subprocess(
                [
                    str(examples_dir / "alex-morgan-hybrid-cv.md"),
                    "--html-only",
                    "--out",
                    str(out_path),
                ],
                cwd=tmp_path,
            )
            assert res.returncode == 0
        assert out_a.read_bytes() == out_b.read_bytes()

    def test_broken_custom_template_exits_3_and_writes_zero_files(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        bad_tpl_dir = tmp_path / "bad_templates"
        (bad_tpl_dir / "broken").mkdir(parents=True)
        (bad_tpl_dir / "broken" / "template.html").write_text(
            "<!DOCTYPE html><html><body>{% if unclosed %}</body></html>",
            encoding="utf-8",
        )
        out_html = tmp_path / "should_not_exist.html"
        res = run_cli_subprocess(
            [
                str(examples_dir / "alex-morgan-cv.md"),
                "--templates-dir",
                str(bad_tpl_dir),
                "--template",
                "broken",
                "--html-only",
                "--out",
                str(out_html),
            ],
            cwd=tmp_path,
        )
        assert res.returncode == 3
        assert "failed to render template" in res.stderr.lower()
        assert not out_html.exists()
