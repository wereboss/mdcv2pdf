"""Comprehensive validation tests covering every error case in spec.md Section 6.

Every invalid case is verified to:
- Exit with code 2
- Emit a located plain-language diagnostic (`file:line: message` or `file: message`) on stderr
- Write ZERO output files.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from mdcv2pdf.cli import main


def _run_expect_exit_2(
    args: list[str],
    out_file: Path,
    capsys: pytest.CaptureFixture[str],
) -> str:
    """Invoke CLI expecting exit code 2, non-empty stderr, and zero output file created."""
    exit_code = main([*args, "--html-only", "--out", str(out_file)])
    captured = capsys.readouterr()
    assert exit_code == 2, f"Expected exit 2, got {exit_code}. stdout={captured.out!r} stderr={captured.err!r}"
    assert captured.err.strip() != ""
    assert not out_file.exists(), f"Output file {out_file} must not be created on validation error"
    return captured.err.strip()


class TestFileAndFrontmatterValidation:
    def test_missing_input_file(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        missing = tmp_path / "does-not-exist.md"
        out_file = tmp_path / "out.html"
        err = _run_expect_exit_2([str(missing)], out_file, capsys)
        assert str(missing) in err
        assert "not found" in err.lower()

    def test_directory_as_input_file(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        out_file = tmp_path / "out.html"
        err = _run_expect_exit_2([str(tmp_path)], out_file, capsys)
        assert "directory" in err.lower()

    def test_invalid_utf8_input_file(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        bad = tmp_path / "bad_utf8.md"
        bad.write_bytes(b"\xff\xfe# Alex Morgan\n")
        out_file = tmp_path / "out.html"
        err = _run_expect_exit_2([str(bad)], out_file, capsys)
        assert f"{bad}:1:" in err
        assert "utf-8" in err.lower()

    def test_unclosed_yaml_frontmatter(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        md = tmp_path / "unclosed.md"
        md.write_text("---\ntemplate: classic\n# Alex Morgan\n\n## Summary\nHi\n", encoding="utf-8")
        err = _run_expect_exit_2([str(md)], tmp_path / "out.html", capsys)
        assert f"{md}:1:" in err

    def test_malformed_yaml_frontmatter(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        md = tmp_path / "bad_yaml.md"
        md.write_text("---\ntemplate: classic\nbad: [1, 2\n---\n# Alex Morgan\n\n## Summary\nHi\n", encoding="utf-8")
        err = _run_expect_exit_2([str(md)], tmp_path / "out.html", capsys)
        assert str(md) in err
        assert "frontmatter" in err.lower()

    def test_non_mapping_yaml_frontmatter(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        md = tmp_path / "scalar_yaml.md"
        md.write_text("---\njust a string\n---\n# Alex Morgan\n\n## Summary\nHi\n", encoding="utf-8")
        err = _run_expect_exit_2([str(md)], tmp_path / "out.html", capsys)
        assert f"{md}:1:" in err


class TestMarkdownStructureValidation:
    @pytest.mark.parametrize(
        ("content", "expected_line", "expected_substr"),
        [
            # Empty document / missing H1
            ("\n\n", 1, "# Name"),
            # Content before H1
            ("Some intro text\n# Alex Morgan\n\n## Summary\nHi\n", 1, "# Name"),
            # ## before H1
            ("## Summary\nHi\n", 1, "# Name"),
            # Empty H1
            ("#   \n\n## Summary\nHi\n", 1, "empty"),
            # Duplicate H1 before first ##
            ("# Alex Morgan\n# Second Name\n\n## Summary\nHi\n", 2, "multiple"),
            # Duplicate H1 inside ## section
            ("# Alex Morgan\n\n## Summary\nText\n# Second Name\n", 5, "multiple"),
            # No ## sections at all
            ("# Alex Morgan\nData Engineer\n", 1, "at least one '##'"),
            # Empty ## heading
            ("# Alex Morgan\n\n##   \nText\n", 3, "empty"),
            # Empty ### heading
            ("# Alex Morgan\n\n## Experience\n###   \n", 4, "empty"),
            # #### unsupported heading depth
            ("# Alex Morgan\n\n## Experience\n#### Too Deep\n", 4, "depth"),
            # ### before first ##
            ("# Alex Morgan\n### Role | 2024\n## Experience\nText\n", 2, "before first section"),
            # Form 1 < 2 pipe fields
            ("# Alex Morgan\n\n## Experience\n### Only Title\n", 4, "2 to 4"),
            # Form 1 > 4 pipe fields
            ("# Alex Morgan\n\n## Experience\n### A | B | C | D | E\n", 4, "too many"),
            # Form 1 empty title
            ("# Alex Morgan\n\n## Experience\n###  | Example Bank | 2024\n", 4, "title"),
            # Form 1 empty organisation
            ("# Alex Morgan\n\n## Experience\n### Engineer |  | 2024\n", 4, "organisation"),
            # Form 1 empty dates (3-field)
            ("# Alex Morgan\n\n## Experience\n### Engineer | Example Bank | \n", 4, "dates"),
            # Form 1 empty location (4-field)
            ("# Alex Morgan\n\n## Experience\n### Engineer | Example Bank | 2024 | \n", 4, "location"),
            # Empty bullet `-`
            ("# Alex Morgan\n\n## Summary\n-\n", 4, "empty bullet"),
            # Empty bullet `*   `
            ("# Alex Morgan\n\n## Summary\n*   \n", 4, "empty bullet"),
            # Malformed ## Metadata (missing colon)
            ("# Alex Morgan\n\n## Metadata\nNoColonHere\n", 4, "Key: Value"),
            # Malformed ## Metadata (empty value)
            ("# Alex Morgan\n\n## Metadata\nDate:   \n", 4, "Key: Value"),
            # Malformed ## Metadata (empty key)
            ("# Alex Morgan\n\n## Metadata\n: 13 December 2026\n", 4, "Key: Value"),
            # Unclosed inline code in bullet
            ("# Alex Morgan\n\n## Summary\n- Bad `code\n", 4, "unclosed inline code"),
            # Unclosed bold in paragraph
            ("# Alex Morgan\n\n## Summary\nBad **bold text\n", 4, "unclosed bold"),
            # Unclosed italic in bullet
            ("# Alex Morgan\n\n## Summary\n- Bad *italic text\n", 4, "unclosed italic"),
            # Unclosed link syntax
            ("# Alex Morgan\n\n## Summary\nSee [docs](https://example.com\n", 4, "unclosed link"),
            # Unsafe javascript: link scheme
            ("# Alex Morgan\n\n## Summary\nClick [here](javascript:alert(1)).\n", 4, "unsafe"),
        ],
    )
    def test_markdown_validation_errors(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        content: str,
        expected_line: int,
        expected_substr: str,
    ) -> None:
        md = tmp_path / "invalid.md"
        md.write_text(content, encoding="utf-8")
        out_file = tmp_path / "out.html"
        err = _run_expect_exit_2([str(md)], out_file, capsys)
        assert f"{md}:{expected_line}:" in err
        assert expected_substr.lower() in err.lower()


class TestConfigTemplateAndSemanticValidation:
    def _write_valid_cv(self, tmp_path: Path) -> Path:
        md = tmp_path / "valid.md"
        md.write_text("# Alex Morgan\n\n## Summary\nData engineer.\n", encoding="utf-8")
        return md

    def test_missing_config_file(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        md = self._write_valid_cv(tmp_path)
        missing_cfg = tmp_path / "missing.yaml"
        err = _run_expect_exit_2([str(md), "--config", str(missing_cfg)], tmp_path / "out.html", capsys)
        assert str(missing_cfg) in err
        assert "not found" in err.lower()

    def test_invalid_yaml_config_file(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        md = self._write_valid_cv(tmp_path)
        cfg = tmp_path / "bad.yaml"
        cfg.write_text("margins: [10mm\n", encoding="utf-8")
        err = _run_expect_exit_2([str(md), "--config", str(cfg)], tmp_path / "out.html", capsys)
        assert str(cfg) in err
        assert "yaml" in err.lower()

    def test_invalid_json_config_file(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        md = self._write_valid_cv(tmp_path)
        cfg = tmp_path / "bad.json"
        cfg.write_text('{"margins": "10mm",}', encoding="utf-8")
        err = _run_expect_exit_2([str(md), "--config", str(cfg)], tmp_path / "out.html", capsys)
        assert str(cfg) in err
        assert "json" in err.lower()

    def test_non_mapping_config_root(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        md = self._write_valid_cv(tmp_path)
        cfg = tmp_path / "list.yaml"
        cfg.write_text("- a\n- b\n", encoding="utf-8")
        err = _run_expect_exit_2([str(md), "--config", str(cfg)], tmp_path / "out.html", capsys)
        assert "mapping" in err.lower()

    def test_unknown_config_key_rejected_in_yaml_and_json(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        md = self._write_valid_cv(tmp_path)
        cfg_yaml = tmp_path / "typo.yaml"
        cfg_yaml.write_text("margns: 10mm\n", encoding="utf-8")
        err = _run_expect_exit_2([str(md), "--config", str(cfg_yaml)], tmp_path / "out.html", capsys)
        assert "unknown configuration key 'margns'" in err

        cfg_json = tmp_path / "typo.json"
        cfg_json.write_text('{"accent_colour": "#112233"}', encoding="utf-8")
        err2 = _run_expect_exit_2([str(md), "--config", str(cfg_json)], tmp_path / "out2.html", capsys)
        assert "unknown configuration key 'accent_colour'" in err2

    @pytest.mark.parametrize(
        ("cfg_yaml", "expected_substr"),
        [
            ('accent_color: "blue"\n', "accent_color"),
            ('accent_color: "#12345"\n', "accent_color"),
            ('margins: "-5mm"\n', "margins"),
            ('margins: "15vw"\n', "margins"),
            ("margins:\n  middle: 10mm\n", "margin side"),
            ('font_size: "0pt"\n', "font_size"),
            ('font_size: "large"\n', "font_size"),
            ("line_height: 0.5\n", "line_height"),
            ("line_height: 4.2\n", "line_height"),
            ("line_height: true\n", "line_height"),
            ('spacing: "huge"\n', "spacing"),
            ('spacing: "0pt"\n', "spacing"),
            ('footer: "invalid-mode"\n', "footer"),
            ('header: "   "\n', "header"),
            ('page_size: "A5"\n', "page_size"),
            ('page_size: "0mm x 297mm"\n', "page_size"),
            ("page_count_target: 0\n", "page_count_target"),
            ("page_count_target: -2\n", "page_count_target"),
            ("page_count_target: 1.5\n", "page_count_target"),
            ('font: "nonexistent-local-font.ttf"\n', "font file not found"),
            ('font: "nonexistent-local-font.otf"\n', "font file not found"),
        ],
    )
    def test_invalid_config_values(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        cfg_yaml: str,
        expected_substr: str,
    ) -> None:
        md = self._write_valid_cv(tmp_path)
        cfg = tmp_path / "invalid_cfg.yaml"
        cfg.write_text(cfg_yaml, encoding="utf-8")
        err = _run_expect_exit_2([str(md), "--config", str(cfg)], tmp_path / "out.html", capsys)
        assert expected_substr.lower() in err.lower()

    def test_invalid_frontmatter_config_reports_exact_file_line(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        md = tmp_path / "bad_fm_cfg.md"
        md.write_text(
            "---\n"
            "template: classic\n"
            "custom_tag: ok\n"
            "accent_color: not-a-hex\n"
            "---\n"
            "# Alex Morgan\n\n## Summary\nHi\n",
            encoding="utf-8",
        )
        err = _run_expect_exit_2([str(md)], tmp_path / "out.html", capsys)
        assert f"{md}:4:" in err
        assert "accent_color" in err

    def test_missing_template_and_invalid_templates_dir(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        md = self._write_valid_cv(tmp_path)
        err = _run_expect_exit_2([str(md), "--template", "no_such_template"], tmp_path / "out.html", capsys)
        assert "not found" in err.lower()

        missing_dir = tmp_path / "no_such_templates_dir"
        err2 = _run_expect_exit_2([str(md), "--templates-dir", str(missing_dir)], tmp_path / "out2.html", capsys)
        assert "templates directory not found" in err2.lower()

        # Directory exists, contains a subfolder WITHOUT template.html
        incomplete_dir = tmp_path / "incomplete_templates"
        (incomplete_dir / "broken_tpl").mkdir(parents=True)
        (incomplete_dir / "broken_tpl" / "defaults.yaml").write_text("font_size: 10pt\n", encoding="utf-8")
        err3 = _run_expect_exit_2(
            [str(md), "--templates-dir", str(incomplete_dir), "--template", "broken_tpl"],
            tmp_path / "out3.html",
            capsys,
        )
        assert "not found" in err3.lower()

    def test_letter_missing_or_empty_body_section(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # Missing ## Body
        no_body = tmp_path / "no_body.md"
        no_body.write_text("# Alex Morgan\n\n## Salutation\nDear Team,\n", encoding="utf-8")
        err = _run_expect_exit_2([str(no_body), "--template", "letter"], tmp_path / "out.html", capsys)
        assert f"{no_body}:1:" in err
        assert "## Body" in err

        # Empty ## Body
        empty_body = tmp_path / "empty_body.md"
        empty_body.write_text("# Alex Morgan\n\n## Body\n\n## Closing\nThanks,\nAlex\n", encoding="utf-8")
        err2 = _run_expect_exit_2([str(empty_body), "--template", "letter"], tmp_path / "out2.html", capsys)
        assert f"{empty_body}:1:" in err2
        assert "## Body" in err2

    def test_empty_filtered_sections_fails_exit_2(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        md = self._write_valid_cv(tmp_path)
        err = _run_expect_exit_2([str(md), "--include", "NonExistent"], tmp_path / "out.html", capsys)
        assert "no sections remain" in err.lower()

        err2 = _run_expect_exit_2([str(md), "--exclude", "summary"], tmp_path / "out2.html", capsys)
        assert "no sections remain" in err2.lower()
