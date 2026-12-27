import base64
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from rich.progress import Progress

import src.api.comix as comix
from src.core.downloader import MangaDownloader
from src.core.models import (
    Chapter,
    DownloadConfig,
    MangaInfo,
    OutputFormat,
    assign_unique_folder_names,
)

# chapter id -> (group, colour, page count)
VERSIONS = {
    1: ("Team A", (255, 0, 0), 5),
    2: ("Team B", (0, 0, 255), 3),
    3: ("Team A", (0, 255, 0), 4),
}


class FakeReaderService:
    def __init__(self, *args, **kwargs):
        pass

    def fetch(self, chapter_id, *args):
        _group, colour, pages = VERSIONS[chapter_id]
        buffer = io.BytesIO()
        Image.new("RGB", (8, 8), colour).save(buffer, "PNG")
        url = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
        return comix.ChapterImageFetchReport(
            [url] * pages, page_count=pages, page_numbers=list(range(1, pages + 1))
        )

    def close(self):
        pass


def versions():
    return [Chapter(cid, "50", group_name=v[0]) for cid, v in VERSIONS.items()]


class DuplicateVersionTests(unittest.TestCase):
    def download(self, output_format, tmpdir):
        config = DownloadConfig(output_format=output_format, download_path=tmpdir)
        with patch.object(comix, "ChapterReaderService", FakeReaderService), \
             Progress(disable=True) as progress:
            return MangaDownloader(config).download_chapters(
                MangaInfo(title="T"), versions(), progress
            )

    def test_versions_do_not_mix_pages(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self.assertEqual(self.download(OutputFormat.IMAGES, tmpdir), (3, 0))
            folders = [p for p in (Path(tmpdir) / "T").iterdir() if p.is_dir()]
            self.assertEqual(len(folders), 3)
            for folder in folders:
                _group, colour, pages = VERSIONS[int(folder.name.rsplit("_", 1)[1])]
                files = list(folder.iterdir())
                self.assertEqual(len(files), pages)
                for file in files:
                    with Image.open(file) as image:
                        self.assertEqual(image.convert("RGB").getpixel((0, 0)), colour)

    def test_archives_do_not_overwrite_each_other(self):
        for output_format in (OutputFormat.CBZ, OutputFormat.PDF):
            with self.subTest(output_format), tempfile.TemporaryDirectory() as tmpdir:
                self.assertEqual(self.download(output_format, tmpdir), (3, 0))
                files = list((Path(tmpdir) / "T").glob(f"*.{output_format.value}"))
                self.assertEqual(len(files), 3)

    def test_unique_chapters_keep_existing_names(self):
        chapters = [Chapter(1, "1", group_name="A"), Chapter(2, "2", group_name="A")]
        assign_unique_folder_names(chapters)
        self.assertEqual(
            [c.get_safe_folder_name() for c in chapters], ["Chapter_1", "Chapter_2"]
        )


if __name__ == "__main__":
    unittest.main()
