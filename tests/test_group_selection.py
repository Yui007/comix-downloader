import importlib
import unittest
from unittest.mock import patch

from typer.testing import CliRunner

from src.core.models import Chapter, MangaInfo

cli_app = importlib.import_module("src.cli.app")

URL = "https://comix.li/title/abc12-some-manga"
CHAPTERS = [
    Chapter(1, "1", group_name="A"),
    Chapter(2, "1", group_name="B"),
    Chapter(3, "2", group_name="B"),
    Chapter(4, "2", group_name="B"),
    Chapter(5, "3", group_name="A"),
    Chapter(6, "4", group_name="C"),
]


class GroupSelectionTests(unittest.TestCase):
    def run_cli(self, *args):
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
            result = CliRunner().invoke(cli_app.app, ["download", URL, *args])
        return picked, result

    def test_one_version_per_chapter_by_default(self):
        self.assertEqual(self.run_cli()[0], [1, 3, 5, 6])

    def test_preferred_group_reports_fallback(self):
        picked, result = self.run_cli("-c", "1-3", "-g", "b")
        self.assertEqual(picked, [2, 3, 5])
        self.assertIn("using another: 3", result.output)

    def test_groups_are_tried_in_order(self):
        self.assertEqual(self.run_cli("-g", "C", "-g", "B")[0], [2, 3, 5, 6])

    def test_strict_group_skips(self):
        picked, result = self.run_cli("-g", "B", "--strict-group")
        self.assertEqual(picked, [2, 3])
        self.assertIn("Skipped", result.output)

    def test_all_versions(self):
        self.assertEqual(self.run_cli("--all-versions")[0], [1, 2, 3, 4, 5, 6])

    def test_list_groups_does_not_download(self):
        picked, result = self.run_cli("-c", "2", "--list-groups")
        self.assertEqual(picked, [])
        self.assertIn("4", result.output)
        self.assertEqual(result.exit_code, 0)

    def test_chapter_url_keeps_exact_duplicate(self):
        with patch.dict(globals(), URL=URL + "/4-chapter-2"):
            self.assertEqual(self.run_cli()[0], [4])

    def test_invalid_combinations(self):
        self.assertEqual(self.run_cli("--strict-group")[1].exit_code, 1)
        self.assertEqual(self.run_cli("--all-versions", "-g", "A")[1].exit_code, 1)


if __name__ == "__main__":
    unittest.main()
