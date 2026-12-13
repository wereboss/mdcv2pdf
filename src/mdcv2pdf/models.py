"""Typed immutable domain dataclasses for parsed Markdown CVs and cover letters."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Optional, Union

from markupsafe import Markup, escape


@dataclass(frozen=True)
class Header:
    """Document header block (# Name, optional headline, verbatim contact lines)."""

    name: str
    headline: Optional[str] = None
    contact_lines: tuple[str, ...] = ()
    line_number: int = 1
    headline_html: Optional[Markup] = None
    contact_line_htmls: tuple[Markup, ...] = ()

    def __post_init__(self) -> None:
        if self.headline is not None and self.headline_html is None:
            object.__setattr__(self, "headline_html", Markup(escape(self.headline)))
        if self.contact_lines and not self.contact_line_htmls:
            object.__setattr__(
                self,
                "contact_line_htmls",
                tuple(Markup(escape(line)) for line in self.contact_lines),
            )

    @property
    def contact(self) -> str:
        """Verbatim contact text joined by newline (empty string if none)."""
        return "\n".join(self.contact_lines)


@dataclass(frozen=True)
class MetadataItem:
    """Single Key: Value metadata item from ## Metadata or letter frontmatter."""

    key: str
    value: str
    line_number: int


@dataclass(frozen=True)
class BulletItem:
    """Single bullet point retaining exact verbatim Markdown text and escaped inline HTML."""

    text: str
    html: Markup
    line_number: int

    def __html__(self) -> str:
        """Allow Jinja2 `<li>{{ item }}</li>` with autoescape=True to render inline HTML safely."""
        return str(self.html)

    def __str__(self) -> str:
        return self.text


@dataclass(frozen=True)
class Paragraph:
    """Prose paragraph preserving both joined text/HTML and original lines."""

    text: str
    html: Markup
    lines: tuple[str, ...] = ()
    line_number: int = 1
    type: Literal["paragraph"] = "paragraph"
    line_htmls: tuple[Markup, ...] = ()

    def __html__(self) -> str:
        """Render safely escaped inline HTML when used directly in Jinja2."""
        return str(self.html)


@dataclass(frozen=True)
class BulletList:
    """Ordered group of adjacent bullet items."""

    items: tuple[BulletItem, ...]
    line_number: int = 1
    type: Literal["bullets"] = "bullets"


@dataclass(frozen=True)
class Entry:
    """Structured entry parsed from either Form 1 (### pipe) or Form 2 (**bold** line)."""

    title: str
    organisation: Optional[str] = None
    dates: Optional[str] = None
    location: Optional[str] = None
    source_form: Literal["pipe", "bold"] = "pipe"
    raw_bold: Optional[str] = None
    line_number: int = 1
    type: Literal["entry"] = "entry"


@dataclass(frozen=True)
class MetadataBlock:
    """Structured Key: Value block inside ## Metadata."""

    items: tuple[MetadataItem, ...]
    line_number: int = 1
    type: Literal["metadata"] = "metadata"

    @property
    def text(self) -> str:
        return "\n".join(f"{item.key}: {item.value}" for item in self.items)

    @property
    def as_dict(self) -> dict[str, str]:
        return {item.key: item.value for item in self.items}


SectionBlock = Union[Entry, BulletList, Paragraph, MetadataBlock]


@dataclass(frozen=True)
class EntryGroup:
    """An Entry grouped with all immediately following non-Entry blocks until the next Entry."""

    entry: Entry
    children: tuple[SectionBlock, ...] = ()
    type: Literal["entry_group"] = "entry_group"

    @property
    def line_number(self) -> int:
        return self.entry.line_number


GroupedSectionBlock = Union[EntryGroup, BulletList, Paragraph, MetadataBlock]


@dataclass(frozen=True)
class Section:
    """Top-level ## Section containing ordered blocks."""

    title: str
    blocks: tuple[SectionBlock, ...]
    line_number: int = 1

    @property
    def grouped_blocks(self) -> tuple[GroupedSectionBlock, ...]:
        """Group each Entry with immediately following non-Entry blocks in exact document order."""
        grouped: list[GroupedSectionBlock] = []
        idx = 0
        total = len(self.blocks)
        while idx < total:
            block = self.blocks[idx]
            if isinstance(block, Entry):
                children: list[SectionBlock] = []
                idx += 1
                while idx < total and not isinstance(self.blocks[idx], Entry):
                    children.append(self.blocks[idx])
                    idx += 1
                grouped.append(EntryGroup(entry=block, children=tuple(children)))
            else:
                grouped.append(block)
                idx += 1
        return tuple(grouped)


@dataclass(frozen=True)
class Document:
    """Complete parsed CV or cover letter document."""

    header: Header
    sections: tuple[Section, ...]
    frontmatter: dict[str, Any] = field(default_factory=dict)
    frontmatter_lines: dict[str, int] = field(default_factory=dict)
    letter_metadata: tuple[MetadataItem, ...] = ()
    source_path: Optional[Path] = None

    @property
    def name(self) -> str:
        return self.header.name

    @property
    def headline(self) -> Optional[str]:
        return self.header.headline

    @property
    def headline_html(self) -> Optional[Markup]:
        return self.header.headline_html

    @property
    def contact(self) -> str:
        return self.header.contact

    @property
    def contact_lines(self) -> tuple[str, ...]:
        return self.header.contact_lines

    @property
    def contact_line_htmls(self) -> tuple[Markup, ...]:
        return self.header.contact_line_htmls

    def get_section(self, title: str) -> Optional[Section]:
        """Case-insensitive lookup of a section by heading title."""
        target = title.strip().lower()
        for section in self.sections:
            if section.title.strip().lower() == target:
                return section
        return None

    def get_metadata(self, key: str) -> Optional[str]:
        """Case-insensitive lookup in unified letter metadata."""
        target = key.strip().lower()
        for item in self.letter_metadata:
            if item.key.strip().lower() == target:
                return item.value
        return None
