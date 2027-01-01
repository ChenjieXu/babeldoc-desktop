# Changelog

All notable changes to BabelDOC Desktop are documented here.

## [0.4.1] - 2027-01-01

离线手册不再向外部站点加载搜索脚本或查询仓库统计。完整解压 `BabelDOC-v0.4.1-manual.zip` 后打开 `manual/index.html`，断网也能搜索“重试”。使用 0.4.0 桌面版的用户只需更新手册。翻译流程和配置格式保持不变。

The Chinese manual now bundles its search engine and language files. Extract the entire manual ZIP and open `manual/index.html` to search offline. Users of the 0.4.0 desktop app can update just the manual.

## [0.4.0] - 2027-01-01

一批 PDF 中有一份失败时，核对模型和保存目录，选择 **仅重试失败项**。已经成功的文件不会再次提交，未开始的文件继续等待。选择 **翻译队列** 会依次提交所有剩余文档。重试使用当前设置，可能再次计费。

- 导入时可以取消检查。同一个文件的硬链接只入队一次。离线手册附示例 PDF 和术语表。
- 升级前请退出旧版，备份设置与原安装包。用本次发布的 SHA256SUMS.txt 校验附件。macOS 使用临时签名，未经 Apple 公证。Windows 未使用 Authenticode 签名。
- [使用说明](https://babeldoc.xiaolaohu.space/translation/) · [English guide](https://github.com/ChenjieXu/babeldoc-desktop/blob/v0.4.0/README.en.md)

### Batch recovery and upgrades

- Retry one failed PDF with current settings or continue the whole queue. Pending inputs and existing session results are protected during retry. Repeated requests may incur charges.
- Keep a settings backup. macOS builds are ad hoc signed without notarization and Windows builds are unsigned. Source installs use Python 3.10–3.12.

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
