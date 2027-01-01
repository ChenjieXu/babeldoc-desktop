# Changelog

All notable changes to BabelDOC Desktop are documented here.

## [Unreleased]

- Check PDFs in the background, support cancelling an import before it reaches the queue, and create row controls as users scroll.
- Keep an unrecognized model selection unset until the user chooses a destination. Show the recovery filename if damaged settings are moved aside.
- Check for external edits before saving, serialize desktop writers, and request a directory sync after replacing settings on POSIX.

- Accept full-width page numbers and warn before selecting glossary paths containing commas.
- Reject output paths that are hard links to inputs or other outputs before starting a batch.
- Run offline tests on Python 3.10 and verify the complete release manifest in branch rehearsals and tagged builds.

## [0.3.0] - 2026-12-29

先预览 PDF 的一页，再为整批文档指定翻译范围和保存位置。新版可搜索本次会话中的译文，失败或取消后会保留未处理文档。

- [试译指南与配套样例](https://babeldoc.xiaolaohu.space/getting-started/) · [English guide](https://github.com/ChenjieXu/babeldoc-desktop/blob/v0.3.0/README.en.md)
- 下载与系统匹配的压缩包，按同一版本的 SHA256SUMS.txt 校验。macOS 包使用临时签名，未经 Apple 公证。Windows 包未使用 Authenticode 签名。
- 本次沿用现有设置。密钥可改填环境变量引用。直接填写的密钥仍会以明文保存在本机。

**Compatibility** · Use Python 3.10–3.12 for source installs. Desktop archives include Python. macOS builds are ad hoc signed without notarization. Windows builds are unsigned.

### Added

- Local PDF preview with page selection, searchable session results and per-batch output destinations.
- Light and dark themes, a persistent action area and a summary of pages, output types and destination.
- Environment variable references for API keys, private reporting guidance and a contributor guide.
- Pull request checks, isolated wheel validation and an offline PDF pipeline check.

### Changed

- Validate queue inputs, page ranges and output conflicts before starting. Ask before replacing existing outputs.
- Retain unfinished documents on cancellation or failure and wait for worker shutdown before continuing.
- Use a shared theme and package only required application assets. Target Python 3.10 through 3.12.

### Fixed

- Release preview file handles immediately on Windows.
- Isolate temporary work per document so split processing cannot clear an existing folder with the same name.
- Prevent credential reuse across independent terminology connections and recover from failed settings writes.
- Preserve translated-first layout and distinguish watermarked and unwatermarked files with BabelDOC 0.5.22.

## [0.2.0] - 2026-07-17

### Added

- Redesigned translation workspace with task-level language, model, page, output and glossary controls.
- Grouped settings navigation for models, translation quality, PDF output, document processing and advanced options.
- Independent terminology-extraction model configuration.
- Cross-platform GitHub Actions release packaging for macOS, Windows and Linux.
- Versioned release assets, Python wheel and SHA256 checksums.

### Fixed

- Prevented PyInstaller multiprocessing children from creating extra macOS windows and Dock icons.
- Saved results beside the source PDF when no custom output directory is configured.
- Removed the terminal-backed raw macOS executable from release output.
- Corrected page-range and output-mode field alignment.
- Hardened settings migration, atomic writes and packaged resource discovery.

### Changed

- Replaced the previous Tauri/Vue implementation with a native PySide6 application.
- Updated the visual system to a compact desktop control-panel layout.
