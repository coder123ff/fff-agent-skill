# studykit

学习套件(`study` + `study-*` 技能)的命令行工具。技能里所有需要程序做的事都调用它:

- book:PDF/EPUB 分章提取、图表清单与原书页面渲染;
- web:网页正文快照(抓取或读另存的 HTML)、取图;
- repo:源码仓库概况、钉住提交读代码和搜索、核对 `path:line` 引用、查历史(git 与无 `.git` 的归档快照都支持);
- 通用:单元小节清单、卡片校验、跨资料的间隔复习调度(FSRS)、进度表状态迁移(`progress set`,校验合法迁移、原子写回)、勘误清单(`errata list`)、资料列表与布局检查(`sources`)。

资料放在工作区的 `materials/<类型>/<资料名>/` 下;`--source` 传资料名即可,旧布局(根目录直接子目录)仍兼容,`sources` 会提示迁移。

能用成熟的库就不手写,依赖都是纯 Python 或各平台有预编译 wheel,`uv tool install` 一条命令装好:

| 用途 | 库 |
|---|---|
| PDF 文本层逐字坐标、页面渲染 | [pypdfium2](https://pypi.org/project/pypdfium2/)、[Pillow](https://pypi.org/project/pillow/) |
| EPUB 包结构、目录 | [EbookLib](https://pypi.org/project/EbookLib/) |
| HTML 预处理与转 Markdown | [BeautifulSoup](https://pypi.org/project/beautifulsoup4/)、[markdownify](https://pypi.org/project/markdownify/) |
| Markdown 分块(小节、代码块) | [markdown-it-py](https://pypi.org/project/markdown-it-py/) |
| 网页正文与元数据抽取、抓取 | [trafilatura](https://pypi.org/project/trafilatura/)、[requests](https://pypi.org/project/requests/) |
| 源码仓库(钉提交读文件、搜索、历史、克隆) | [GitPython](https://pypi.org/project/GitPython/)(需要系统里有 git) |
| 间隔复习调度(FSRS) | [py-fsrs](https://pypi.org/project/fsrs/) |

仍是自己写的部分:PDF 版面还原(`pdftext.py`,把逐字坐标还原成保留代码缩进、适配中日文排版的分章文本;
没有成熟库能做到同样效果,PyMuPDF 系列又是 AGPL 许可)、卡片文件格式、`path:line` 引用的识别规则。
扫描件 OCR 需要另装 ocrmypdf 和 tesseract(可选,`studykit env` 会提示)。

## 用户安装

由 `study-setup` 技能代为执行,也可以手动:

```
uv tool install --force <技能目录>/study/tool/studykit
studykit selftest
```

## 开发

```
cd skills/study/study/tool/studykit
uv sync
uv run pytest -q
uv run studykit selftest
```

改了 PDF 提取(`pdftext.py`、`pdf.py`)后,用已导入的书做回归:把书重新提取到临时目录,
与 `<书>/_text/` 去掉空白后逐字对比,差异只能来自有意的改进。改了网页正文抽取(`web.py`、`htmlmd.py`)后,
除了自检里的本地夹具,再挑几个常见平台(公众号、CSDN、掘金、个人博客)的另存网页对比输出。

## 发布

改 `pyproject.toml` 和 `src/studykit/__init__.py` 里的版本号(两处一致)并提交即可,不需要打包。
`study` 技能在会话开始时比较 `studykit --version` 和 `pyproject.toml` 的版本,旧了就提示用户升级;
升级时 `study-setup` 用 `uv tool install --force` 从源码目录重新构建安装。
