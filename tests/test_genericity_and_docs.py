"""Tests for strict genericity, unfamiliar content support, template neutrality, and living docs."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from mdcv2pdf.config import resolve_config
from mdcv2pdf.parser import parse_text
from mdcv2pdf.renderer import render_html
from mdcv2pdf.validator import validate_document
from conftest import extract_body_html


class TestUnfamiliarContentAndGenericity:
    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact", "srinath"])
    def test_unfamiliar_person_profession_and_section_names(self, template_name: str) -> None:
        md = (
            "# Dr. Priya Nair\n"
            "Marine Biologist & Acoustic Researcher\n"
            "\n"
            "priya@example.org | Hobart, Tasmania\n"
            "\n"
            "## Research Expeditions\n"
            "### Chief Scientist | Southern Ocean Institute | 2023 to Present | Hobart\n"
            "- Deployed autonomous hydrophone arrays across *sub-Antarctic* transects.\n"
            "\n"
            "**Pacific Marine Lab — Postdoctoral Fellow** — 2020 to 2023\n"
            "- Analysed bioacoustic telemetry using `SciPy`.\n"
            "\n"
            "## Peer-Reviewed Publications\n"
            "### Acoustic Ecology of Pelagic Species | 2024\n"
            "- Lead author in Journal of Example Marine Science.\n"
            "\n"
            "## Field Certifications\n"
            "Commercial Scientific Diver, Offshore Safety Certificate\n"
        )
        doc = parse_text(md, source_name="marine.md")
        cfg, tpl = resolve_config(document=doc, cli_overrides={"template": template_name})
        validated = validate_document(doc, cfg)
        rendered = render_html(validated, cfg, tpl)

        for expected in (
            "Dr. Priya Nair",
            "Marine Biologist &amp; Acoustic Researcher",
            "Research Expeditions",
            "Chief Scientist",
            "Southern Ocean Institute",
            "Hobart",
            "Pacific Marine Lab",
            "Postdoctoral Fellow",
            "Peer-Reviewed Publications",
            "Field Certifications",
            "Commercial Scientific Diver, Offshore Safety Certificate",
        ):
            assert expected in rendered

    def test_no_template_name_special_casing_in_src(self, repo_root: Path) -> None:
        src_dir = repo_root / "src" / "mdcv2pdf"
        for py_file in sorted(src_dir.glob("*.py")):
            text = py_file.read_text(encoding="utf-8").lower()
            assert "srinath" not in text, f"Personal template name hardcoded in {py_file.name}"

    @pytest.mark.parametrize("template_name", ["classic", "modern", "compact", "letter", "srinath"])
    def test_templates_contain_zero_hardcoded_personal_text_in_body(
        self, templates_dir: Path, template_name: str
    ) -> None:
        tpl_path = templates_dir / template_name / "template.html"
        raw = tpl_path.read_text(encoding="utf-8")
        body = extract_body_html(raw)
        # Strip Jinja expressions/statements and HTML tags -> zero hardcoded literal text should remain
        stripped = re.sub(r"\{\{.*?\}\}", "", body, flags=re.DOTALL)
        stripped = re.sub(r"\{%.*?%\}", "", stripped, flags=re.DOTALL)
        stripped = re.sub(r"<[^>]+>", "", stripped)
        assert stripped.strip() == "", (
            f"Template '{template_name}' contains hardcoded static text in <body>: {stripped.strip()!r}"
        )

    def test_zero_personal_email_domains_or_personal_references_in_generic_files(
        self, repo_root: Path
    ) -> None:
        """Verify src/, generic templates, examples/, README.md, FAQ.md contain only generic data."""
        files_to_scan: list[Path] = []
        files_to_scan.extend(sorted((repo_root / "src" / "mdcv2pdf").glob("*.py")))
        for generic_tpl in ("classic", "modern", "compact", "letter"):
            files_to_scan.extend(sorted((repo_root / "templates" / generic_tpl).glob("*")))
        files_to_scan.extend(sorted((repo_root / "examples").glob("*")))
        files_to_scan.extend(sorted((repo_root / "tests").glob("*.py")))
        files_to_scan.append(repo_root / "README.md")
        files_to_scan.append(repo_root / "FAQ.md")

        # Forbidden consumer personal email domains or personal profile URLs (checked via regex)
        personal_email_re = re.compile(r"@(gmail|yahoo|hotmail|outlook|icloud|protonmail)\.", re.IGNORECASE)
        linkedin_profile_re = re.compile(r"linkedin\.com/in/[a-z0-9-]+", re.IGNORECASE)

        for path in files_to_scan:
            text = path.read_text(encoding="utf-8")
            assert not personal_email_re.search(text), f"Personal email domain found in {path}"
            assert not linkedin_profile_re.search(text), f"Personal LinkedIn URL found in {path}"
            # Generic docs, examples, and generic templates must not reference the personal template name
            if path.parent.name != "tests":
                assert "srinath" not in text.lower(), f"Personal template name found in {path}"


class TestLivingDocumentationAndHygiene:
    def test_readme_contains_all_required_contract_sections(self, repo_root: Path) -> None:
        readme = repo_root / "README.md"
        assert readme.is_file()
        content = readme.read_text(encoding="utf-8")

        required_topics = [
            "Project Overview",
            "Installation & Setup",
            "Architecture Overview",
            "Markdown Convention",
            "Configuration Schema",
            "Templates Collection",
            "CLI Usage",
            "requirements.txt",
            "pip install",
            "--check",
            "--html-only",
            "--list-templates",
            "--templates-dir",
            "footer",
            "header",
        ]
        for topic in required_topics:
            assert topic in content, f"README.md missing required contract topic: {topic!r}"

    def test_faq_contains_all_required_contract_sections(self, repo_root: Path) -> None:
        faq = repo_root / "FAQ.md"
        assert faq.is_file()
        content = faq.read_text(encoding="utf-8")

        required_topics = [
            "Common Validation Errors",
            "Testing Procedures",
            "Current MVP Limitations",
            "pytest",
            "Stage 2",
            "Stage 3",
            "Stage 4",
            "frontmatter",
            "Form 2",
        ]
        for topic in required_topics:
            assert topic in content, f"FAQ.md missing required contract topic: {topic!r}"

    def test_mvp2_documentation_extensions_present(self, repo_root: Path) -> None:
        readme = (repo_root / "README.md").read_text(encoding="utf-8")
        for topic in (
            "PyMuPDF",
            "pdf_backend",
            "Warning: page count",
            "byte-identical",
            "Stage 2",
        ):
            assert topic in readme, f"README.md missing MVP 2 topic: {topic!r}"

        faq = (repo_root / "FAQ.md").read_text(encoding="utf-8")
        for topic in (
            "page margins exceed",
            "Warning: page count",
            "weasyprint",
            "pymupdf",
            "Stage 2",
        ):
            assert topic in faq, f"FAQ.md missing MVP 2 topic: {topic!r}"

    def test_gitignore_excludes_required_secret_runtime_and_build_patterns(
        self, repo_root: Path
    ) -> None:
        gitignore = repo_root / ".gitignore"
        assert gitignore.is_file()
        lines = {line.strip() for line in gitignore.read_text(encoding="utf-8").splitlines()}
        for required in (
            ".env",
            "*.pem",
            "*.key",
            ".gemini/",
            "global_agents/",
            "__pycache__/",
            ".pytest_cache/",
            ".venv/",
            "out/",
        ):
            assert required in lines, f".gitignore missing required entry: {required!r}"
