"""Zero-code HTML template discovery for built-in and custom `--templates-dir` collections."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

from mdcv2pdf.errors import ValidationError


@dataclass(frozen=True)
class TemplateInfo:
    """Discovered template metadata and defaults."""

    name: str
    path: Path
    template_file: Path
    defaults_file: Optional[Path]
    defaults: dict[str, Any] = field(default_factory=dict)
    source_dir: Path = Path(".")


def default_templates_dir() -> Path:
    """Resolve the built-in `templates/` directory regardless of current working directory."""
    # Source layout: <repo>/src/mdcv2pdf/templates.py -> <repo>/templates
    repo_candidate = Path(__file__).resolve().parent.parent.parent / "templates"
    if repo_candidate.is_dir():
        return repo_candidate
    # Fallback relative to package directory (for wheel installs bundling templates)
    pkg_candidate = Path(__file__).resolve().parent / "templates"
    if pkg_candidate.is_dir():
        return pkg_candidate
    return repo_candidate


def _load_template_defaults(defaults_path: Path) -> dict[str, Any]:
    """Load and parse a template's optional `defaults.yaml`."""
    try:
        raw = defaults_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValidationError(
            f"unable to read template defaults: {exc}",
            source=str(defaults_path),
            line=1,
        ) from exc

    if not raw.strip():
        return {}

    try:
        loaded = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        line_no = (mark.line + 1) if mark is not None else 1
        raise ValidationError(
            f"malformed template defaults YAML: {exc}",
            source=str(defaults_path),
            line=line_no,
        ) from exc

    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ValidationError(
            "template defaults.yaml must be a key-value mapping",
            source=str(defaults_path),
            line=1,
        )
    return dict(loaded)


def _scan_directory(base_dir: Path) -> dict[str, TemplateInfo]:
    """Discover all `<subdir>/template.html` templates inside `base_dir`."""
    found: dict[str, TemplateInfo] = {}
    if not base_dir.is_dir():
        return found

    for entry in sorted(base_dir.iterdir(), key=lambda p: p.name):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        template_file = entry / "template.html"
        if not template_file.is_file():
            continue
        defaults_path = entry / "defaults.yaml"
        defaults: dict[str, Any] = {}
        actual_defaults_file: Optional[Path] = None
        if defaults_path.is_file():
            actual_defaults_file = defaults_path
            defaults = _load_template_defaults(defaults_path)

        found[entry.name] = TemplateInfo(
            name=entry.name,
            path=entry,
            template_file=template_file,
            defaults_file=actual_defaults_file,
            defaults=defaults,
            source_dir=base_dir,
        )
    return found


def discover_templates(templates_dir: Optional[Path] = None) -> dict[str, TemplateInfo]:
    """Discover built-in templates plus optional custom `--templates-dir` overrides.

    Custom templates in `templates_dir` take precedence over built-in templates of the same name.
    """
    discovered = _scan_directory(default_templates_dir())

    if templates_dir is not None:
        custom_dir = Path(templates_dir)
        if not custom_dir.exists() or not custom_dir.is_dir():
            raise ValidationError(
                f"templates directory not found: {custom_dir}",
                source=str(custom_dir),
            )
        custom_found = _scan_directory(custom_dir)
        discovered.update(custom_found)

    return dict(sorted(discovered.items(), key=lambda kv: kv[0]))


def get_template(name: str, templates_dir: Optional[Path] = None) -> TemplateInfo:
    """Look up a single discovered template by name, raising ValidationError if absent."""
    discovered = discover_templates(templates_dir=templates_dir)
    if name not in discovered:
        available = ", ".join(sorted(discovered.keys())) if discovered else "none"
        raise ValidationError(
            f"template '{name}' not found (available templates: {available})"
        )
    return discovered[name]
