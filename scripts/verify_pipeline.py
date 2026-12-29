"""Exercise ONNX, translation and PDF output without contacting a remote service.

Run with the project's Python: python scripts/verify_pipeline.py [--assets DIR] [--loopback]
"""

import argparse
from collections import Counter
from contextlib import contextmanager, ExitStack
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
import secrets
import shutil
from socketserver import TCPServer
import subprocess
import sys
import tempfile
from threading import Thread
from unittest.mock import patch


SAMPLES = (("Atlas", "星图记录完成。"), ("River", "河流记录完成。"))
PARAGRAPH_ROWS = range(145, 635, 98)


def block_network(event: str, args: tuple) -> None:
    # Also permits Windows asyncio's loopback socket pair. Do not allow hostnames.
    if event == "socket.connect":
        host = args[1][0]
    elif event == "socket.getaddrinfo":
        host = args[0]
    elif event == "socket.sendto":
        raise RuntimeError("Datagrams are disabled for this offline check")
    else:
        return
    if host not in ("127.0.0.1", "::1"):
        raise RuntimeError("External network access is disabled for this check")


def fixture_reply(body: dict) -> tuple[str, list[str]]:
    """Answer only BabelDOC 0.5.22's batched paragraph request for this fixture."""
    if body["model"] != "offline" or body["messages"][-1]["role"] != "user":
        raise ValueError("Unexpected model or role")
    prompt = body["messages"][-1]["content"]
    inputs = json.loads(prompt.rsplit("## Here is the input:", 1)[1])
    outputs, titles = [], []
    for item in inputs:
        text = item["input"]
        for source, target in SAMPLES:
            if source in text:
                titles.append(source)
                # Respect BabelDOC's output-to-input token ratio for longer paragraphs.
                if len(text) > 75:
                    target += "两名观察员在稳定的环境下完成了本次测量。"
                outputs.append({"id": item["id"], "output": target})
                break
        else:
            raise ValueError("Unknown fixture paragraph")
    if not outputs:
        raise ValueError("No paragraphs")
    return json.dumps(outputs, ensure_ascii=False), titles


@contextmanager
def loopback_endpoint():
    """Use an ephemeral port and token, never the caller's provider settings."""
    key = secrets.token_hex(16)
    seen = []

    class Handler(BaseHTTPRequestHandler):
        timeout = 3

        def log_message(self, format, *args):
            pass

        def do_POST(self):
            if self.path != "/v1/chat/completions":
                return self.send_error(404)
            if self.headers.get("Authorization") != f"Bearer {key}":
                return self.send_error(401)
            try:
                size = int(self.headers["Content-Length"])
                if not 0 < size <= 65536:
                    raise ValueError
                content, titles = fixture_reply(json.loads(self.rfile.read(size)))
            except (AttributeError, IndexError, KeyError, TypeError, ValueError):
                return self.send_error(400)
            seen.extend(titles)
            response = {
                "id": "chatcmpl-offline",
                "object": "chat.completion",
                "created": 1,
                "model": "offline",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": content},
                        "finish_reason": "stop",
                    }
                ],
            }
            data = json.dumps(response).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with TCPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_address[1]}/v1", key, seen
        finally:
            server.shutdown()
            thread.join()


def copy_assets(source: Path) -> None:
    from babeldoc.assets.assets import generate_all_assets_file_list, verify_file
    from babeldoc.const import CACHE_FOLDER

    assert CACHE_FOLDER.resolve() == Path.cwd() / ".cache" / "babeldoc"
    manifest = generate_all_assets_file_list()
    for group in ("models", "fonts", "tiktoken"):
        destination = CACHE_FOLDER / group
        destination.mkdir(parents=True, exist_ok=True)
        for item in manifest[group]:
            name = item["name"]
            if group == "models" and not name.startswith("doclayout_"):
                continue  # OCR is not needed for generated text.
            path = source / group / name
            if not path.is_file() or not verify_file(path, item["sha3_256"]):
                raise SystemExit(
                    f"Missing or invalid BabelDOC asset: {path}\n"
                    "Use --assets DIR with a populated cache. No download attempted."
                )
            shutil.copyfile(path, destination / name)


def run_fixture(*, loopback: bool) -> None:
    import pymupdf
    from babeldoc.translator import translator
    from PySide6.QtCore import QCoreApplication

    from src.models.translation import TranslationConfig
    from src.services.translation_service import TranslationWorker

    class FixedTranslator(translator.BaseTranslator):
        name = "offline-fixture"

        def __init__(self, lang_in, lang_out, ignore_cache, model, **kwargs):
            super().__init__(lang_in, lang_out, ignore_cache)
            self.model = model

        def do_llm_translate(self, text, rate_limit_params=None):
            raise NotImplementedError  # Select BabelDOC's paragraph translator.

        def do_translate(self, text, rate_limit_params=None):
            return next(target for source, target in SAMPLES if source in text)

    source = Path.cwd() / "fixture.pdf"
    with pymupdf.open() as document:
        for title, _ in SAMPLES:
            page = document.new_page(width=595, height=842)
            page.insert_text(
                (64, 95), f"{title} field report", fontsize=24, fontname="hebo"
            )
            for y in PARAGRAPH_ROWS:
                page.insert_textbox(
                    (64, y, 525, y + 90),
                    f"{title} observations were collected under stable conditions. "
                    "The measurements were taken during a quiet afternoon in the field. "
                    "Two readers checked the figures after the session.",
                    fontsize=12,
                    fontname="tiro",
                )
        document.save(source)

    app = QCoreApplication([])
    results, errors = [], []
    seen = []
    with ExitStack() as stack:
        if loopback:
            url, key, seen = stack.enter_context(loopback_endpoint())
        else:
            url, key = None, ""
            stack.enter_context(
                patch.object(translator, "OpenAITranslator", FixedTranslator)
            )
        worker = TranslationWorker(
            TranslationConfig(
                input_file=str(source),
                output_dir=str(Path.cwd()),
                lang_in="en",
                lang_out="zh",
                model="offline",
                api_key=key,
                base_url=url,
                ignore_cache=True,
                watermark_mode="no_watermark",
            )
        )
        worker.translation_finished.connect(results.append)
        worker.error_occurred.connect(errors.append)
        worker.start()
        worker.wait()
        app.processEvents()
    if errors or len(results) != 1:
        raise SystemExit(f"Translation failed: {errors or 'missing result'}")

    expected = {title: 1 + len(PARAGRAPH_ROWS) for title, _ in SAMPLES}
    if loopback and Counter(seen) != expected:
        raise SystemExit(
            f"Unexpected paragraph counts: {dict(Counter(seen))} (expected {expected})"
        )

    for name in ("monoPdfPath", "dualPdfPath"):
        with pymupdf.open(results[0][name]) as document:
            assert len(document) == 2, f"{name}: expected two pages"
            for index, (original, translated) in enumerate(SAMPLES):
                text = "".join(str(document[index].get_text()).split())
                if text.count(translated) != expected[original]:
                    raise SystemExit(f"{name}: page {index + 1} missing translations")
                assert (original in text) == (name == "dualPdfPath"), name
    mode = f"OpenAI loopback, {len(seen)} paragraphs" if loopback else "offline stub"
    print(f"Verified two pages each of monolingual and bilingual output ({mode}).")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--assets", type=Path, default=Path.home() / ".cache" / "babeldoc"
    )
    parser.add_argument(
        "--loopback",
        action="store_true",
        help="Use the real OpenAI-compatible client against a local fixture service.",
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        env = {
            key: os.environ[key]
            for key in ("PATH", "SYSTEMROOT", "WINDIR")
            if key in os.environ
        }
        env.update(
            dict.fromkeys(
                ("HOME", "APPDATA", "USERPROFILE", "TMP", "TEMP", "TMPDIR"), tmp
            )
        )
        env["BABELDOC_VERIFY_MODE"] = "loopback" if args.loopback else "stub"
        env["BABELDOC_VERIFY_ASSETS"] = str(args.assets.expanduser().resolve())
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(Path(__file__).resolve())],
                env=env,
                cwd=tmp,
                timeout=120,
            )
        except subprocess.TimeoutExpired:
            raise SystemExit("Offline pipeline timed out after 120 seconds") from None
        raise SystemExit(result.returncode)


if __name__ in {"__main__", "__mp_main__"} and "BABELDOC_VERIFY_ASSETS" in os.environ:
    sys.addaudithook(block_network)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    if __name__ == "__main__":
        assert sys.flags.isolated and Path.home().samefile(Path.cwd())
        copy_assets(Path(os.environ["BABELDOC_VERIFY_ASSETS"]))
        run_fixture(loopback=os.environ["BABELDOC_VERIFY_MODE"] == "loopback")
elif __name__ == "__main__":
    main()
