<div align="center">
  <img src="docs/assets/logo.png" width="86" alt="" />
  <h1>BabelDOC Desktop</h1>
  <p><strong>Preview a page, check the translation, then process the rest of your PDFs.</strong></p>
  <p><a href="README.md">简体中文</a> · <a href="https://github.com/ChenjieXu/babeldoc-desktop/releases/latest">Downloads</a> · <a href="https://babeldoc.xiaolaohu.space/">Manual (中文)</a> · <a href="https://github.com/ChenjieXu/babeldoc-desktop/issues">Issues</a> · <a href="CONTRIBUTING.md">Contributing</a></p>
</div>

![Queue, destination and language controls in a single window](docs/assets/app-overview.png)

BabelDOC Desktop combines [BabelDOC](https://github.com/funstory-ai/BabelDOC) with a native PySide6 interface. Preview PDFs locally and connect an OpenAI-compatible translation service. Export bilingual PDFs with side-by-side or alternating pages, translated-only PDFs, or both. The interface and detailed manual are currently in Chinese. This guide includes the Chinese labels you will see.

## Install a desktop build

Download the archive for your computer and `SHA256SUMS.txt` from the [same release](https://github.com/ChenjieXu/babeldoc-desktop/releases). Compare the downloaded archive’s SHA-256 digest with its entry before extracting. Python is bundled. You provide the translation service. The first run may download layout models and fonts.

| Platform | Filename ends in | After extracting |
| --- | --- | --- |
| macOS on Apple silicon | `macos-arm64.zip` | Move `BabelDOC.app` to Applications |
| macOS on Intel | `macos-x64.zip` | Move `BabelDOC.app` to Applications |
| Windows x64 | `windows-x64.zip` | Run `BabelDOC.exe` |
| Linux x64 | `linux-x64.tar.gz` | Open a terminal in the extracted directory and run `./BabelDOC` |

For the offline Chinese manual and examples, extract the archive ending in `manual.zip` and open `manual/index.html`.

The macOS builds carry ad hoc signatures and have not been notarized by Apple. Windows builds have no Authenticode signature. Your computer may block the app even when the checksum matches. Follow your device policy. If desktop builds are restricted, check with your administrator before choosing another installation method.

Before upgrading, quit all instances and keep your previous installer. Back up `~/.config/babeldoc-desktop/settings.json` on macOS or Linux, or `%APPDATA%\babeldoc-desktop\settings.json` on Windows, in a private location. The fallback folder is `~/.babeldoc-desktop/`. To roll back, close both versions, preserve the newer settings separately and restore a copy of your original backup. A file named `settings.json.bak` may contain damaged data and plaintext credentials. Check the [changelog](CHANGELOG.md) for differences between releases and the current checkout.

For offline reading, extract the entire `BabelDOC-v0.4.1-manual.zip` archive and open `manual/index.html`. Search for “重试” (retry) to find the recovery steps in the Chinese manual. You can use this manual with the 0.4.0 app.

### Install the published Python wheel

For a Python installation, download the wheel from the [v0.4.1 release](https://github.com/ChenjieXu/babeldoc-desktop/releases/tag/v0.4.1) and verify its checksum. From a new directory containing the wheel, run these commands on macOS or Linux with [uv](https://docs.astral.sh/uv/). The first installation downloads dependencies.

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python ./babeldoc_desktop-0.4.1-py3-none-any.whl
uv pip check --python .venv/bin/python
.venv/bin/babeldoc-desktop
```

On Windows, use `.venv\Scripts\python.exe` and launch `.\.venv\Scripts\babeldoc-desktop.exe` in PowerShell. Separate environments share the same user settings. For reproducible dependencies, use the matching source tag and its lockfile.

## Translate one page

Download the [fictional river survey](https://babeldoc.xiaolaohu.space/assets/field-notes.pdf) and its [English to Simplified Chinese glossary](https://babeldoc.xiaolaohu.space/assets/field-terms.csv).

1. Open **设置 → 模型与服务**. Enter a model identifier, a base URL and credentials for an OpenAI-compatible Chat Completions endpoint. For a running local Ollama service, use `http://localhost:11434/v1`, an installed model name including its tag, and `ollama` as a placeholder if authentication is disabled. Click **保存设置**.
2. Drop the PDF or press ⌘O / Ctrl+O. Choose **预览**, go to page 2 and click **用当前页设置翻译范围**. All files in a batch share the page range.
3. Select English → 简体中文. Set **输出模式** to bilingual only. Choose the CSV under **术语表**, then uncheck **自动提取术语** to try just the glossary. Check the destination under **保存位置**. Click **开始翻译**.
4. Open **翻译结果**. Check that the translation preserves the maximum reading of 47 cm. Look for 水位 and 河流水尺 as translations of “water level” and “river gauge”. For a full translation, add the file again, clear the range and choose a fresh destination.

<details>
<summary>See the page picker and results</summary>

![Choose the second page of the survey](docs/assets/preview.png)
![Retry just the failed report or run both queued PDFs](docs/assets/retry.png)
![Search the current session and open a file or its folder](docs/assets/results.png)

</details>

A page range like `1-5, 8` covers pages 1 through 5 and page 8. Files are saved next to each input by default. If several files would produce the same output, split the batch or use separate directories. Existing files require confirmation. Completed files leave the queue. On failure, **仅重试失败项** retries just the failed PDF with your current settings. **翻译队列** submits it along with all waiting files. A retry may incur new charges. After cancellation, check the output folder before restarting. Updates are manual. Keep your previous installer and back up settings before replacing it. The result list lasts for the current session only.

## Privacy

The configured translation and terminology services can receive document text and may charge for requests. An optional remote layout service receives page images. Translation caches can contain source text and translations. Check every endpoint before processing sensitive material.

Enter `env:BABELDOC_API_KEY` in the API key field to read the value from the environment of the running application. Literal keys are stored in plaintext. Keep settings, logs, documents and caches out of public issues. See [private reporting](SECURITY.md).

## Run from source

With [uv](https://docs.astral.sh/uv/) installed, run these commands from the checkout. Use Python 3.12 for development. The supported runtime range is 3.10–3.12.

```sh
git clone https://github.com/ChenjieXu/babeldoc-desktop.git
cd babeldoc-desktop
uv sync --locked --extra dev --python 3.12
uv run --no-sync python run.py
```

```sh
uv run --no-sync ruff check .
uv run --no-sync python -m unittest discover -s tests -v
```

With local BabelDOC assets available, run `uv run --no-sync python scripts/verify_pipeline.py --loopback`. This exercise uses a temporary local HTTP endpoint and synthetic text. It checks parsing, layout, client requests and PDF output without a provider account.

Read the [development guide](https://babeldoc.xiaolaohu.space/development/), [design notes](DESIGN.md) and [contribution guide](CONTRIBUTING.md). Licensed under [AGPL-3.0-only](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md).
