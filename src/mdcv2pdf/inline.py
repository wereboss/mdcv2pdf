"""Single-pass inline Markdown tokenizer & validator with exact text fidelity."""

from __future__ import annotations

import re
from typing import Optional

from markupsafe import Markup, escape

from mdcv2pdf.errors import ValidationError

# Single-pass tokenizer with strict precedence:
# 1. Inline code (`...`) — never re-parsed for emphasis or links
# 2. Links ([label](url)) — optional depending on allow_links
# 3. Bold-italic (***...***) — matched before ** and *
# 4. Bold (**...**) — matched before *
# 5. Italic (*...*) — requires non-space inner boundaries so `2 * 3 * 4` stays literal
_INLINE_WITH_LINKS_RE = re.compile(
    r"(?P<code>`[^`\n]+`)"
    r"|(?P<link>\[(?P<label>[^\]\n]+)\]\((?P<url>[^)\s\n]+)\))"
    r"|(?P<bolditalic>\*\*\*(?!\s|\*)(?P<bi_inner>[^*\n]+?)(?<!\s)\*\*\*)"
    r"|(?P<bold>\*\*(?!\s|\*)(?P<b_inner>[^*\n]+?)(?<!\s)\*\*)"
    r"|(?P<italic>(?<!\*)\*(?!\s|\*)(?P<i_inner>[^*\n]+?)(?<!\s)\*(?!\*))"
)

_INLINE_NO_LINKS_RE = re.compile(
    r"(?P<code>`[^`\n]+`)"
    r"|(?P<bolditalic>\*\*\*(?!\s|\*)(?P<bi_inner>[^*\n]+?)(?<!\s)\*\*\*)"
    r"|(?P<bold>\*\*(?!\s|\*)(?P<b_inner>[^*\n]+?)(?<!\s)\*\*)"
    r"|(?P<italic>(?<!\*)\*(?!\s|\*)(?P<i_inner>[^*\n]+?)(?<!\s)\*(?!\*))"
)

_SCHEME_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*):")
_SAFE_SCHEMES = frozenset({"http", "https", "mailto"})

# Unclosed marker checks on plain-text gaps outside matched tokens
_UNCLOSED_ITALIC_RE = re.compile(r"(?:\*\S|\S\*)")
_UNCLOSED_LINK_RE = re.compile(r"\[[^\]\n]+\]\([^)\n]*")


def _validate_link_url(url: str, *, source: Optional[str], line: Optional[int]) -> None:
    """Validate URL scheme: allow http, https, mailto, or relative paths; reject unsafe schemes."""
    scheme_match = _SCHEME_RE.match(url.strip())
    if scheme_match:
        scheme = scheme_match.group(1).lower()
        if scheme not in _SAFE_SCHEMES:
            raise ValidationError(
                f"unsafe or unsupported link scheme '{scheme}:' in '{url}'",
                source=source,
                line=line,
            )


def _validate_plain_segment(segment: str, *, source: Optional[str], line: Optional[int]) -> None:
    """Detect unclosed inline markers in plain-text segments outside valid tokens."""
    if "`" in segment:
        raise ValidationError(
            "unclosed inline code marker (`)",
            source=source,
            line=line,
        )
    if "**" in segment:
        raise ValidationError(
            "unclosed bold marker (**)",
            source=source,
            line=line,
        )
    if "*" in segment and _UNCLOSED_ITALIC_RE.search(segment):
        raise ValidationError(
            "unclosed italic marker (*)",
            source=source,
            line=line,
        )
    if "](" in segment and _UNCLOSED_LINK_RE.search(segment):
        raise ValidationError(
            "unclosed link syntax",
            source=source,
            line=line,
        )


def render_inline(
    text: str,
    *,
    source: Optional[str] = None,
    line: Optional[int] = None,
    allow_links: bool = True,
) -> Markup:
    """Render inline Markdown to escaped HTML in a single pass with zero smart typography.

    Preserves exact characters (`--`, `---`, straight quotes, `...`, etc.) and validates
    against detectable unclosed inline markers and unsafe link schemes.
    """
    pattern = _INLINE_WITH_LINKS_RE if allow_links else _INLINE_NO_LINKS_RE
    parts: list[str] = []
    cursor = 0

    for match in pattern.finditer(text):
        if match.start() > cursor:
            plain = text[cursor : match.start()]
            _validate_plain_segment(plain, source=source, line=line)
            parts.append(str(escape(plain)))

        if match.group("code") is not None:
            inner = match.group("code")[1:-1]
            parts.append(f"<code>{escape(inner)}</code>")
        elif allow_links and match.group("link") is not None:
            label = match.group("label")
            url = match.group("url")
            _validate_link_url(url, source=source, line=line)
            rendered_label = render_inline(label, source=source, line=line, allow_links=False)
            parts.append(f'<a href="{escape(url)}">{rendered_label}</a>')
        elif match.group("bolditalic") is not None:
            inner = match.group("bi_inner")
            parts.append(f"<strong><em>{escape(inner)}</em></strong>")
        elif match.group("bold") is not None:
            inner = match.group("b_inner")
            parts.append(f"<strong>{escape(inner)}</strong>")
        elif match.group("italic") is not None:
            inner = match.group("i_inner")
            parts.append(f"<em>{escape(inner)}</em>")

        cursor = match.end()

    if cursor < len(text):
        tail = text[cursor:]
        _validate_plain_segment(tail, source=source, line=line)
        parts.append(str(escape(tail)))

    return Markup("".join(parts))
