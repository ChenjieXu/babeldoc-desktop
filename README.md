<div align="center">
  <img src="docs/assets/logo.png" width="86" alt="" />
  <h1>BabelDOC Desktop</h1>
  <p><strong>在本机预览 PDF，用自己的模型生成双语对照和单语译文。</strong></p>
  <p>
    <a href="README.en.md">English</a> ·
    <a href="https://github.com/ChenjieXu/babeldoc-desktop/releases/latest"><strong>下载桌面版</strong></a> ·
    <a href="https://babeldoc.xiaolaohu.space/">使用手册</a> ·
    <a href="https://github.com/ChenjieXu/babeldoc-desktop/issues">反馈问题</a> ·
    <a href="CONTRIBUTING.md">参与开发</a>
  </p>
  <p>
    <a href="https://github.com/ChenjieXu/babeldoc-desktop/releases"><img src="https://img.shields.io/github/v/release/ChenjieXu/babeldoc-desktop?color=225bd4" alt="最新版本" /></a>
    <a href="https://github.com/ChenjieXu/babeldoc-desktop/actions/workflows/ci.yml"><img src="https://github.com/ChenjieXu/babeldoc-desktop/actions/workflows/ci.yml/badge.svg?branch=master" alt="CI" /></a>
    <a href="https://babeldoc.xiaolaohu.space/"><img src="https://github.com/ChenjieXu/babeldoc-desktop/actions/workflows/pages.yml/badge.svg?branch=master" alt="文档构建" /></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0--only-215bd4" alt="AGPL-3.0-only" /></a>
  </p>
</div>

![翻译工作台中的三份文档、页码范围、语言方向和保存位置](docs/assets/app-overview.png)

