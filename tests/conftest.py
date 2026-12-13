"""Shared pytest fixtures and helpers for mdcv2pdf test suite."""

from __future__ import annotations

import html as html_lib
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = REPO_ROOT / "templates"
EXAMPLES_DIR = REPO_ROOT / "examples"


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def templates_dir() -> Path:
    return TEMPLATES_DIR


@pytest.fixture(scope="session")
def examples_dir() -> Path:
    return EXAMPLES_DIR


@pytest.fixture
def sample_cv_md() -> str:
    """Generic CV Markdown fixture using Form 1 (2-, 3-, and 4-field) entries."""
    return (
        "# Alex Morgan\n"
        "Data Engineer\n"
        "\n"
        "alex@example.com | +65 9000 0000 | Singapore\n"
        "\n"
        "## Summary\n"
        "Hands-on engineer building reliable analytical platforms.\n"
        "\n"
        "## Experience\n"
        "### Data Engineering Lead | Example Bank | 2025 to Present | Singapore\n"
        "- Lead engineers delivering **regulated** data pipelines using `PySpark`.\n"
        "- Built monitoring across bronze, silver and gold\n"
        "  layers with automated alerts.\n"
        "\n"
        "### Senior Analyst | Example Corp | 2021 to 2025\n"
        "* Delivered quarterly reporting models ([docs](https://example.com/docs)).\n"
        "\n"
        "## Projects\n"
        "### Open Data Validator | 2024\n"
        "- Offline contract validator for *tabular* files.\n"
        "\n"
        "## Education\n"
        "### Bachelor of Engineering | Example University | 2019\n"
    )


@pytest.fixture
def sample_hybrid_cv_md() -> str:
    """Generic CV Markdown fixture mixing YAML frontmatter, Form 1, and Form 2 entries."""
    return (
        "---\n"
        "template: modern\n"
        "accent_color: \"#0b5345\"\n"
        "custom_meta: cohort-2026\n"
        "---\n"
        "# Jordan Rivera\n"
        "Principal Platform Engineer\n"
        "\n"
        "jordan@example.org  |  Remote\n"
        "\n"
        "## Experience\n"
        "**Example Systems — Principal Engineer** — 2024 to Present | Remote\n"
        "- Architected deterministic build pipelines.\n"
        "\n"
        "### Staff Engineer | Example Labs | 2020 to 2024 | Berlin\n"
        "- Maintained distributed storage services.\n"
        "\n"
        "## Advisory\n"
        "**Example Foundation — Technical Advisor**\n"
        "- Reviewed open specification drafts.\n"
    )


@pytest.fixture
def sample_letter_md() -> str:
    """Generic cover letter Markdown fixture."""
    return (
        "# Alex Morgan\n"
        "Data Engineer\n"
        "\n"
        "alex@example.com | +65 9000 0000 | Singapore\n"
        "\n"
        "## Metadata\n"
        "Date: 13 December 2026\n"
        "Recipient: Hiring Manager\n"
        "Organisation: Example Bank\n"
        "Address: 1 Example Way, Singapore\n"
        "Subject: Application for Senior Data Engineer\n"
        "Reference: REQ-402\n"
        "\n"
        "## Salutation\n"
        "Dear Hiring Manager,\n"
        "\n"
        "## Body\n"
        "I am applying for the Senior Data Engineer role. My work centres on\n"
        "reliable, well-governed data systems.\n"
        "\n"
        "I would welcome a discussion at your convenience.\n"
        "\n"
        "## Closing\n"
        "Yours faithfully,\n"
        "Alex Morgan\n"
    )


@pytest.fixture
def dummy_ttf_file(tmp_path: Path) -> Path:
    """Create a local dummy `.ttf` file for offline `@font-face` testing."""
    font_file = tmp_path / "CustomSans.ttf"
    font_file.write_bytes(b"\x00\x01\x00\x00dummy-ttf-data")
    return font_file


def extract_body_html(full_html: str) -> str:
    """Return the inner HTML of `<body>...</body>`."""
    m = re.search(r"<body[^>]*>(.*)</body>", full_html, flags=re.DOTALL | re.IGNORECASE)
    assert m is not None, "Rendered HTML missing <body>...</body>"
    return m.group(1)


def extract_style_css(full_html: str) -> str:
    """Return the combined CSS content inside `<style>...</style>`."""
    styles = re.findall(r"<style[^>]*>(.*?)</style>", full_html, flags=re.DOTALL | re.IGNORECASE)
    return "\n".join(styles)


def strip_html_tags(fragment: str) -> str:
    """Strip HTML tags and unescape HTML entities to inspect visible text."""
    no_tags = re.sub(r"<[^>]+>", "", fragment)
    return html_lib.unescape(no_tags)


def run_cli_subprocess(
    args: list[str],
    *,
    cwd: Path,
) -> subprocess.CompletedProcess[str]:
    """Run `python -m mdcv2pdf` in a subprocess for end-to-end CLI verification."""
    return subprocess.run(
        [sys.executable, "-m", "mdcv2pdf", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )
