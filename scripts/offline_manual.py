"""Keep Material's search worker and its language scripts usable from file://."""

from base64 import b64encode
import json
from pathlib import Path

from mkdocs.plugins import event_priority


def _script(data):
    return "data:text/javascript;base64," + b64encode(data).decode("ascii")


@event_priority(-100)
def on_post_build(*, config):
    site = Path(config.site_dir)
    index = site / "search/search_index.json"
    index.with_suffix(".js").write_text(
        "var __index = " + index.read_text(encoding="utf-8"), encoding="utf-8"
    )
    # The web server's 404 page uses absolute paths that are invalid on disk.
    (site / "404.html").unlink(missing_ok=True)

    js = site / "assets/javascripts"
    (worker,) = (js / "workers").glob("search.*.min.js")
    # Workers cannot load scripts from file://. Supply only the local zh/en assets.
    scripts = {
        f"../lunr/min/lunr.{name}.min.js": _script(
            (js / f"lunr/min/lunr.{name}.min.js").read_bytes()
        )
        for name in ("stemmer.support", "zh", "multi")
    }
    bootstrap = (
        f"const assets = {json.dumps(scripts)};\n"
        "const load = importScripts.bind(self);\n"
        "self.importScripts = (...urls) => load(...urls.map(url => assets[url]));\n"
    )
    url = _script(bootstrap.encode() + worker.read_bytes())

    # The offline template loads this after Material's config, before its bundle.
    (site / "search/worker.js").write_text(
        "(() => {\n"
        '  const el = document.getElementById("__config");\n'
        "  const config = JSON.parse(el.textContent);\n"
        f"  config.search = {json.dumps(url)};\n"
        "  el.textContent = JSON.stringify(config);\n"
        "})();\n",
        encoding="utf-8",
    )
