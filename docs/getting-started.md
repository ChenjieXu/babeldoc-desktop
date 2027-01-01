# 快速开始

安装后，可以用本页提供的河流水位记录和配套术语表试译一页，检查模型、语言方向和版式。

## 下载并校验桌面版

在 [GitHub Releases](https://github.com/ChenjieXu/babeldoc-desktop/releases) 选择一个版本，下载对应的压缩包和同一版本的 `SHA256SUMS.txt`。使用独立桌面包无需另装 Python。这里介绍的是当前源码，已发布版本的功能以各自的发布说明为准。

| 系统 | 下载文件的后缀 | 校验通过后 |
| --- | --- | --- |
| macOS，Apple 芯片 | `macos-arm64.zip` | 解压后将 `BabelDOC.app` 拖入“应用程序” |
| macOS，Intel 芯片 | `macos-x64.zip` | 同上 |
| Windows x64 | `windows-x64.zip` | 全部解压后运行 `BabelDOC.exe` |
| Linux x64 | `linux-x64.tar.gz` | 解压到空目录，在该目录中运行 `./BabelDOC` |

在下载目录中，按系统选择一条命令，计算**尚未解压的文件**的 SHA-256 值。将结果与校验文件中同名文件那一行的 64 位十六进制值对照，大小写不影响比较。如果不一致，停止安装并重新下载。

**macOS**

```sh
shasum -a 256 BabelDOC-v*-macos-*.zip
```

**Windows PowerShell**

```powershell
Get-FileHash -Algorithm SHA256 -Path .\BabelDOC-v*-windows-x64.zip
```

**Linux**

```sh
sha256sum BabelDOC-v*-linux-x64.tar.gz
```

当前构建流程使用 macOS 临时签名，尚未配置 Apple 公证或 Windows Authenticode 签名。校验值可用于检查下载内容是否一致。即使校验一致，macOS 的 Gatekeeper 或 Windows 的应用控制策略也可能拒绝启动。若系统阻止运行，先停止安装，向管理员确认允许使用的版本和安装渠道。不要关闭系统保护。升级时先[备份设置并保留旧版](upgrading.md)。

如需离线查阅，下载 `BabelDOC-v0.4.1-manual.zip`，完整解压后打开 `manual/index.html`。保留整个文件夹，搜索“重试”即可找到处理失败文档的步骤。手册搜索、截图和示例无需网络，外部链接仍需联网。

如果 0.4.0 手册一直显示“正在初始化搜索引擎”，可以单独下载新版手册，无需重装桌面应用。

## 在独立 Python 环境中安装发行版

已获准使用 Python 的用户可以用 [uv](https://docs.astral.sh/uv/) 安装 GitHub Release 中的 Wheel。以下以 **v0.4.1** 为例。先将 `babeldoc_desktop-0.4.1-py3-none-any.whl` 下载到一个新目录，按上面的办法核对同名文件的校验值，再在该目录打开终端。安装时需要联网下载依赖。启动时需要图形环境。

**macOS 或 Linux**

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python ./babeldoc_desktop-0.4.1-py3-none-any.whl
uv pip check --python .venv/bin/python
.venv/bin/babeldoc-desktop
```

**Windows PowerShell**

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe .\babeldoc_desktop-0.4.1-py3-none-any.whl
uv pip check --python .venv\Scripts\python.exe
.\.venv\Scripts\babeldoc-desktop.exe
```

以后启动只需运行对应的最后一行。更新版本时请使用另一目录，并将 Wheel 文件名替换成对应版本。独立环境隔离 Python 依赖，仍会使用同一系统用户的[设置和缓存](security.md)。若需与发布构建使用相同的依赖版本，按下节步骤检出对应标签并使用该版本的 `uv.lock`。

## 从源码运行

已有源码时，在项目根目录执行最后两条命令。支持 Python 3.10 至 3.12，推荐使用 [uv](https://docs.astral.sh/uv/) 和 Python 3.12。

```sh
git clone https://github.com/ChenjieXu/babeldoc-desktop.git
cd babeldoc-desktop
uv sync --locked --python 3.12
uv run --no-sync python run.py
```

应用需要图形环境。安装依赖及首次准备布局模型和字体资源可能需要联网。

## 完成第一次翻译

先下载[河流水位记录 PDF](assets/field-notes.pdf) 和[配套术语表 CSV](assets/field-terms.csv)。数据为虚构示例。已有源码时，这两个文件都在 `docs/assets/` 中。

1. 打开 **设置 → 模型与服务**，按[模型配置示例](configuration.md)添加本机或远程模型。回到工作台，确认 **翻译模型** 显示所选名称。
2. 将 `field-notes.pdf` 拖入 **文档翻译**，点击 **预览**，翻到第 2 页，点击 **用当前页设置翻译范围**。确认右侧页码为 `2`。本批次共用页码，这次只放这一份 PDF。
3. 选择 **English → 简体中文** 和 **仅双语 PDF**。在 **术语表 → 选择文件** 中导入 `field-terms.csv`，暂时取消勾选 **自动提取术语**，便于检查已有术语表的效果。
4. 查看 **输出内容**。在 **保存位置** 旁点击 **更改**，选择一个可写的空目录，点击 **开始翻译**。
5. 完成后，在 **翻译结果** 中点击 **打开**。对照原文检查 `water level` 和 `river gauge` 是否译为“水位”和“河流水尺”，并核对数字及单位 `cm`。

若要翻译全文，请重新添加原文件、清空页码并另选目录，以免覆盖试译文件。尝试其他文档前，请记得按需清空示例术语表。

<figure class="product-shot" markdown>
  ![工作台左侧显示待翻译文档与输出位置，右侧可调整翻译设置](assets/app-overview.png)
</figure>

本地预览不会发起模型请求。翻译及术语提取可能将文档内容发给配置的服务并产生费用。处理敏感文档前请阅读[安全与隐私](security.md)。
