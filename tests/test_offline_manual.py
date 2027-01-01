"""The downloadable manual must work from file:// without a network."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.verify_manual import verify


class OfflineManualTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "search").mkdir()
        for script in ("worker.js", "search_index.js"):
            (self.root / "search" / script).write_text("/* local */")
        self.index = self.root / "index.html"
        self.page = '<script src="search/worker.js"></script>'

    def test_readers_can_follow_explicit_web_links(self):
        self.index.write_text(self.page + '<a href="https://example.org">Read</a>')
        verify(self.root)

    def test_implicit_network_and_absolute_paths_are_rejected(self):
        self.index.write_text(self.page)
        for resource in (
            '<script src="https://unpkg.com/iframe-worker/shim"></script>',
            '<a data-md-component="source" href="https://github.com/test/test">Stars</a>',
            '<img src="//example.org/logo.png">',
            '<link rel="stylesheet" href="/styles.css">',
            '<a href="/index.html">Home</a>',
        ):
            with self.subTest(resource=resource), self.assertRaises(ValueError):
                (self.root / "other.html").write_text(self.page + resource)
                verify(self.root)

    def test_missing_worker_or_empty_index_stops_build(self):
        self.index.write_text("<p>Home</p>")
        with self.assertRaises(ValueError):
            verify(self.root)
        self.index.write_text(self.page)
        (self.root / "search/search_index.js").write_text("")
        with self.assertRaises(ValueError):
            verify(self.root)
