"""Check that file:// manuals do not depend on a CDN or a web server."""

from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import urlsplit


class ManualPage(HTMLParser):
    def __init__(self, page: Path):
        super().__init__()
        self.page = page
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if fields.get("data-md-component") == "source":
            raise ValueError(f"{self.page.name}: live repository statistics")
        for name in ("src", "href"):
            url = fields.get(name)
            if not url:
                continue
            parsed = urlsplit(url)
            if parsed.scheme or parsed.netloc:
                if tag == "a" or (tag == "link" and fields.get("rel") == "canonical"):
                    continue
                raise ValueError(f"{self.page.name}: external asset {url}")
            if parsed.path.startswith("/"):
                raise ValueError(f"{self.page.name}: absolute path {url}")
            if tag == "script" and name == "src":
                self.scripts.append((self.page.parent / parsed.path).resolve())


def verify(site: Path):
    worker = site / "search/worker.js"
    for required in (site / "index.html", site / "search/search_index.js", worker):
        if not required.stat().st_size:
            raise ValueError(f"Empty {required.name}")
    for page in site.rglob("*.html"):
        parser = ManualPage(page)
        parser.feed(page.read_text(encoding="utf-8"))
        if worker.resolve() not in parser.scripts:
            raise ValueError(f"Missing offline worker in {page.name}")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
