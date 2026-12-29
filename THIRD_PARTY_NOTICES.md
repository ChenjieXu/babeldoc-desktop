# 第三方组件与资源说明

BabelDOC Desktop 的项目许可见 [LICENSE](LICENSE)。下表记录桌面端直接依赖、主要运行组件和资源来源，版本参考 [uv.lock](uv.lock)。通过 PyPI 单独安装时，实际版本取决于 [pyproject.toml](pyproject.toml) 中的约束及安装环境。各组件的许可、版权声明和例外条款以对应版本随附文件为准。

## 桌面端与翻译引擎

| 组件 | 用途与上游声明 |
| --- | --- |
| [BabelDOC 0.5.22](https://pypi.org/project/BabelDOC/0.5.22/) | PDF 解析、翻译流程、重新排版与导出。上游标注 [AGPL-3.0](https://github.com/funstory-ai/BabelDOC/blob/v0.5.22/LICENSE)，包内 PDFMiner 代码另附 [许可文件](https://github.com/funstory-ai/BabelDOC/blob/v0.5.22/babeldoc/pdfminer/LICENSE)。 |
| [PySide6 6.10.1](https://pypi.org/project/PySide6/6.10.1/) 与 Shiboken6 | Qt for Python。发行包列出 LGPL-3.0-only、GPL-2.0-only 或 GPL-3.0-only，另见 [Qt 许可说明](https://doc.qt.io/qt-6/licensing.html)。PDF 预览使用 Qt PDF 和 Qt PDF Widgets，请一并核对 [Qt PDF、PDFium 和内含组件的声明](https://doc.qt.io/qt-6/qtpdf-licensing.html)。 |
| [tiktoken 0.12.0](https://github.com/openai/tiktoken/blob/main/LICENSE) | 分词库，MIT。Copyright (c) 2022 OpenAI, Shantanu Jain。编码数据来源见下文。 |
| [PyMuPDF / MuPDF](https://pymupdf.readthedocs.io/en/latest/about.html) | PDF 处理和离线测试。PyMuPDF 锁定为 1.26.7，上游提供 AGPL 和商业许可。 |
| [ONNX Runtime 1.23.2](https://github.com/microsoft/onnxruntime/blob/main/LICENSE) | 推理运行时，MIT。另有 [第三方声明](https://github.com/microsoft/onnxruntime/blob/main/ThirdPartyNotices.txt)。模型权重单独列示。 |
| [OpenCV Python 4.11.0.86](https://github.com/opencv/opencv-python#licensing) | 图像处理。上游标注 OpenCV 为 Apache-2.0，打包脚本为 MIT。普通版与 headless 版所含二进制文件可能不同，另见 [第三方许可](https://github.com/opencv/opencv-python/blob/4.x/LICENSE-3RD-PARTY.txt)。 |
| [RapidOCR](https://github.com/RapidAI/RapidOCR#license) | OCR 依赖。锁定的 rapidocr-onnxruntime 1.4.4 标注 Apache-2.0，Python 包内含检测、识别和方向分类 ONNX 文件。 |
| [OpenAI Python SDK 2.15.0](https://github.com/openai/openai-python/blob/main/LICENSE) | 访问兼容模型接口，Apache-2.0。各模型服务的条款和数据处理政策由服务商另行提供。 |

## 运行时资源

BabelDOC 0.5.22 的[资源清单](https://github.com/funstory-ai/BabelDOC/blob/v0.5.22/babeldoc/assets/embedding_assets_metadata.py)列出文件名、校验值与可选下载源。首次使用时，引擎可能下载缺失资源。桌面项目的源码和 Wheel 不附带用户缓存目录。

- **布局检测**使用 [DocLayout-YOLO-DocStructBench 的 ONNX 转换版](https://huggingface.co/wybxc/DocLayout-YOLO-DocStructBench-onnx)。该模型卡和[原始权重页面](https://huggingface.co/juliozhao/DocLayout-YOLO-DocStructBench)标注 Apache-2.0。[DocLayout-YOLO 代码仓库](https://github.com/opendatalab/DocLayout-YOLO)标注 AGPL-3.0，请按实际分发的对象核对。
- **译文排版字体与字符映射**来自 [BabelDOC-Assets](https://github.com/funstory-ai/BabelDOC-Assets)。其[字体来源及许可表](https://github.com/funstory-ai/BabelDOC-Assets#fonts-and-licenses)分别列出 Source Han、霞鹜文楷、Klee、Noto Sans / Serif 的 OFL-1.1、Go Noto Universal 的 Unlicense 和 MaruBuri 的独立许可链接。CMap 文件需另按来源核对。
- **编码表**的下载地址及校验值由 [tiktoken 的编码定义](https://github.com/openai/tiktoken/blob/0.12.0/tiktoken_ext/openai_public.py)指定。BabelDOC 清单另列出缓存文件校验值。
- **桌面界面字体**由 Qt 按 [样式表](src/ui/styles/modern.qss)从本机字体中选择。桌面项目未将这些系统字体作为界面素材打包。

## 图标与文档图片

- 本版[应用图标原稿](resources/artwork/app-icon.svg)仅使用矢量路径和渐变，文字形状由路径绘制。项目使用 [render_icons.py](scripts/render_icons.py) 生成 PNG、ICNS、ICO 和文档标志。
- [上传区插图](resources/icons/papers.svg)、[下拉箭头](resources/icons/chevron.svg)和[勾选标记](resources/icons/tick.svg)由仓库内的 SVG 图形定义。文档图片位于 [docs/assets](docs/assets)。

## 构建与分发

独立应用可能随包带入 [Python 运行环境](https://docs.python.org/3/license.html)、Qt 模块与插件、原生动态库及其依赖。默认打包工具的许可和例外条款见 [PyInstaller](https://pyinstaller.org/en/stable/license.html)。

构建发布包时请根据实际平台核对组件及其版本，保留对应的许可全文、版权声明和第三方告知文件。此页是来源索引，未穷举每个平台的传递依赖与二进制文件。若额外分发离线资源包，还需逐项核对资源来源、许可和随附声明，排除私人配置、文档与缓存数据库。

本版的 [PDF 示例](docs/assets/field-notes.pdf) 和[配套术语表](docs/assets/field-terms.csv)使用虚构的观测数据，供试译和排版检查。独立发行包中的 `notices/INDEX.md` 列出构建环境和已收集的告知文件，另见 `third_party/` 的补充说明。