BabelDOC Desktop 是一款基于 [BabelDOC](https://github.com/funstory-ai/BabelDOC) 和 [PySide6](https://doc.qt.io/qtforpython/) 的 PDF 翻译工具。它在桌面上完成排队、选页、排版和文件管理，翻译使用你配置的 OpenAI 兼容服务。适合需要对照原文阅读论文、报告和技术手册的用户。

## 下载

从 [GitHub Releases](https://github.com/ChenjieXu/babeldoc-desktop/releases/latest) 下载对应的压缩包。桌面版已包含 Python，翻译模型需单独配置。首次使用可能需要联网下载布局模型和字体。

| 系统 | 找到这个文件后缀 | 解压后 |
| --- | --- | --- |
| macOS · Apple 芯片 | `macos-arm64.zip` | 将 `BabelDOC.app` 移到应用程序 |
| macOS · Intel | `macos-x64.zip` | 将 `BabelDOC.app` 移到应用程序 |
| Windows · x64 | `windows-x64.zip` | 运行 `BabelDOC.exe` |
| Linux · x64 | `linux-x64.tar.gz` | 在解压目录运行 `./BabelDOC` |

需要离线阅读时，下载同页的 `manual.zip` 结尾的压缩包，完整解压并打开 `manual/index.html`。

请用同一版本中的 `SHA256SUMS.txt` [校验下载文件](https://babeldoc.xiaolaohu.space/getting-started/)。macOS 包采用临时签名，未经 Apple 公证。Windows 包未使用 Authenticode 签名。即使文件校验一致，系统仍可能阻止启动。请遵守设备策略，按[安装指南](docs/getting-started.md)选择获准的安装方式。升级前先[备份设置并保留旧版](docs/upgrading.md)。本文对应当前源码，具体下载版本请核对[变更记录](CHANGELOG.md)。

要离线查阅，下载同一发布页的 `BabelDOC-v0.4.1-manual.zip`。完整解压后打开 `manual/index.html`，可断网搜索“重试”并查看截图和样例。使用 0.4.0 应用时也可单独更新手册。

## 用两页样例试译一页

[下载河流水位记录 PDF](https://babeldoc.xiaolaohu.space/assets/field-notes.pdf) · [下载配套术语表 CSV](https://babeldoc.xiaolaohu.space/assets/field-terms.csv)

1. **配置模型。** 在 **设置 → 模型与服务** 选择服务商，填写可用的模型名称、Base URL 和密钥。可连接本机 Ollama 或远程服务，详见[配置示例](https://babeldoc.xiaolaohu.space/configuration/)。
2. **找一页正文。** 拖入 `field-notes.pdf`，或按 ⌘O / Ctrl+O 添加。点击 **预览**，翻到第 2 页，选择 **用当前页设置翻译范围**。
3. **设置术语。** 选择 English → 简体中文和仅双语输出，导入 `field-terms.csv`，暂时关闭自动提取术语。确认左下角的页码和保存位置后开始翻译。
4. **核对结果。** 打开译文，检查第二页中的 `water level`、`river gauge` 和最高读数 `47 cm`。要翻译整份文档，请重新添加文件，清空页码并选择新的保存位置。

<details>
<summary>查看选页、译文检索和深色界面</summary>

![预览第二页并将页码应用到队列](docs/assets/preview.png)
![按名称、目录或类型在本次会话中查找译文](docs/assets/results.png)
![批量翻译暂停后，可仅重试失败文档或继续翻译整个队列](docs/assets/retry.png)
![深色主题下的空工作台](docs/assets/workspace-dark.png)

</details>

## 批量处理时需要知道的事

- **页码共用。** `1-5, 8` 表示第 1 至 5 页和第 8 页。若各份报告正文从不同页开始，请分批处理。
- **选择阅读方式。** 可左右并排或按页交替，调整原文、译文的先后顺序，也能同时生成单语版。
- **保护旧文件。** 默认在各自源文件旁保存。不同目录的同名 PDF 集中导出时可能重名，应用会阻止冲突。已有输出文件须确认后才会继续。
- **只重试一份。** 批次遇错会暂停。修正设置后选择 **仅重试失败项**，其余文档保持待处理。选择 **翻译队列** 才会连同其余文档一起提交。重试可能再次计费。退出程序前请记下保存位置，结果列表仅保留本次会话。

[完整翻译流程](https://babeldoc.xiaolaohu.space/translation/) · [设置保留规则](https://babeldoc.xiaolaohu.space/configuration/) · [排查失败与恢复](https://babeldoc.xiaolaohu.space/troubleshooting/) · [从旧版本升级](https://babeldoc.xiaolaohu.space/upgrading/)

## 文档会发到哪里

PDF 预览在本机完成。翻译和术语提取会把内容发给所选服务，启用远程布局服务还会发送页面图像。远程服务可能收费。本机也可能保存译文缓存。处理敏感文档前请阅读[安全与隐私](https://babeldoc.xiaolaohu.space/security/)。

建议在密钥字段填写 `env:BABELDOC_API_KEY`，并在启动应用的环境中设置该变量。直接填写的密钥会以明文保存在本机。请勿在公开 Issue 中附上原始 PDF、设置或日志。涉及泄露风险时请使用[私密报告流程](SECURITY.md)。

## 从源码运行

支持 Python 3.10 至 3.12，推荐使用 [uv](https://docs.astral.sh/uv/) 和 Python 3.12。已解压源码的用户在项目根目录执行最后两条命令即可。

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

已有布局模型与字体时，可[通过本机 HTTP 服务验证整条翻译流程](https://babeldoc.xiaolaohu.space/integration-testing/)，无需真实密钥。更多信息见[架构和设计](DESIGN.md)、[开发与构建](https://babeldoc.xiaolaohu.space/development/)和[贡献指南](CONTRIBUTING.md)。

本项目使用 [AGPL-3.0-only](LICENSE)。感谢 BabelDOC、Qt for Python 及相关开源项目。[第三方组件和资源来源](THIRD_PARTY_NOTICES.md)。
