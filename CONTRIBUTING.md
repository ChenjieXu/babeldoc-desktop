# 参与 BabelDOC Desktop

欢迎提交复现步骤、文档修正、交互建议和代码。普通问题请先搜索[已有 Issue](https://github.com/ChenjieXu/babeldoc-desktop/issues)。涉及凭据泄露、私有文档或安全问题时，请使用[私密反馈流程](SECURITY.md)。

## 从源码运行

使用 Python 3.12 和 uv。当前应用支持 Python 3.10 至 3.12，元数据测试使用 Python 3.11 引入的 tomllib。

```sh
git clone https://github.com/ChenjieXu/babeldoc-desktop.git
cd babeldoc-desktop
uv sync --locked --extra dev --python 3.12
uv run --no-sync python run.py
```

准备提交时，请将分支推送到自己的 fork，再向 master 发起 Pull Request。现有依赖和版本由 uv.lock 记录。只有在有意更新依赖时才重新解析锁文件。

## 定位改动

| 需求 | 从这里开始 | 建议覆盖 |
| --- | --- | --- |
| 文件选择、翻译参数或结果展示 | `src/ui/widgets/` | 空队列、长文件名、最小窗口、失败恢复 |
| 批量任务和取消 | `src/stores/translation_store.py` | 取消、重试、延迟的工作线程事件 |
| 传给 BabelDOC 的参数 | `src/services/translation_request_factory.py` | 默认参数、显式覆盖及清空可选值 |
| 模型与配置 | `src/services/settings_service.py`、`src/utils/config.py` | 保存失败、旧版配置和设置草稿 |
| 打包资源 | `pyproject.toml`、`build.py` | Wheel 与独立程序均能加载新增资源 |

## 本地验证

修复问题时，先加一个能稳定复现的回归测试。使用模拟服务、临时目录和自制示例，避免测试访问个人模型、密钥和文档。

```sh
uv run --no-sync ruff check .
uv run --no-sync python -m compileall -q src tests scripts hooks
uv run --no-sync python -m unittest discover -s tests -v
uv pip check
```

涉及界面改动时，请附上去除敏感信息的截图，注明平台、缩放比例和窗口大小。建议检查 1000 × 680 及常用窗口尺寸。

## 提交与评审

- 一个 PR 聚焦一个使用场景，说明原有问题、改动原因、如何验证和未验证的平台。
- 不提交真实文档、翻译产物、设置、运行日志、构建缓存或密钥。请在提交前检查 `git diff --cached`。
- CI 会在 Linux、macOS、Windows 上执行回归测试，并在项目目录之外验证安装后的 Wheel 和子进程启动。Python 3.10 也运行离线回归，只跳过需要标准库 tomllib 的元数据检查。
- 发布步骤和签名说明见[维护者指南](docs/RELEASING.md)。普通贡献无需创建版本标签。
