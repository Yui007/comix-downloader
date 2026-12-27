"""
Data models for manga, chapters, and configuration.
"""

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


def _safe_path_component(value: str, max_length: int, fallback: str) -> str:
    """Return a filesystem-safe path component."""
    safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in value)
    safe = safe.strip()[:max_length].rstrip(" .")
    return safe or fallback


class OutputFormat(str, Enum):
    """Supported output formats."""
    IMAGES = "images"
    PDF = "pdf"
    CBZ = "cbz"


@dataclass(frozen=True)
class MangaSummary:
    """Compact manga row used by discovery/search views."""

    manga_id: Optional[int] = None
    manga_code: str = ""
    title: str = "Unknown"
    poster_url: str = ""
    manga_type: Optional[str] = None
    status: Optional[str] = None
    year: Optional[int] = None
    latest_chapter: Optional[str] = None
    rated_avg: Optional[float] = None
    content_rating: str = "safe"
    canonical_url: str = ""


@dataclass(frozen=True)
class MangaBrowsePage:
    """A page of manga summaries returned by the Comix catalog."""

    items: list[MangaSummary] = field(default_factory=list)
    page: int = 1
    last_page: int = 1
    total: int = 0

    @property
    def has_next(self) -> bool:
        return self.page < self.last_page

    @property
    def has_previous(self) -> bool:
        return self.page > 1


@dataclass
class MangaInfo:
    """Manga information from API."""
    manga_id: Optional[int] = None
    hash_id: Optional[str] = None
    title: str = "Unknown"
    alt_titles: list[str] = field(default_factory=list)
    slug: Optional[str] = None
    rank: Optional[int] = None
    manga_type: Optional[str] = None
    poster_url: Optional[str] = None
    original_language: Optional[str] = None
    status: Optional[str] = None
    final_chapter: Optional[str] = None
    latest_chapter: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    rated_avg: Optional[float] = None
    rated_count: Optional[int] = None
    follows_total: Optional[int] = None
    is_nsfw: bool = False
    year: Optional[int] = None
    genres: list = field(default_factory=list)
    description: str = ""
    
    def get_safe_title(self) -> str:
        """Get filesystem-safe title."""
        return _safe_path_component(self.title, 100, "Unknown")


@dataclass
class Chapter:
    """Chapter information."""
    chapter_id: int
    number: str
    title: Optional[str] = None
    volume: Optional[str] = None
    votes: Optional[int] = None
    group_name: Optional[str] = None
    pages_count: int = 0
    # Set when several versions of one chapter are downloaded together.
    folder_suffix: str = ""
    
    def get_display_name(self) -> str:
        """Get chapter display name."""
        name = f"Chapter {self.number}"
        if self.title:
            name += f": {self.title}"
        return name
    
    def get_safe_folder_name(self) -> str:
        """Get filesystem-safe folder name."""
        name = f"Chapter_{self.number}"
        if self.title:
            safe_title = _safe_path_component(self.title, 50, "")
            if safe_title:
                name += f"_{safe_title}"
        return name.rstrip(" .") + self.folder_suffix


def assign_unique_folder_names(chapters: list[Chapter]) -> None:
    """Give chapters that would share an output path distinct folder names.

    Chapters whose name is already unique keep it, so existing libraries are
    not renamed. Names are compared case-insensitively for Windows and macOS.
    """
    by_name: dict[str, list[Chapter]] = {}
    for chapter in chapters:
        chapter.folder_suffix = ""
        by_name.setdefault(chapter.get_safe_folder_name().lower(), []).append(chapter)

    for same_name in by_name.values():
        if len({chapter.chapter_id for chapter in same_name}) < 2:
            continue
        for chapter in same_name:
            group = _safe_path_component(chapter.group_name or "", 40, "Unknown")
            chapter.folder_suffix = f"_[{group}]_{chapter.chapter_id}"


@dataclass
class DownloadConfig:
    """Download configuration."""
    output_format: OutputFormat = OutputFormat.IMAGES
    keep_images: bool = False
    enable_logs: bool = False
    max_chapter_workers: int = 3
    max_image_workers: int = 5
    download_path: str = "downloads"
    retry_count: int = 3
    retry_delay: float = 2.0
    headless: bool = True
