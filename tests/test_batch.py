"""Comprehensive MVP 3 (v0.3.0) tests for Quick Batch Handling: wildcards, folders & output routing."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pymupdf
import pytest

import mdcv2pdf
from conftest import run_cli_subprocess
from mdcv2pdf import (
    BatchItemResult,
    BatchJob,
    BatchSummary,
    ResolvedInputs,
    ValidationError,
    resolve_input_paths,
    run_batch,
)
from mdcv2pdf.cli import main
from mdcv2pdf.config import resolve_config
from mdcv2pdf.parser import parse_text
from mdcv2pdf.pdf_renderer import PdfOutput
from mdcv2pdf.pipeline import (
    render_document_html,
    render_document_pdf,
    resolve_html_output_path,
    resolve_pdf_output_paths,
)


def _make_cv(name: str, role: str, org: str, *, frontmatter: str = "") -> str:
    """Build a valid generic CV Markdown document with optional YAML frontmatter."""
    fm = f"---\n{frontmatter.strip()}\n---\n" if frontmatter.strip() else ""
    return (
        f"{fm}"
        f"# {name}\n"
        f"{role}\n\n"
        f"{name.lower().replace(' ', '.')}@example.com | Singapore\n\n"
        f"## Experience\n"
        f"### {role} | {org} | 2023 to Present\n"
        f"- Delivered reliable analytical workflows for {org}.\n\n"
        f"## Education\n"
        f"### Bachelor of Science | Example University | 2020\n"
    )


def _make_two_page_cv(name: str = "Alex Morgan") -> str:
    """Build a valid generic CV guaranteed to exceed 1 page so --page-target 1 warns."""
    blocks = [
        f"# {name}",
        "Principal Data Engineer",
        "",
        "alex@example.com | +65 9000 0000 | Singapore",
        "",
        "## Experience",
    ]
    for idx in range(1, 16):
        blocks.append(f"### Data Role {idx} | Example Corp {idx} | {2010 + (idx % 15)} to Present")
        for b in range(1, 5):
            blocks.append(
                f"- Delivered deterministic data pipeline milestone {idx}.{b} with "
                f"comprehensive automated quality gates and offline audit reporting."
            )
        blocks.append("")
    return "\n".join(blocks) + "\n"


def _make_letter(name: str = "Jordan Rivera", *, frontmatter: str = "template: letter") -> str:
    """Build a valid generic cover letter Markdown document."""
    fm = f"---\n{frontmatter.strip()}\n---\n" if frontmatter.strip() else ""
    return (
        f"{fm}"
        f"# {name}\n"
        f"Staff Systems Engineer\n\n"
        f"jordan@example.org | Remote\n\n"
        f"## Metadata\n"
        f"Date: 15 December 2026\n"
        f"Recipient: Hiring Committee\n"
        f"Organisation: Example Bank\n"
        f"Subject: Application for Principal Engineer\n\n"
        f"## Salutation\n"
        f"Dear Hiring Committee,\n\n"
        f"## Body\n"
        f"I am writing to express my interest in the Principal Engineer role at Example Bank.\n\n"
        f"## Closing\n"
        f"Sincerely,\n"
        f"{name}\n"
    )


class TestVersionExportsAndPackagingContinuity:
    def test_version_and_public_batch_exports(self) -> None:
        assert mdcv2pdf.__version__ == "0.3.0"
        for symbol in (
            "ResolvedInputs",
            "resolve_input_paths",
            "BatchJob",
            "BatchItemResult",
            "BatchSummary",
            "run_batch",
        ):
            assert symbol in mdcv2pdf.__all__
            assert hasattr(mdcv2pdf, symbol)

    def test_packaging_files_bumped_to_0_3_0_without_new_dependencies(
        self, repo_root: Path
    ) -> None:
        pyproject = (repo_root / "pyproject.toml").read_text(encoding="utf-8")
        setup_py = (repo_root / "setup.py").read_text(encoding="utf-8")
        requirements = (repo_root / "requirements.txt").read_text(encoding="utf-8")

        assert 'version = "0.3.0"' in pyproject
        assert 'version="0.3.0"' in setup_py
        assert "BuildPyWithTemplates" in setup_py
        assert 'cmdclass={"build_py": BuildPyWithTemplates}' in setup_py

        for pkg in ("Jinja2==3.1.6", "MarkupSafe==3.0.4", "PyYAML==6.0.4", "PyMuPDF==1.28.2"):
            assert pkg in pyproject
            assert pkg in setup_py
            assert pkg in requirements
        assert "textual" not in requirements.lower()
        assert "weasyprint" not in requirements.lower()

        for asset in (
            "MANIFEST.in",
            "install.sh",
            "launch.sh",
            "launch.bat",
            "launch.ps1",
            "scripts/package_dist.py",
        ):
            assert (repo_root / asset).is_file(), f"Missing packaging asset: {asset}"

    def test_docs_document_mvp3_batch_features_and_preserve_prior_contracts(
        self, repo_root: Path
    ) -> None:
        readme = (repo_root / "README.md").read_text(encoding="utf-8")
        for topic in (
            "v0.3.0",
            "Quick Batch Handling",
            "resolve_input_paths",
            "run_batch",
            "--out-dir",
            "Batch Conversion",
            "Changing Fonts via CLI",
            "omit `template:`",
            "mdcv2pdf-0.3.0-py3-none-any.whl",
        ):
            assert topic in readme, f"README.md missing MVP 3 topic: {topic!r}"

        faq = (repo_root / "FAQ.md").read_text(encoding="utf-8")
        for topic in (
            "v0.3.0",
            "--out-dir",
            "collides with",
            "omit `template:`",
            "Stage 2",
            "Stage 3",
            "Stage 4",
            "weasyprint",
            "pymupdf",
            "Warning: page count",
            "page margins exceed",
        ):
            assert topic in faq, f"FAQ.md missing MVP 3 / preserved topic: {topic!r}"


class TestResolveInputPaths:
    def test_empty_sequence_and_empty_string_raise_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="missing required INPUT"):
            resolve_input_paths([])
        with pytest.raises(ValidationError, match="cannot be empty"):
            resolve_input_paths([""])

    def test_single_explicit_file_sets_batch_mode_false(self, tmp_path: Path) -> None:
        cv = tmp_path / "alex.md"
        cv.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")

        resolved = resolve_input_paths([str(cv)])
        assert isinstance(resolved, ResolvedInputs)
        assert resolved.is_batch_mode is False
        assert resolved.files == (cv,)

    def test_multiple_explicit_files_preserve_order_and_enable_batch_mode(
        self, tmp_path: Path
    ) -> None:
        z_file = tmp_path / "z.md"
        a_file = tmp_path / "a.md"
        z_file.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")
        a_file.write_text(_make_cv("Jordan Rivera", "Architect", "Example Corp"), encoding="utf-8")

        resolved = resolve_input_paths([str(z_file), str(a_file)])
        assert resolved.is_batch_mode is True
        assert resolved.files == (z_file, a_file)

    def test_directory_scans_direct_non_hidden_md_case_insensitive_sorted(
        self, tmp_path: Path
    ) -> None:
        folder = tmp_path / "applications"
        folder.mkdir()
        (folder / "b-cv.md").write_text("# B\n", encoding="utf-8")
        (folder / "a-cv.MD").write_text("# A\n", encoding="utf-8")
        (folder / ".hidden.md").write_text("# Hidden\n", encoding="utf-8")
        (folder / "variant.yaml").write_text("template: modern\n", encoding="utf-8")
        (folder / "notes.txt").write_text("notes\n", encoding="utf-8")
        (folder / "old.pdf").write_bytes(b"%PDF-1.4")
        nested = folder / "nested"
        nested.mkdir()
        (nested / "deep.md").write_text("# Deep\n", encoding="utf-8")

        resolved = resolve_input_paths([str(folder)])
        assert resolved.is_batch_mode is True
        assert [p.name for p in resolved.files] == ["a-cv.MD", "b-cv.md"]

    def test_directory_with_single_md_still_triggers_batch_mode(self, tmp_path: Path) -> None:
        folder = tmp_path / "single_dir"
        folder.mkdir()
        only_cv = folder / "only.md"
        only_cv.write_text("# Alex Morgan\n", encoding="utf-8")

        resolved = resolve_input_paths([str(folder)])
        assert resolved.is_batch_mode is True
        assert resolved.files == (only_cv,)

    def test_empty_or_non_md_only_directory_raises_validation_error(self, tmp_path: Path) -> None:
        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()
        with pytest.raises(ValidationError, match="no Markdown \\(\\.md\\) files found in directory"):
            resolve_input_paths([str(empty_dir)])

        noise_dir = tmp_path / "noise"
        noise_dir.mkdir()
        (noise_dir / "readme.txt").write_text("text", encoding="utf-8")
        (noise_dir / ".secret.md").write_text("# Hidden", encoding="utf-8")
        sub = noise_dir / "sub"
        sub.mkdir()
        (sub / "nested.md").write_text("# Nested", encoding="utf-8")
        with pytest.raises(ValidationError, match="no Markdown \\(\\.md\\) files found in directory"):
            resolve_input_paths([str(noise_dir)])

    def test_missing_directory_with_trailing_separator_raises_validation_error(
        self, tmp_path: Path
    ) -> None:
        missing_slash = f"{tmp_path / 'missing_dir'}/"
        with pytest.raises(ValidationError, match="directory not found"):
            resolve_input_paths([missing_slash])

        missing_backslash = f"{tmp_path / 'missing_dir'}\\"
        with pytest.raises(ValidationError, match="directory not found"):
            resolve_input_paths([missing_backslash])

    def test_literal_file_and_dir_with_glob_chars_checked_before_glob_expansion(
        self, tmp_path: Path
    ) -> None:
        weird_file = tmp_path / "cv[1].md"
        weird_file.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")
        resolved_file = resolve_input_paths([str(weird_file)])
        assert resolved_file.is_batch_mode is False
        assert resolved_file.files == (weird_file,)

        weird_dir = tmp_path / "apps[2026]"
        weird_dir.mkdir()
        inner = weird_dir / "role.md"
        inner.write_text("# Alex Morgan\n", encoding="utf-8")
        resolved_dir = resolve_input_paths([str(weird_dir)])
        assert resolved_dir.is_batch_mode is True
        assert resolved_dir.files == (inner,)

    def test_glob_patterns_single_level_recursive_and_unmatched(self, tmp_path: Path) -> None:
        tree = tmp_path / "tree"
        (tree / "a").mkdir(parents=True)
        (tree / "b").mkdir(parents=True)
        (tree / "dir_named_like.md").mkdir()  # directory matching *.md must be skipped
        f1 = tree / "a" / "one.md"
        f2 = tree / "b" / "two.md"
        f1.write_text("# One\n", encoding="utf-8")
        f2.write_text("# Two\n", encoding="utf-8")

        # Single-match glob still sets is_batch_mode=True
        single_glob = resolve_input_paths([str(tree / "a" / "*.md")])
        assert single_glob.is_batch_mode is True
        assert single_glob.files == (f1,)

        # Recursive glob returns sorted regular files only
        rec_glob = resolve_input_paths([str(tree / "**" / "*.md")])
        assert rec_glob.is_batch_mode is True
        assert rec_glob.files == tuple(sorted([f1, f2], key=lambda p: str(p)))

        # Unmatched glob raises ValidationError
        with pytest.raises(ValidationError, match="no Markdown files matched pattern"):
            resolve_input_paths([str(tree / "*.nope")])

    def test_deduplication_preserves_first_seen_order(self, tmp_path: Path) -> None:
        folder = tmp_path / "apps"
        folder.mkdir()
        f1 = folder / "alpha.md"
        f2 = folder / "beta.md"
        f1.write_text("# Alpha\n", encoding="utf-8")
        f2.write_text("# Beta\n", encoding="utf-8")

        resolved = resolve_input_paths([str(folder), str(f1), str(folder / "." / "beta.md")])
        assert resolved.is_batch_mode is True
        assert resolved.files == (f1, f2)

    def test_safe_filesystem_probing_guards_control_chars_and_huge_paths(self) -> None:
        huge_glob = "*" + ("a" * 5000)
        with pytest.raises(ValidationError, match="no Markdown files matched pattern"):
            resolve_input_paths([huge_glob])

        nul_glob = "foo*\x00bar"
        with pytest.raises(ValidationError, match="no Markdown files matched pattern"):
            resolve_input_paths([nul_glob])

        newline_dir = "nonexistent\npath/"
        with pytest.raises(ValidationError, match="directory not found"):
            resolve_input_paths([newline_dir])


class TestOutputPathResolution:
    def test_resolve_output_paths_precedence_and_mutual_exclusion(self, tmp_path: Path) -> None:
        doc = parse_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), source_name="cv.md")
        cfg, _ = resolve_config(document=doc, config_data={"output": "from_cfg/custom.pdf"})
        src = tmp_path / "src_folder" / "cv.md"

        # Mutual exclusion
        with pytest.raises(ValidationError, match="cannot be used together"):
            resolve_html_output_path(src, cfg, out_path=Path("a.html"), out_dir=Path("out"))
        with pytest.raises(ValidationError, match="cannot be used together"):
            resolve_pdf_output_paths(src, cfg, out_path=Path("a.pdf"), out_dir=Path("out"))
        with pytest.raises(ValidationError, match="cannot be used together"):
            render_document_html(src, out_path=Path("a.html"), out_dir=Path("out"), write=False)
        with pytest.raises(ValidationError, match="cannot be used together"):
            render_document_pdf(src, out_path=Path("a.pdf"), out_dir=Path("out"), write=False)

        # out_dir overrides config.output
        assert resolve_html_output_path(src, cfg, out_dir=tmp_path / "dest") == (
            tmp_path / "dest" / "cv.html"
        )
        assert resolve_pdf_output_paths(src, cfg, out_dir=tmp_path / "dest") == (
            tmp_path / "dest" / "cv.html",
            tmp_path / "dest" / "cv.pdf",
        )

        # use_source_dir overrides config.output
        assert resolve_html_output_path(src, cfg, use_source_dir=True) == (
            src.parent / "cv.html"
        )
        assert resolve_pdf_output_paths(src, cfg, use_source_dir=True) == (
            src.parent / "cv.html",
            src.parent / "cv.pdf",
        )

        # Default single-file fallback honours config.output
        assert resolve_html_output_path(src, cfg) == Path("from_cfg/custom.html")
        assert resolve_pdf_output_paths(src, cfg) == (
            Path("from_cfg/custom.html"),
            Path("from_cfg/custom.pdf"),
        )


class TestCliBatchFolderAndWildcardInput:
    def test_folder_input_default_writes_alongside_source_and_ignores_non_md_and_nested(
        self, tmp_path: Path
    ) -> None:
        apps = tmp_path / "applications"
        apps.mkdir()
        (apps / "alex.md").write_text(
            _make_cv("Alex Morgan", "Data Engineer", "Example Bank"), encoding="utf-8"
        )
        (apps / "jordan.MD").write_text(
            _make_cv("Jordan Rivera", "Platform Engineer", "Example Corp"), encoding="utf-8"
        )
        (apps / ".hidden.md").write_text(
            _make_cv("Hidden Person", "Engineer", "Example Hidden"), encoding="utf-8"
        )
        (apps / "config.yaml").write_text("template: modern\n", encoding="utf-8")
        (apps / "notes.txt").write_text("do not touch\n", encoding="utf-8")
        (apps / "existing.pdf").write_bytes(b"%PDF-1.4")
        nested = apps / "nested"
        nested.mkdir()
        (nested / "nested.md").write_text(
            _make_cv("Nested Person", "Engineer", "Example Nested"), encoding="utf-8"
        )

        work_cwd = tmp_path / "runner_cwd"
        work_cwd.mkdir()

        res = run_cli_subprocess([str(apps)], cwd=work_cwd)
        assert res.returncode == 0
        assert res.stderr == ""

        # Outputs written directly inside applications/, NOT work_cwd
        assert list(work_cwd.iterdir()) == []
        for stem in ("alex", "jordan"):
            assert (apps / f"{stem}.html").is_file()
            pdf_path = apps / f"{stem}.pdf"
            assert pdf_path.is_file()
            with pymupdf.open(pdf_path) as doc:
                assert doc.page_count == 1

        # Ignored files produced zero outputs
        assert not (apps / ".hidden.html").exists()
        assert not (apps / ".hidden.pdf").exists()
        assert not (nested / "nested.html").exists()
        assert not (nested / "nested.pdf").exists()

        assert "Batch summary: 2/2 rendered (2 total pages), 0 warning(s), 0 failure(s)." in res.stdout

    def test_folder_with_single_md_triggers_batch_mode_and_overrides_config_output(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        apps = tmp_path / "one_doc_dir"
        apps.mkdir()
        cv_file = apps / "alex-morgan-cv.md"
        cv_file.write_text(
            (examples_dir / "alex-morgan-cv.md").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        work_cwd = tmp_path / "cwd"
        work_cwd.mkdir()

        # examples/variant.yaml defines `output: out/alex-morgan-cv.pdf`, which batch default must override
        res = run_cli_subprocess(
            [str(apps), "--config", str(examples_dir / "variant.yaml")],
            cwd=work_cwd,
        )
        assert res.returncode == 0
        assert (apps / "alex-morgan-cv.html").is_file()
        assert (apps / "alex-morgan-cv.pdf").is_file()
        assert not (work_cwd / "out").exists()
        assert "Batch summary: 1/1 rendered (1 total page), 0 warning(s), 0 failure(s)." in res.stdout

    def test_empty_folder_and_missing_trailing_slash_folder_fail_exit_2_zero_writes(
        self, tmp_path: Path
    ) -> None:
        empty = tmp_path / "empty_folder"
        empty.mkdir()
        (empty / ".hidden.md").write_text("# Hidden\n", encoding="utf-8")
        (empty / "readme.txt").write_text("hi\n", encoding="utf-8")

        res_empty = run_cli_subprocess([str(empty)], cwd=tmp_path)
        assert res_empty.returncode == 2
        assert "no markdown (.md) files found in directory" in res_empty.stderr.lower()
        assert set(p.name for p in empty.iterdir()) == {".hidden.md", "readme.txt"}

        res_missing = run_cli_subprocess([f"{tmp_path / 'does_not_exist'}/"], cwd=tmp_path)
        assert res_missing.returncode == 2
        assert "directory not found" in res_missing.stderr.lower()
        assert not (tmp_path / "does_not_exist").exists()

    def test_quoted_single_and_recursive_globs_default_and_out_folder_routing(
        self, tmp_path: Path
    ) -> None:
        tree = tmp_path / "tree"
        (tree / "d1").mkdir(parents=True)
        (tree / "d2").mkdir(parents=True)
        (tree / "d1" / "alpha.md").write_text(
            _make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8"
        )
        (tree / "d2" / "beta.md").write_text(
            _make_cv("Jordan Rivera", "Architect", "Example Corp"), encoding="utf-8"
        )
        work_cwd = tmp_path / "cwd"
        work_cwd.mkdir()

        # Recursive glob without --out -> each writes to its own source folder
        res_default = run_cli_subprocess([f"{tree}/**/*.md"], cwd=work_cwd)
        assert res_default.returncode == 0
        assert (tree / "d1" / "alpha.html").is_file()
        assert (tree / "d1" / "alpha.pdf").is_file()
        assert (tree / "d2" / "beta.html").is_file()
        assert (tree / "d2" / "beta.pdf").is_file()
        assert list(work_cwd.iterdir()) == []
        assert "Batch summary: 2/2 rendered (2 total pages), 0 warning(s), 0 failure(s)." in res_default.stdout

        # Single-level glob with --out <folder>
        out_folder = tmp_path / "exported"
        res_routed = run_cli_subprocess(
            [f"{tree / 'd1'}/*.md", "--out", str(out_folder)],
            cwd=work_cwd,
        )
        assert res_routed.returncode == 0
        assert (out_folder / "alpha.html").is_file()
        assert (out_folder / "alpha.pdf").is_file()
        assert "Batch summary: 1/1 rendered (1 total page), 0 warning(s), 0 failure(s)." in res_routed.stdout

    def test_unmatched_glob_exits_2_zero_files_written(self, tmp_path: Path) -> None:
        res = run_cli_subprocess([f"{tmp_path}/*.md"], cwd=tmp_path)
        assert res.returncode == 2
        assert "no markdown files matched pattern" in res.stderr.lower()
        assert list(tmp_path.iterdir()) == []

    def test_literal_filename_with_glob_chars_renders_cleanly(self, tmp_path: Path) -> None:
        cv = tmp_path / "cv[1].md"
        cv.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")

        res = run_cli_subprocess([str(cv)], cwd=tmp_path)
        assert res.returncode == 0
        assert (tmp_path / "cv[1].html").is_file()
        assert (tmp_path / "cv[1].pdf").is_file()
        # Single explicit file preserves single-file output (no Batch summary)
        assert "Batch summary:" not in res.stdout

    def test_deduplication_folder_plus_explicit_file_processes_once(self, tmp_path: Path) -> None:
        apps = tmp_path / "apps"
        apps.mkdir()
        cv = apps / "cv.md"
        cv.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")

        res = run_cli_subprocess([str(apps), str(cv)], cwd=tmp_path)
        assert res.returncode == 0
        assert res.stdout.count("Wrote ") == 2  # 1 html + 1 pdf
        assert "Batch summary: 1/1 rendered (1 total page), 0 warning(s), 0 failure(s)." in res.stdout

    def test_mixed_cv_and_letter_folder_with_shared_config_omitting_template(
        self, tmp_path: Path
    ) -> None:
        apps = tmp_path / "mixed"
        apps.mkdir()
        (apps / "alex-cv.md").write_text(
            _make_cv("Alex Morgan", "Data Engineer", "Example Bank", frontmatter="template: modern"),
            encoding="utf-8",
        )
        (apps / "alex-letter.md").write_text(
            _make_letter("Alex Morgan", frontmatter="template: letter"),
            encoding="utf-8",
        )
        shared_cfg = tmp_path / "shared.yaml"
        shared_cfg.write_text('accent_color: "#0b5345"\nmargins: 14mm\n', encoding="utf-8")

        res = run_cli_subprocess([str(apps), "--config", str(shared_cfg), "--check"], cwd=tmp_path)
        assert res.returncode == 0
        assert "Template: modern" in res.stdout
        assert "Template: letter" in res.stdout
        assert "Batch summary: 2/2 valid, 0 failure(s). No files written." in res.stdout


class TestCliOutputRoutingAndInvalidFlagCombos:
    @pytest.mark.parametrize("flag_mode", ["out_new_bare", "out_existing", "out_trailing", "out_dir"])
    def test_batch_output_folder_routing_variants_override_config_output(
        self, tmp_path: Path, examples_dir: Path, flag_mode: str
    ) -> None:
        apps = tmp_path / "apps"
        apps.mkdir()
        (apps / "a.md").write_text(
            _make_cv("Alex Morgan", "Data Engineer", "Example Bank"), encoding="utf-8"
        )
        (apps / "b.md").write_text(
            _make_cv("Jordan Rivera", "Systems Engineer", "Example Corp"), encoding="utf-8"
        )
        cfg = tmp_path / "with_output.yaml"
        cfg.write_text("template: modern\noutput: should_not_be_used/single.pdf\n", encoding="utf-8")

        target = tmp_path / f"dest_{flag_mode}"
        if flag_mode == "out_existing":
            target.mkdir()
            route_args = ["--out", str(target)]
        elif flag_mode == "out_new_bare":
            route_args = ["--out", str(target)]
        elif flag_mode == "out_trailing":
            route_args = ["--out", f"{target}/"]
        else:
            route_args = ["--out-dir", str(target)]

        res = run_cli_subprocess([str(apps), "--config", str(cfg), *route_args], cwd=tmp_path)
        assert res.returncode == 0
        assert not (tmp_path / "should_not_be_used").exists()
        for stem in ("a", "b"):
            assert (target / f"{stem}.html").is_file()
            assert (target / f"{stem}.pdf").is_file()
            assert not (apps / f"{stem}.pdf").exists()

    @pytest.mark.parametrize("flag_mode", ["out_existing", "out_trailing", "out_dir"])
    def test_single_file_folder_routing_variants(self, tmp_path: Path, flag_mode: str) -> None:
        cv = tmp_path / "alex.md"
        cv.write_text(_make_cv("Alex Morgan", "Data Engineer", "Example Bank"), encoding="utf-8")

        target = tmp_path / f"single_{flag_mode}"
        if flag_mode == "out_existing":
            target.mkdir()
            route_args = ["--out", str(target)]
        elif flag_mode == "out_trailing":
            route_args = ["--out", f"{target}/"]
        else:
            route_args = ["--out-dir", str(target)]

        res = run_cli_subprocess([str(cv), *route_args], cwd=tmp_path)
        assert res.returncode == 0
        assert (target / "alex.html").is_file()
        assert (target / "alex.pdf").is_file()
        assert "Batch summary:" not in res.stdout

    def test_single_file_default_preserves_v022_backward_compatibility(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        # With config.output
        res_cfg = run_cli_subprocess(
            [str(examples_dir / "alex-morgan-cv.md"), "--config", str(examples_dir / "variant.yaml")],
            cwd=tmp_path,
        )
        assert res_cfg.returncode == 0
        assert (tmp_path / "out" / "alex-morgan-cv.html").is_file()
        assert (tmp_path / "out" / "alex-morgan-cv.pdf").is_file()

        # Without config.output -> <cwd>/<stem>.{html,pdf}
        cwd2 = tmp_path / "cwd2"
        cwd2.mkdir()
        res_bare = run_cli_subprocess([str(examples_dir / "alex-morgan-cv.md")], cwd=cwd2)
        assert res_bare.returncode == 0
        assert (cwd2 / "alex-morgan-cv.html").is_file()
        assert (cwd2 / "alex-morgan-cv.pdf").is_file()

    def test_invalid_flag_combinations_fail_before_check_or_render_with_zero_writes(
        self, tmp_path: Path
    ) -> None:
        apps = tmp_path / "apps"
        apps.mkdir()
        cv1 = apps / "a.md"
        cv2 = apps / "b.md"
        cv1.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")
        cv2.write_text(_make_cv("Jordan Rivera", "Engineer", "Example Corp"), encoding="utf-8")
        existing_file = tmp_path / "existing.txt"
        existing_file.write_text("keep me\n", encoding="utf-8")

        cases = [
            # --out + --out-dir together (single, single --check, batch, batch --check)
            [str(cv1), "--out", str(tmp_path / "x.pdf"), "--out-dir", str(tmp_path / "d")],
            [str(cv1), "--check", "--out", str(tmp_path / "x.pdf"), "--out-dir", str(tmp_path / "d")],
            [str(apps), "--out", str(tmp_path / "d1"), "--out-dir", str(tmp_path / "d2")],
            [str(apps), "--check", "--out", str(tmp_path / "d1"), "--out-dir", str(tmp_path / "d2")],
            # --out-dir pointing to an existing regular file
            [str(cv1), "--out-dir", str(existing_file)],
            [str(apps), "--out-dir", str(existing_file)],
            [str(apps), "--check", "--out-dir", str(existing_file)],
            # Batch mode --out with file suffix or existing file
            [str(apps), "--out", str(tmp_path / "result.pdf")],
            [str(apps), "--out", str(tmp_path / "result.html")],
            [str(apps), "--out", str(tmp_path / "result.HTM")],
            [str(apps), "--out", str(existing_file)],
            [str(apps), "--check", "--out", str(tmp_path / "result.pdf")],
            [str(cv1), str(cv2), "--out", str(tmp_path / "combined.pdf")],
        ]

        for argv in cases:
            res = run_cli_subprocess(argv, cwd=tmp_path)
            assert res.returncode == 2, f"Expected exit 2 for argv={argv}, got {res.returncode}"
            assert res.stderr.strip() != ""

        # Zero outputs written anywhere and existing_file untouched
        assert set(p.name for p in apps.iterdir()) == {"a.md", "b.md"}
        assert existing_file.read_text(encoding="utf-8") == "keep me\n"
        assert not (tmp_path / "result.pdf").exists()
        assert not (tmp_path / "combined.pdf").exists()


class TestCliBatchModesCheckHtmlPdf:
    def test_batch_check_mode_writes_zero_files_and_prints_exact_summary(
        self, tmp_path: Path
    ) -> None:
        apps = tmp_path / "apps"
        apps.mkdir()
        (apps / "one.md").write_text(
            _make_cv("Alex Morgan", "Data Engineer", "Example Bank"), encoding="utf-8"
        )
        (apps / "two.md").write_text(
            _make_cv("Jordan Rivera", "Platform Engineer", "Example Corp"), encoding="utf-8"
        )

        res = run_cli_subprocess([str(apps), "--check"], cwd=tmp_path)
        assert res.returncode == 0
        assert res.stderr == ""
        assert "Valid:" in res.stdout
        assert "(Template: classic, Sections: Experience, Education)" in res.stdout
        assert "Batch summary: 2/2 valid, 0 failure(s). No files written." in res.stdout
        assert set(p.name for p in apps.iterdir()) == {"one.md", "two.md"}

    def test_batch_html_only_writes_html_only_zero_pdfs(self, tmp_path: Path) -> None:
        apps = tmp_path / "apps"
        apps.mkdir()
        (apps / "one.md").write_text(
            _make_cv("Alex Morgan", "Data Engineer", "Example Bank"), encoding="utf-8"
        )
        (apps / "two.md").write_text(
            _make_cv("Jordan Rivera", "Platform Engineer", "Example Corp"), encoding="utf-8"
        )
        out_dir = tmp_path / "html_out"

        res = run_cli_subprocess([str(apps), "--html-only", "--out", str(out_dir)], cwd=tmp_path)
        assert res.returncode == 0
        assert res.stderr == ""
        assert (out_dir / "one.html").is_file()
        assert (out_dir / "two.html").is_file()
        assert not (out_dir / "one.pdf").exists()
        assert not (out_dir / "two.pdf").exists()
        assert "Batch summary: 2/2 rendered (HTML only), 0 failure(s)." in res.stdout


class TestCliBatchContinueOnErrorWarningsCollisionsAndExitCodes:
    def test_continue_on_error_with_malformed_middle_doc_exits_2(self, tmp_path: Path) -> None:
        valid1 = tmp_path / "valid1.md"
        malformed = tmp_path / "malformed.md"
        valid2 = tmp_path / "valid2.md"
        valid1.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")
        malformed.write_text("# Broken Doc\n\n## Experience\n### OnlyOneField\n", encoding="utf-8")
        valid2.write_text(_make_cv("Jordan Rivera", "Engineer", "Example Corp"), encoding="utf-8")

        res = run_cli_subprocess([str(valid1), str(malformed), str(valid2)], cwd=tmp_path)
        assert res.returncode == 2
        assert (tmp_path / "valid1.html").is_file()
        assert (tmp_path / "valid1.pdf").is_file()
        assert (tmp_path / "valid2.html").is_file()
        assert (tmp_path / "valid2.pdf").is_file()
        assert not (tmp_path / "malformed.html").exists()
        assert not (tmp_path / "malformed.pdf").exists()
        assert f"{malformed}:4:" in res.stderr
        assert "Batch summary: 2/3 rendered (2 total pages), 0 warning(s), 1 failure(s)." in res.stdout

    def test_continue_on_error_with_missing_middle_doc_exits_2(self, tmp_path: Path) -> None:
        valid1 = tmp_path / "valid1.md"
        missing = tmp_path / "missing.md"
        valid2 = tmp_path / "valid2.md"
        valid1.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")
        valid2.write_text(_make_cv("Jordan Rivera", "Engineer", "Example Corp"), encoding="utf-8")

        res = run_cli_subprocess([str(valid1), str(missing), str(valid2)], cwd=tmp_path)
        assert res.returncode == 2
        assert (tmp_path / "valid1.pdf").is_file()
        assert (tmp_path / "valid2.pdf").is_file()
        assert not (tmp_path / "missing.html").exists()
        assert not (tmp_path / "missing.pdf").exists()
        assert "missing.md" in res.stderr
        assert "Batch summary: 2/3 rendered (2 total pages), 0 warning(s), 1 failure(s)." in res.stdout

    def test_continue_on_error_with_weasyprint_render_error_exits_3(self, tmp_path: Path) -> None:
        valid1 = tmp_path / "valid1.md"
        weasy = tmp_path / "weasy.md"
        valid2 = tmp_path / "valid2.md"
        valid1.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")
        weasy.write_text(
            _make_cv(
                "Taylor Chen",
                "Engineer",
                "Example Labs",
                frontmatter="pdf_backend: weasyprint",
            ),
            encoding="utf-8",
        )
        valid2.write_text(_make_cv("Jordan Rivera", "Engineer", "Example Corp"), encoding="utf-8")

        res = run_cli_subprocess([str(valid1), str(weasy), str(valid2)], cwd=tmp_path)
        assert res.returncode == 3
        assert (tmp_path / "valid1.pdf").is_file()
        assert (tmp_path / "valid2.pdf").is_file()
        assert not (tmp_path / "weasy.html").exists()
        assert not (tmp_path / "weasy.pdf").exists()
        assert "weasyprint" in res.stderr.lower()
        assert "Batch summary: 2/3 rendered (2 total pages), 0 warning(s), 1 failure(s)." in res.stdout

    def test_mixed_validation_error_2_and_render_error_3_exits_3(self, tmp_path: Path) -> None:
        valid = tmp_path / "valid.md"
        malformed = tmp_path / "bad.md"
        weasy = tmp_path / "weasy.md"
        valid.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")
        malformed.write_text("# Bad\n\n## Experience\n### MissingPipe\n", encoding="utf-8")
        weasy.write_text(
            _make_cv("Jordan Rivera", "Engineer", "Example Corp", frontmatter="pdf_backend: weasyprint"),
            encoding="utf-8",
        )

        res = run_cli_subprocess([str(valid), str(malformed), str(weasy)], cwd=tmp_path)
        assert res.returncode == 3
        assert (tmp_path / "valid.pdf").is_file()
        assert not (tmp_path / "bad.pdf").exists()
        assert not (tmp_path / "weasy.pdf").exists()
        assert f"{malformed}:4:" in res.stderr
        assert "weasyprint" in res.stderr.lower()
        assert "Batch summary: 1/3 rendered (1 total page), 0 warning(s), 2 failure(s)." in res.stdout

    def test_page_target_warning_in_batch_prints_warning_counts_it_and_exits_0(
        self, tmp_path: Path
    ) -> None:
        short_cv = tmp_path / "short.md"
        long_cv = tmp_path / "long.md"
        short_cv.write_text(_make_cv("Jordan Rivera", "Engineer", "Example Corp"), encoding="utf-8")
        long_cv.write_text(_make_two_page_cv("Alex Morgan"), encoding="utf-8")

        res = run_cli_subprocess([str(short_cv), str(long_cv), "--page-target", "1"], cwd=tmp_path)
        assert res.returncode == 0
        assert res.stderr == ""
        assert f"{long_cv}: Warning: page count" in res.stdout
        assert "exceeds target 1. Full content rendered." in res.stdout
        assert ", 1 warning(s), 0 failure(s)." in res.stdout

    def test_duplicate_stem_collision_protects_first_file_and_continues_remaining(
        self, tmp_path: Path
    ) -> None:
        dir1 = tmp_path / "dir1"
        dir2 = tmp_path / "dir2"
        dir1.mkdir()
        dir2.mkdir()
        cv1 = dir1 / "cv.md"
        cv2 = dir2 / "cv.md"
        extra = dir2 / "extra.md"
        cv1.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")
        cv2.write_text(_make_cv("Jordan Rivera", "Architect", "Example Corp"), encoding="utf-8")
        extra.write_text(_make_cv("Taylor Chen", "Lead", "Example Labs"), encoding="utf-8")

        out_dir = tmp_path / "out"
        res = run_cli_subprocess([str(cv1), str(cv2), str(extra), "--out", str(out_dir)], cwd=tmp_path)
        assert res.returncode == 2
        assert "collides with" in res.stderr

        # First file stays intact (Alex Morgan, NOT overwritten by Jordan Rivera)
        html_text = (out_dir / "cv.html").read_text(encoding="utf-8")
        assert "Alex Morgan" in html_text
        assert "Jordan Rivera" not in html_text
        with pymupdf.open(out_dir / "cv.pdf") as pdf_doc:
            pdf_text = pdf_doc[0].get_text()
            assert "Alex Morgan" in pdf_text
            assert "Jordan Rivera" not in pdf_text

        # Non-colliding remaining job succeeded
        assert (out_dir / "extra.html").is_file()
        assert (out_dir / "extra.pdf").is_file()
        assert "Batch summary: 2/3 rendered (2 total pages), 0 warning(s), 1 failure(s)." in res.stdout

    def test_failed_first_job_does_not_falsely_block_same_stem_second_job(
        self, tmp_path: Path
    ) -> None:
        dir1 = tmp_path / "dir1"
        dir2 = tmp_path / "dir2"
        dir1.mkdir()
        dir2.mkdir()
        bad1 = dir1 / "cv.md"
        good2 = dir2 / "cv.md"
        bad1.write_text("# Broken\n\n## Experience\n### BadHeading\n", encoding="utf-8")
        good2.write_text(_make_cv("Jordan Rivera", "Architect", "Example Corp"), encoding="utf-8")

        out_dir = tmp_path / "out"
        res = run_cli_subprocess([str(bad1), str(good2), "--out", str(out_dir)], cwd=tmp_path)
        assert res.returncode == 2
        assert f"{bad1}:4:" in res.stderr
        assert "collides with" not in res.stderr
        assert "Jordan Rivera" in (out_dir / "cv.html").read_text(encoding="utf-8")
        assert (out_dir / "cv.pdf").is_file()
        assert "Batch summary: 1/2 rendered (1 total page), 0 warning(s), 1 failure(s)." in res.stdout

    def test_malformed_second_same_stem_reports_real_validation_error_not_collision(
        self, tmp_path: Path
    ) -> None:
        dir1 = tmp_path / "dir1"
        dir2 = tmp_path / "dir2"
        dir1.mkdir()
        dir2.mkdir()
        good1 = dir1 / "cv.md"
        bad2 = dir2 / "cv.md"
        good1.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")
        bad2.write_text("# Broken\n\n## Experience\n### MissingPipe\n", encoding="utf-8")

        out_dir = tmp_path / "out"
        res = run_cli_subprocess([str(good1), str(bad2), "--out", str(out_dir)], cwd=tmp_path)
        assert res.returncode == 2
        assert f"{bad2}:4:" in res.stderr
        assert "collides with" not in res.stderr
        assert "Alex Morgan" in (out_dir / "cv.html").read_text(encoding="utf-8")

    def test_same_stems_without_out_write_into_separate_source_folders_with_zero_collision(
        self, tmp_path: Path
    ) -> None:
        dir1 = tmp_path / "dir1"
        dir2 = tmp_path / "dir2"
        dir1.mkdir()
        dir2.mkdir()
        cv1 = dir1 / "cv.md"
        cv2 = dir2 / "cv.md"
        cv1.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")
        cv2.write_text(_make_cv("Jordan Rivera", "Architect", "Example Corp"), encoding="utf-8")

        res = run_cli_subprocess([str(cv1), str(cv2)], cwd=tmp_path)
        assert res.returncode == 0
        assert res.stderr == ""
        assert "Alex Morgan" in (dir1 / "cv.html").read_text(encoding="utf-8")
        assert (dir1 / "cv.pdf").is_file()
        assert "Jordan Rivera" in (dir2 / "cv.html").read_text(encoding="utf-8")
        assert (dir2 / "cv.pdf").is_file()
        assert "Batch summary: 2/2 rendered (2 total pages), 0 warning(s), 0 failure(s)." in res.stdout

    def test_missing_or_malformed_shared_config_in_batch_fails_once_zero_writes(
        self, tmp_path: Path
    ) -> None:
        apps = tmp_path / "apps"
        apps.mkdir()
        (apps / "a.md").write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")
        (apps / "b.md").write_text(_make_cv("Jordan Rivera", "Engineer", "Example Corp"), encoding="utf-8")

        missing_cfg = tmp_path / "missing.yaml"
        bad_yaml = tmp_path / "bad.yaml"
        bad_yaml.write_text("margins: [unclosed\n", encoding="utf-8")
        unknown_key_cfg = tmp_path / "typo.yaml"
        unknown_key_cfg.write_text("margns: 10mm\n", encoding="utf-8")

        for cfg in (missing_cfg, bad_yaml, unknown_key_cfg):
            res = run_cli_subprocess([str(apps), "--config", str(cfg)], cwd=tmp_path)
            assert res.returncode == 2
            assert res.stdout == ""
            # Fails ONCE before batch iteration (not repeated once per document)
            assert len([line for line in res.stderr.splitlines() if line.strip()]) == 1
            assert set(p.name for p in apps.iterdir()) == {"a.md", "b.md"}


class TestRunBatchApiParity:
    def test_run_batch_per_job_configs_overrides_and_byte_identical_cli_parity(
        self, tmp_path: Path, examples_dir: Path
    ) -> None:
        cv_src = examples_dir / "alex-morgan-cv.md"
        letter_src = examples_dir / "alex-morgan-letter.md"
        variant_cfg = examples_dir / "variant.yaml"

        api_out = tmp_path / "api_out"
        cli_out = tmp_path / "cli_out"

        jobs = [
            BatchJob(
                input_path=cv_src,
                config_path=variant_cfg,
                out_dir=api_out,
            ),
            BatchJob(
                input_path=letter_src,
                cli_overrides={"template": "letter"},
                out_dir=api_out,
            ),
        ]
        summary = run_batch(jobs, mode="pdf", write=True)

        assert isinstance(summary, BatchSummary)
        assert summary.mode == "pdf"
        assert summary.total == 2
        assert summary.succeeded == 2
        assert summary.failed == 0
        assert summary.warnings == 0
        assert summary.total_pages == 2
        assert summary.exit_code == 0
        assert len(summary.items) == 2

        cv_item, letter_item = summary.items
        assert isinstance(cv_item, BatchItemResult)
        assert cv_item.status == "ok"
        assert cv_item.template_name == "modern"
        assert cv_item.html_output_path == api_out / "alex-morgan-cv.html"
        assert cv_item.pdf_output_path == api_out / "alex-morgan-cv.pdf"
        assert cv_item.page_count == 1
        assert cv_item.backend == "pymupdf"

        assert letter_item.status == "ok"
        assert letter_item.template_name == "letter"
        assert letter_item.html_output_path == api_out / "alex-morgan-letter.html"
        assert letter_item.pdf_output_path == api_out / "alex-morgan-letter.pdf"
        assert letter_item.page_count == 1

        # Equivalent CLI runs must produce byte-identical PDFs and HTML
        r_cv = run_cli_subprocess(
            [str(cv_src), "--config", str(variant_cfg), "--out", f"{cli_out}/"],
            cwd=tmp_path,
        )
        r_letter = run_cli_subprocess(
            [str(letter_src), "--template", "letter", "--out", f"{cli_out}/"],
            cwd=tmp_path,
        )
        assert r_cv.returncode == 0
        assert r_letter.returncode == 0

        assert (api_out / "alex-morgan-cv.pdf").read_bytes() == (
            cli_out / "alex-morgan-cv.pdf"
        ).read_bytes()
        assert (api_out / "alex-morgan-cv.html").read_bytes() == (
            cli_out / "alex-morgan-cv.html"
        ).read_bytes()
        assert (api_out / "alex-morgan-letter.pdf").read_bytes() == (
            cli_out / "alex-morgan-letter.pdf"
        ).read_bytes()
        assert (api_out / "alex-morgan-letter.html").read_bytes() == (
            cli_out / "alex-morgan-letter.html"
        ).read_bytes()

    def test_run_batch_check_html_invalid_mode_and_pagination_warning_tally(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        cv1 = tmp_path / "one.md"
        cv2 = tmp_path / "two.md"
        cv1.write_text(_make_cv("Alex Morgan", "Engineer", "Example Bank"), encoding="utf-8")
        cv2.write_text(_make_cv("Jordan Rivera", "Engineer", "Example Corp"), encoding="utf-8")

        # Invalid mode
        with pytest.raises(ValidationError, match="unsupported batch mode"):
            run_batch([BatchJob(cv1)], mode="invalid")  # type: ignore[arg-type]

        # Check mode
        chk = run_batch([BatchJob(cv1), BatchJob(cv2)], mode="check", write=False)
        assert chk.succeeded == 2
        assert chk.failed == 0
        assert chk.total_pages == 0
        assert chk.exit_code == 0

        # HTML mode with use_source_dir
        html_sum = run_batch(
            [BatchJob(cv1, use_source_dir=True), BatchJob(cv2, use_source_dir=True)],
            mode="html",
            write=True,
        )
        assert html_sum.succeeded == 2
        assert (tmp_path / "one.html").is_file()
        assert (tmp_path / "two.html").is_file()
        assert not (tmp_path / "one.pdf").exists()

        # Verify pagination_warnings are tallied in BatchSummary.warnings AND surfaced to stderr in CLI
        fake_pdf = PdfOutput(
            pdf_bytes=b"%PDF-1.4\n%%EOF\n",
            page_count=2,
            backend="pymupdf",
            warnings=("Warning: pagination pass limit reached; best-effort layout rendered.",),
        )
        with patch("mdcv2pdf.pipeline.render_pdf", return_value=fake_pdf):
            code = main([str(cv1), str(cv2), "--page-target", "1"])
        captured = capsys.readouterr()
        assert code == 0
        # Each of 2 docs has 1 page_target warning + 1 pagination warning = 4 warnings total
        assert "4 warning(s), 0 failure(s)." in captured.out
        assert f"{cv1}: Warning: pagination pass limit reached" in captured.err
        assert f"{cv2}: Warning: pagination pass limit reached" in captured.err
