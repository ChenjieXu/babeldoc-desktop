# BabelDOC Desktop

<p class="hero-copy">先选一页试译，核对术语和图表，再把整批 PDF 导出为双语对照或单语译文。</p>

[安装并试译](getting-started.md){ .md-button .md-button--primary }
[下载桌面版](https://github.com/ChenjieXu/babeldoc-desktop/releases/latest){ .md-button }

<figure class="product-shot" markdown>
  ![翻译工作台左侧为文档队列，右侧为语言、模型与输出选项](assets/app-overview.png)
</figure>

## 从一页河流观测记录开始

下载[两页样例 PDF](assets/field-notes.pdf) 和[三个词条的 CSV](assets/field-terms.csv)。先在本机预览第 2 页，检查图中最高的柱子对应哪个读数。连接模型后，试译并核对最高读数 **47 cm** 以及 `river gauge` 的译法。样例使用虚构数据。

<div class="grid cards" markdown>

-   **第一次使用**

    选择适合本机的安装包，校验文件并完成第一次翻译。

    [快速开始](getting-started.md) · [模型与设置](configuration.md)

-   **处理多份文档**

    指定页码和保存位置，决定如何对照原文与译文，按需导入术语表。

    [翻译工作流](translation.md) · [从旧版本升级](upgrading.md)

-   **遇到错误**

    查找未完成的文件、恢复设置，了解模型服务接收的内容和缓存位置。

    [常见问题](troubleshooting.md) · [安全与隐私](security.md)

-   **参与开发**

    运行回归测试，通过本地接口检查 PDF 处理，再构建桌面包。

    [开发指南](development.md) · [集成验证](integration-testing.md) · [发布检查](RELEASING.md)

</div>

想在本机浏览器中翻译 PDF？请参考 [BabelDOC WebUI 启动指南](https://chenjiexu.github.io/BabelDOC-WebUI/getting-started/)。

本文档对应 0.3 系列。桌面界面为中文，另有 [English quick start](https://github.com/ChenjieXu/babeldoc-desktop/blob/master/README.en.md)。具体版本差异见[变更记录](https://github.com/ChenjieXu/babeldoc-desktop/blob/master/CHANGELOG.md)。
