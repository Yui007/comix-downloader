import importlib
import unittest
from unittest.mock import patch

import typer

from src.api.comix import ComixAPI
from src.core.models import Chapter, MangaInfo

cli_app = importlib.import_module("src.cli.app")

TITLE = "https://comix.li/title/abc12-some-manga"
CHAPTERS = [
    Chapter(10, "1", group_name="A"),
    Chapter(11, "2", group_name="A"),
    Chapter(12, "2", group_name="B"),
]


class UrlParsingTests(unittest.TestCase):
    def test_manga_code(self):
        for url in (TITLE, TITLE + "/", TITLE + "?page=2", TITLE + "/12-chapter-2",
                    TITLE + "/12-chapter-2.5/", "abc12-some-manga"):
            with self.subTest(url):
                self.assertEqual(ComixAPI.extract_manga_code(url), "abc12")

    def test_chapter_id(self):
        self.assertEqual(ComixAPI.extract_chapter_id(TITLE + "/12-chapter-2"), 12)
        self.assertEqual(ComixAPI.extract_chapter_id(TITLE + "/12-chapter-2.5/"), 12)
        self.assertIsNone(ComixAPI.extract_chapter_id(TITLE))


class ChapterUrlDownloadTests(unittest.TestCase):
    def run_download(self, url, chapters=None):
        picked = []

        class FakeDownloader:
            def __init__(self, config):
                pass

            def download_chapters(self, manga, selected, progress):
                picked.extend(ch.chapter_id for ch in selected)
                return len(selected), 0

        with patch.object(cli_app.ComixAPI, "get_manga_info", return_value=MangaInfo(title="T")), \
             patch.object(cli_app.ComixAPI, "get_all_chapters", return_value=CHAPTERS), \
             patch.object(cli_app, "MangaDownloader", FakeDownloader):
            cli_app.download(url=url, chapters=chapters, format=None, output=None, headless=True)
        return picked

    def test_chapter_url_selects_that_exact_version(self):
        self.assertEqual(self.run_download(TITLE + "/12-chapter-2"), [12])

    def test_explicit_selection_wins_over_the_url(self):
        self.assertEqual(self.run_download(TITLE + "/12-chapter-2", "1"), [10])

    def test_unknown_chapter_fails(self):
        with self.assertRaises(typer.Exit):
            self.run_download(TITLE + "/99-chapter-9")


if __name__ == "__main__":
    unittest.main()
