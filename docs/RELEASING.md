# 维护者发布检查清单

这里记录从源码构建和验证的步骤。工作分支中的功能不代表已发布版本。发布前请查看已有标签和 [GitHub Releases](https://github.com/ChenjieXu/babeldoc-desktop/releases)，选择新的版本号。

## 发布前核对

1. 核对 `src/version.py`、`pyproject.toml`、`uv.lock`、`resources/version_info.txt` 和 `CHANGELOG.md`。同时更新 Windows 的数字版本和字符串版本。
2. 从干净的检出目录运行[开发检查和文档构建](development.md)。检查提交内容是否包含私人 PDF、术语表、凭据、日志或打包缓存。
3. 从普通分支手动触发 **Release** 工作流，检查各平台的构建产物。工作流限定仅在标签引用上执行发布作业。
4. 下载产物，检查压缩包结构、架构、版本、应用图标以及主窗口和子进程启动。使用公开样例验证一页翻译、批量取消和多次启动。

## 验证安装后的 Wheel

以下命令使用 Bash，在临时检出目录内执行。同步时排除当前项目，再把构建后的 Wheel 安装进该环境。验证脚本检查入口、版本、图标和样式表，并从临时目录启动窗口和子进程。

```bash
uv sync --locked --extra dev --no-install-project --python 3.12
uv build --wheel --out-dir wheelhouse --clear
uv pip install --no-deps wheelhouse/*.whl
uv pip check
uv run --no-sync python -I scripts/verify_wheel.py
```

## 单独构建桌面应用

使用另一份干净检出和全新的虚拟环境。BabelDOC 引入 `opencv-python-headless`，RapidOCR 1.4.4 声明依赖 `opencv-python`。两者都安装为 `cv2`，安装顺序可能改变打包内容。桌面界面由 PySide6 提供，原生构建只保留 [OpenCV 无界面版](https://pypi.org/project/opencv-python/)，避免在 Linux 额外打入 Qt 5。

```bash
uv sync --locked --extra dev --no-install-package opencv-python --python 3.12
uv run --no-sync python -I scripts/verify_native_opencv.py
uv run --no-sync python build.py
```

这里的[部分安装](https://docs.astral.sh/uv/concepts/projects/sync/#partial-installations)仅用于 PyInstaller。这个环境中 `uv pip check` 会报告 RapidOCR 缺少名为 `opencv-python` 的发行包。打包前的脚本会检查 `cv2` 只有一个提供方，并用 RapidOCR 实际转换灰度图。上面的 Wheel 检查仍应使用完整环境并通过 `uv pip check`。不要在两种环境间复用 `.venv`。

## 构建目标

| 平台 | 运行器 | 文件后缀 |
| --- | --- | --- |
| macOS Apple Silicon | `macos-15` | `macos-arm64.zip` |
| macOS Intel | `macos-15-intel` | `macos-x64.zip` |
| Windows x64 | `windows-latest` | `windows-x64.zip` |
| Linux x64 | `ubuntu-22.04` | `linux-x64.tar.gz` |
| Python | `ubuntu-22.04` | `.whl` |
| 离线手册 | `ubuntu-22.04` | `manual.zip` |

当前 macOS 产物使用临时签名维持包完整性，尚未配置 Apple Developer ID 签名或公证。Windows 产物尚未配置 Authenticode 签名。

## 在分支上预演发布

在普通分支手动运行 **Release**，等待 **Check release assets** 完成。它使用只读权限，要求四个桌面包、一份离线手册和一个 Wheel 的文件名与目标版本匹配，并拒绝缺少或多余的文件。校验通过后可在工作流附件中下载 `Release-checksums`。分支预演不会创建 GitHub Release。

生成清单前，脚本还会读取压缩包并检查以下内容。

- Wheel 只含一个对应版本的 `.dist-info/METADATA`，项目名与版本均匹配。
- 离线手册的首页、示例 PDF 和 CSV 术语表均存在且非空。构建阶段另用 `python scripts/verify_manual.py manual` 检查搜索资源、外部脚本和站点根路径。
- 更新 Material 或搜索语言后，断网打开解压目录中的 `manual/index.html`，搜索“翻译”和“BabelDOC”，确认能进入对应章节。主题的搜索 Worker 和语言脚本由 `scripts/offline_manual.py` 打包。
- 桌面启动文件的格式与目标架构匹配。Linux 和 macOS 需保留可执行权限，macOS 还需同时匹配两个 Bundle 版本字段。当前 macOS 分架构构建，若改用通用二进制，请同步更新检查和测试。

组装检查不启动程序。Windows 产品版本由 Windows 构建作业验证，组装时不会从 Windows、Linux 或手册中重新推断版本。

本地复核时，将六份构建产物的外层 Actions 压缩包解开，把内层原始文件放进同一个空目录 `release-assets/`，不要解压内层安装包。另将 `Release-checksums` 解到项目根目录。以下命令在 Bash 中运行。

```bash
version="$(python3 -c 'from src.version import __version__; print(__version__)')"
python3 scripts/release_checksums.py release-assets "$version" > local-sha256.txt
diff -u SHA256SUMS.txt local-sha256.txt
```

如有差异，先核对下载的构建编号和提交，检查缺失或损坏的文件。不要混用分支预演与标签构建的附件。只有标签作业具有发布写权限，上传前会再次对照清单校验下载的六个文件。

## 归档、许可和说明

- **Release** 在各自平台的锁定环境中运行 `scripts/collect_licenses.py notices`。归档内的 `notices/INDEX.md` 记录构建环境，不能用包数量推断实际二进制组件数量。请另查 `third_party/`、`THIRD_PARTY_NOTICES.md` 和对应版本的上游许可。
- 核对 ZIP 或 tar.gz 中的程序、LICENSE、组件声明与清单。确保没有用户目录、配置、翻译缓存、密钥和私人样稿。文档中允许的演示文件仅为 `field-notes.pdf` 和 `field-terms.csv`。
- 标签对应的变更记录会成为 GitHub Release 正文。请在提交前确认标题格式为 `## [版本号] - 日期` 并检查正文、校验步骤和已知限制。标签发布时，缺少对应章节或正文仅含空白都会中止发布。
- 分支构建仅上传供核验的临时产物。若需要检查 macOS 签名，可使用 `codesign --verify --deep --strict BabelDOC.app` 和 `codesign -dv BabelDOC.app`。临时签名无法证明开发者身份。如需 Apple 公证，请参考[官方公证说明](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)，使用受控签名环境并保护私钥。

## Publish

通过验证并确认要公开发布后，维护者可在已审核的提交上执行以下命令。标签必须等于小写 v 加上运行时版本号。若标签已经存在，先停止并检查版本记录。

```bash
version="$(uv run --no-sync python -c 'from src.version import __version__; print(__version__)')"
git tag -a "v$version" -m "BabelDOC Desktop v$version" &&
  git push origin "v$version"
```

推送版本标签会触发 `.github/workflows/release.yml`。各平台构建完成后，发布作业会汇总文件，生成 `SHA256SUMS.txt`，再创建 GitHub Release。对已有标签重新运行发布作业时，如果目标版本已经存在，任务会停止以保护原附件。发布后请核对实际附件和校验值。
