"""Tests for single-pass inline Markdown rendering, exact text fidelity, and marker validation."""

from __future__ import annotations

import html

import pytest

from mdcv2pdf.errors import ValidationError
from mdcv2pdf.inline import render_inline


class TestSinglePassInlineFormatting:
    def test_bold_italic_bold_italic_code_and_links(self) -> None:
        text = (
            "Built ***critical*** **PySpark** *medallion* tables with "
            "`Unity_Catalog` ([project docs](https://example.com/docs))."
        )
        rendered = str(render_inline(text, source="cv.md", line=10))
        assert "<strong><em>critical</em></strong>" in rendered
        assert "<strong>PySpark</strong>" in rendered
        assert "<em>medallion</em>" in rendered
        assert "<code>Unity_Catalog</code>" in rendered
        assert '<a href="https://example.com/docs">project docs</a>' in rendered

    def test_inline_code_protects_asterisks_and_links_from_reparsing(self) -> None:
        text = "Run `*glob*`, `**raw**`, and `[not](https://example.com)` safely."
        rendered = str(render_inline(text, source="cv.md", line=12))
        assert "<code>*glob*</code>" in rendered
        assert "<code>**raw**</code>" in rendered
        assert "<code>[not](https://example.com)</code>" in rendered
        assert "<em>" not in rendered
        assert "<strong>" not in rendered
        assert "<a " not in rendered

    def test_link_with_formatted_label_and_safe_schemes(self) -> None:
        assert (
            str(render_inline("[**Docs** *v2*](https://example.com/v2)"))
            == '<a href="https://example.com/v2"><strong>Docs</strong> <em>v2</em></a>'
        )
        assert (
            str(render_inline("[Email](mailto:alex@example.com)"))
            == '<a href="mailto:alex@example.com">Email</a>'
        )
        assert (
            str(render_inline("[Local](docs/guide.html)"))
            == '<a href="docs/guide.html">Local</a>'
        )
        assert (
            str(render_inline("[HTTP](http://example.com)"))
            == '<a href="http://example.com">HTTP</a>'
        )
        assert (
            str(render_inline("[`cli` tool](https://example.com/cli)"))
            == '<a href="https://example.com/cli"><code>cli</code> tool</a>'
        )

    def test_multiple_adjacent_inline_tokens_without_collision(self) -> None:
        text = "**One**/**Two**, (*three*), and ***four*** with `five`."
        rendered = str(render_inline(text))
        assert (
            rendered
            == "<strong>One</strong>/<strong>Two</strong>, (<em>three</em>), "
            "and <strong><em>four</em></strong> with <code>five</code>."
        )


class TestExactTextFidelityAndEscaping:
    def test_zero_smart_typography_conversion(self) -> None:
        raw = "Use -- and --- with 'single' and \"double\" quotes... untouched."
        rendered = str(render_inline(raw, source="cv.md", line=5))

        # No curly quotes, no en/em dash conversion, no ellipsis char, no soft hyphens
        for forbidden in ("\u2013", "\u2014", "\u2018", "\u2019", "\u201c", "\u201d", "\u2026", "\u00ad", "&shy;"):
            assert forbidden not in rendered

        # Unescaping HTML entities recovers exact original string character-for-character
        assert html.unescape(rendered) == raw

    def test_html_escaping_in_plain_code_bold_italic_and_links(self) -> None:
        text = (
            "R&D <tag> & > value, **A & B**, *x < y*, `a < b && c > d`, "
            "[A & B](https://example.com/?a=1&b=2)"
        )
        rendered = str(render_inline(text, source="cv.md", line=7))
        assert "R&amp;D &lt;tag&gt; &amp; &gt; value" in rendered
        assert "<strong>A &amp; B</strong>" in rendered
        assert "<em>x &lt; y</em>" in rendered
        assert "<code>a &lt; b &amp;&amp; c &gt; d</code>" in rendered
        assert '<a href="https://example.com/?a=1&amp;b=2">A &amp; B</a>' in rendered
        assert "<tag>" not in rendered

    def test_literal_multiplication_asterisks_not_rejected(self) -> None:
        assert str(render_inline("2 * 3")) == "2 * 3"
        assert str(render_inline("2 * 3 * 4 = 24")) == "2 * 3 * 4 = 24"
        assert str(render_inline("5 * 10 = **50**")) == "5 * 10 = <strong>50</strong>"


class TestInlineValidationErrors:
    @pytest.mark.parametrize(
        "bad_url",
        [
            "[click](javascript:alert(1))",
            "[click](JavaScript:void(0))",
            "[click](vbscript:msgbox(1))",
            "[click](data:text/html,hi)",
        ],
    )
    def test_unsafe_link_schemes_rejected(self, bad_url: str) -> None:
        with pytest.raises(ValidationError) as exc_info:
            render_inline(bad_url, source="cv.md", line=22)
        assert exc_info.value.exit_code == 2
        assert exc_info.value.line == 22
        assert "unsafe or unsupported link scheme" in exc_info.value.message
        assert exc_info.value.format_error().startswith("cv.md:22:")

    def test_unclosed_code_marker_rejected(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            render_inline("Missing `closing backtick", source="cv.md", line=9)
        assert exc_info.value.line == 9
        assert "unclosed inline code marker" in exc_info.value.message

    def test_unclosed_bold_marker_rejected(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            render_inline("Missing **closing bold", source="cv.md", line=11)
        assert exc_info.value.line == 11
        assert "unclosed bold marker" in exc_info.value.message

    @pytest.mark.parametrize("bad_italic", ["Missing *closing italic", "Trailing italic* here"])
    def test_unclosed_italic_marker_rejected(self, bad_italic: str) -> None:
        with pytest.raises(ValidationError) as exc_info:
            render_inline(bad_italic, source="cv.md", line=14)
        assert exc_info.value.line == 14
        assert "unclosed italic marker" in exc_info.value.message

    def test_unclosed_link_syntax_rejected(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            render_inline("Broken [label](https://example.com", source="cv.md", line=19)
        assert exc_info.value.line == 19
        assert "unclosed link syntax" in exc_info.value.message
