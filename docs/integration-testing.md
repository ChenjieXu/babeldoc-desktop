# 在本机验证 PDF 翻译

修改翻译线程、升级 BabelDOC 或切换 OpenAI SDK 版本后，建议用两页样稿检查从 PDF 解析到译文落盘的完整过程。检查使用临时生成的英文文档和固定中文译文，无需真实 API Key 或付费模型。

## 运行

先按[开发指南](development.md)准备项目环境。在仓库根目录运行以下命令。

```sh
uv run --no-sync python scripts/verify_pipeline.py --loopback
```

脚本需要本机已有的 BabelDOC 资源，默认读取 `~/.cache/babeldoc`。如果资源在其他位置，传入包含 `models/`、`fonts/` 和 `tiktoken/` 的目录。

```sh
uv run --no-sync python scripts/verify_pipeline.py --loopback --assets "/path/to/babeldoc"
```

成功时终端会输出下面这行，退出码为 0。12 是两个页面的段落总数，同一请求可以包含多个段落。

```text
Verified two pages each of monolingual and bilingual output (OpenAI loopback, 12 paragraphs).
```

## 检查范围

- 脚本启动真实的 Qt 翻译线程，使用本地 ONNX 模型、BabelDOC 的分段和排版逻辑，以及实际安装的 OpenAI 兼容客户端。
- 客户端向 `127.0.0.1` 上临时分配的端口发送 `POST /v1/chat/completions`。测试服务检查随机生成的 Bearer 令牌、模型名和段落请求，按原始段落 ID 返回固定译文。
- 两页各包含一个标题和五段正文。脚本核对每页服务端收到的段落数，再重新打开单语和并排双语 PDF，检查页数、每页译文数量和原文标记。
- 脚本在隔离的临时目录内运行，校验并复制所需静态资源，不复制历史翻译数据库。子进程不继承用户的模型密钥或代理环境变量。脚本不接受远程服务地址，通过 Python 套接字审计钩子拦截非回环连接。临时文件在退出时清理。

本检查无法判断真实模型翻译质量，也不覆盖生产账户鉴权、计费、网络重试、扫描件 OCR 或所有 PDF 版式。

## 定位问题

| 现象 | 下一步 |
| --- | --- |
| 缺少资源或校验失败 | 检查报错中的文件路径，并确认本地缓存与当前锁定的 BabelDOC 版本匹配。脚本不会下载缺失资源。 |
| 段落数量或内容不符 | 检查 BabelDOC 的提示词格式及布局识别结果。当前假服务匹配 0.5.22 的批量段落输入。 |
| 回环检查失败 | 去掉 `--loopback` 运行同一脚本。此时脚本替换翻译器，保留 PDF 解析和排版，可用于缩小故障范围。 |
| 超过 120 秒 | 检查机器负载、ONNX 运行环境和本机回环端口使用限制。 |

没有本地模型资源时，可以单独运行下面的快速测试，验证回环服务、网络限制和子进程隔离。

```sh
uv run --no-sync python -m unittest tests.test_pipeline_check
```
