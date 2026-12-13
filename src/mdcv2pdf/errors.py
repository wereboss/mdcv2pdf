"""Structured located error hierarchy for mdcv2pdf."""

from __future__ import annotations

from typing import Optional


class MdCv2PdfError(Exception):
    """Base error with optional file source, 1-indexed line number, and CLI exit code."""

    exit_code: int = 1

    def __init__(
        self,
        message: str,
        *,
        source: Optional[str] = None,
        line: Optional[int] = None,
    ) -> None:
        self.message = message
        self.source = source
        self.line = line
        super().__init__(self.format_error())

    def format_error(self) -> str:
        """Return plain-language located diagnostic: `<file>:<line>: <message>`."""
        if self.source and self.line is not None:
            return f"{self.source}:{self.line}: {self.message}"
        if self.source:
            return f"{self.source}: {self.message}"
        return self.message


class ValidationError(MdCv2PdfError):
    """Input, Markdown syntax, configuration, or template validation failure (exit code 2)."""

    exit_code: int = 2


class RenderError(MdCv2PdfError):
    """Template rendering, output write, or rendering stage error (exit code 3)."""

    exit_code: int = 3
