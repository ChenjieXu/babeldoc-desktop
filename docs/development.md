# 开发指南

## 准备和运行

应用支持 Python 3.10 至 3.12。推荐使用 Python 3.12 开发，现有打包测试使用 Python 3.11 引入的 tomllib。在项目根目录执行以下命令。

```sh
uv sync --locked --extra dev --python 3.12
uv run --no-sync python run.py
```

`--locked` 会检查依赖清单和 uv.lock 是否一致。同步完成后，`--no-sync` 直接使用当前环境，避免在各项检查之间切换可选工具。

## 从哪里开始读代码

| 目录或文件 | 责任 |
| --- | --- |
| `src/ui/` | Qt 工作台、PDF 预览、设置草稿、结果筛选和明暗主题 |
| `src/stores/` | 汇总任务状态，按顺序处理文件并向控件发出信号 |
| `src/services/document_queue.py` | 检查文件输入、去重、规范化页码 |
| `src/services/translation_request_factory.py` | 将默认值和本次覆盖项组装为翻译请求，检查批量输出冲突 |
| `src/services/translation_service.py` | 启动翻译线程、加载布局模型、处理进度与清理资源 |
| `src/models/` | 配置、请求和结果的数据结构 |
| `src/utils/` | 保存配置、解析密钥引用、处理本机资源和文件 |

修复问题时先添加回归测试。任务逻辑优先使用模拟模型和临时文件。界面改动同时检查最小窗口、明暗主题以及运行、失败和完成状态。

## 本地检查

```sh
uv lock --check
uv run --no-sync ruff check .
uv run --no-sync python -m compileall -q src tests scripts hooks
uv run --no-sync python -m unittest discover -s tests -v
uv pip check
```

界面测试默认使用 Qt 离屏模式。在 Linux 上仍需系统提供 Qt 运行库，可参考[持续集成配置](https://github.com/ChenjieXu/babeldoc-desktop/blob/master/.github/workflows/ci.yml)。

## 离线验证 PDF 输出

本机已有 BabelDOC 资源时，可额外执行以下检查。脚本默认从 `~/.cache/babeldoc` 读取资源，也可用 `--assets DIR` 指定包含 models、fonts 和 tiktoken 的目录。

```sh
uv run --no-sync python scripts/verify_pipeline.py
```

脚本在临时目录中创建两页 PDF，使用本地布局模型和固定译文，逐页检查单语与左右对照输出。它会拦截网络连接，缺少资源时报告路径，不会下载资源或调用翻译服务。此检查不能评估模型翻译质量。

验证 SDK 请求、段落编号和本机 HTTP 通信时，另见[本机集成验证](integration-testing.md)。该测试使用独立的回环服务，外部接口无需提供密钥。

## 界面资源与主题

`src/ui/styles/__init__.py` 维护浅色和深色调色板，`modern.qss` 共用控件规则。新增颜色时同步提供两种主题的可读取值。文件预览、取消和关闭需验证 Windows 上源文件能否立即移除。

应用图标的源稿位于 `resources/artwork/app-icon.svg`。修改源稿后在项目根目录运行以下命令，检查 PNG 透明角、ICO 小尺寸和 ICNS，再更新截图。

```sh
uv run --no-sync python scripts/render_icons.py
uv run --no-sync python -m unittest discover -s tests -p test_packaging.py
```

更多细节见[工作台与任务设计](https://github.com/ChenjieXu/babeldoc-desktop/blob/master/DESIGN.md)。

## 持续集成与打包

CI 配置在 Pull Request、master 和 release/* 分支更新时运行。Linux、macOS、Windows 使用 Python 3.12。Linux 还检查 3.10 和 3.11，其中 3.10 运行安装和启动检查，跳过依赖 tomllib 的测试套件。

```sh
uv build --wheel --out-dir wheelhouse
uv run --no-sync python build.py
```

独立应用默认通过 PyInstaller 构建，产物写入 `dist/`。新增资源时请同时检查 pyproject.toml 的 Wheel 数据文件和 build.py 的打包列表。不要将整个源码目录、临时文档或配置目录作为资源复制。

## 文档站

[在线手册](https://chenjiexu.github.io/babeldoc-desktop/)由 [Documentation 工作流](https://github.com/ChenjieXu/babeldoc-desktop/actions/workflows/pages.yml)自动发布。向 `master` 合入 `docs/`、`mkdocs.yml` 或该工作流的改动后，GitHub Actions 会严格构建并仅上传 `site/`。Pull Request 由 CI 检查，不会发布到正式站点。更新在线手册无需创建版本标签。

文档部署在 `/babeldoc-desktop/` 子路径。引用站内页面和图片时使用相对路径，避免链接跳到个人主页。可以在本地检查在线版构建结果。

```sh
uv run --isolated --no-project --with-requirements docs/requirements.txt mkdocs build --strict
```

需要在断网电脑上阅读时，运行下面的命令并打开 `site-offline/index.html`。移动手册时复制整个目录，以便保留搜索、截图和示例文件。

```sh
uv run --isolated --no-project --with-requirements docs/requirements.txt mkdocs build --strict -f mkdocs.offline.yml -d site-offline
```

更多信息见[贡献指南](https://github.com/ChenjieXu/babeldoc-desktop/blob/master/CONTRIBUTING.md)和[维护者发布检查清单](RELEASING.md)。
