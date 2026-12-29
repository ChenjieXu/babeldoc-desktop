# 第三方许可文本及来源

版本依据 BabelDOC Desktop 的 uv.lock。此目录补充部分安装包未附带的许可文本。每个链接对应所列文件的上游来源，未复制程序、网页或模型。

## Qt 及其 Python 绑定

PySide6、Shiboken6 6.10.1 共用 [Qt for Python 6.10.1 的许可目录](https://code.qt.io/cgit/pyside/pyside-setup.git/tree/LICENSES?h=6.10.1)。The Qt Company Ltd. 及其他贡献者的具体署名见 [PySide](https://github.com/pyside/pyside-setup/blob/6.10.1/sources/pyside6/libpyside/pyside.cpp)、[Shiboken](https://github.com/pyside/pyside-setup/blob/6.10.1/sources/shiboken6/libshiboken/basewrapper.cpp) 和 [Qt PDF](https://github.com/qt/qtwebengine/blob/v6.10.1/src/pdf/qpdfdocument.cpp) 源文件。三个 GNU 许可文件与 Qt WebEngine v6.10.1 的同名文本逐字节相同。Qt GPL 例外仅供明确引用它的组件核对。

## Qt PDF 6.10.1 的第三方组件

[Qt PDF 6.10.1 说明](https://github.com/qt/qtwebengine/blob/v6.10.1/src/pdf/doc/src/qtpdf-licensing.qdoc)、[Chromium 基线](https://github.com/qt/qtwebengine/blob/v6.10.1/CHROMIUM_VERSION)和 [Chromium 134.0.6998.208 DEPS](https://github.com/chromium/chromium/blob/134.0.6998.208/DEPS)用于定位 PDFium 和其他源版本。PDFium 与 Chromium 告知文本保留各自作者署名。原始文件取自源仓库或其镜像，Gitiles TEXT 响应按 Base64 解码。IJG 仅取 README.ijg 中的 LEGAL ISSUES 许可章节。This software is based in part on the work of the Independent JPEG Group.

[Qt 6.10 系列告知页](https://doc.qt.io/qt-6.10/qtpdf-licensing.html)可能更新至不同补丁版。libpng 文本与基线不同，因此仅保留[上游核对链接](https://doc.qt.io/qt-6.10/qtpdf-3rdparty-libpng.html)。本目录未核实全部 Qt 补丁、系统库、插件和各平台实际链接的二进制依赖，未覆盖所有传递依赖。

## Python 包

FlatBuffers 25.12.19 和 RapidOCR ONNX Runtime 1.4.4 文本来自相应标签，不包含模型文件。untokenize 0.1.1 的发行源码无独立 LICENSE 文件，原样提取其模块开头的 Steven Myint 许可注释，来源包已与 PyPI 的 SHA-256 校验值核对。

## 文件与原始来源

- [qt/LGPL-3.0-only.txt](https://raw.githubusercontent.com/pyside/pyside-setup/6.10.1/LICENSES/LGPL-3.0-only.txt)
- [qt/GPL-2.0-only.txt](https://raw.githubusercontent.com/pyside/pyside-setup/6.10.1/LICENSES/GPL-2.0-only.txt)
- [qt/GPL-3.0-only.txt](https://raw.githubusercontent.com/pyside/pyside-setup/6.10.1/LICENSES/GPL-3.0-only.txt)
- [qt/Qt-GPL-exception-1.0.txt](https://raw.githubusercontent.com/pyside/pyside-setup/6.10.1/LICENSES/Qt-GPL-exception-1.0.txt)
- [flatbuffers/LICENSE.txt](https://raw.githubusercontent.com/google/flatbuffers/v25.12.19/LICENSE)
- [rapidocr-onnxruntime/LICENSE.txt](https://raw.githubusercontent.com/RapidAI/RapidOCR/v1.4.4/LICENSE)
- [qt-pdf/PDFium-LICENSE.txt](https://raw.githubusercontent.com/chromium/pdfium/12f7715a6390050c5cffb7e4c9b2be1c2f2956d0/LICENSE)
- [qt-pdf/Chromium-LICENSE.txt](https://raw.githubusercontent.com/chromium/chromium/134.0.6998.208/LICENSE)
- [qt-pdf/Abseil-LICENSE.txt](https://raw.githubusercontent.com/chromium/chromium/134.0.6998.208/third_party/abseil-cpp/LICENSE)
- [qt-pdf/fast_float-LICENSE-MIT.txt](https://raw.githubusercontent.com/fastfloat/fast_float/cb1d42aaa1e14b09e1452cfdef373d051b8c02a4/LICENSE-MIT)
- [qt-pdf/zlib-LICENSE.txt](https://raw.githubusercontent.com/chromium/chromium/134.0.6998.208/third_party/zlib/LICENSE)
- [qt-pdf/libjpeg-turbo-LICENSE.md](https://chromium.googlesource.com/chromium/deps/libjpeg_turbo/+/927aabfcd26897abb9776ecf2a6c38ea5bb52ab6/LICENSE.md?format=TEXT)
- [qt-pdf/FreeType-FTL.txt](https://raw.githubusercontent.com/freetype/freetype/b1f47850878d232eea372ab167e760ccac4c4e32/docs/FTL.TXT)
- [qt-pdf/HarfBuzz-COPYING.txt](https://raw.githubusercontent.com/harfbuzz/harfbuzz/6d8035a99c279e32183ad063f0de201ef1b2f05c/COPYING)
- [qt-pdf/ICU-LICENSE.txt](https://chromium.googlesource.com/chromium/deps/icu/+/c9fb4b3a6fb54aa8c20a03bbcaa0a4a985ffd34b/LICENSE?format=TEXT)
- [untokenize/LICENSE.txt](https://files.pythonhosted.org/packages/f7/46/e7cea8159199096e1df52da20a57a6665da80c37fb8aeb848a3e47442c32/untokenize-0.1.1.tar.gz)
- [qt-pdf/IJG-LEGAL-ISSUES.txt](https://chromium.googlesource.com/chromium/deps/libjpeg_turbo/+/927aabfcd26897abb9776ecf2a6c38ea5bb52ab6/README.ijg?format=TEXT)
