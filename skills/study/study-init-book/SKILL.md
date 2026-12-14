---
name: study-init-book
description: 内部技能,由 study 路由调用,用户不直接触发。导入一本书(PDF/EPUB,含论文、规范):环境检查、文本提取(必要时 OCR)、按章拆分、生成图表清单、大纲和进度表、做检视阅读。
user-invocable: false
context: fork
background: false
compatibility: 需要命令行工具 studykit(由 study-setup 用 uv 安装)。扫描件另需 ocrmypdf 与 tesseract。
---

你可能运行在隔离的子 agent 中,看不到之前的对话;无论是否隔离,都不向用户提问,有疑问写进汇报。

**参数**:调用者传入的参数(Claude Code 里在 `$ARGUMENTS`;其他环境里是调用者给你的 `key=value` 文本):`root=<工作区根> source=<书名文件夹> path=<资料目录,如 materials/book/xx> goal=<学习目标> level=<起点水平> deadline=<截止日期或无>`。先进入 `root`(没传则用当前目录),之后所有路径都相对它,所有命令都在它下面运行。下文 `<book>` 指 `path`(没传时在 `materials/book/` 下找 `source`;`studykit sources` 的 `pending_books` 也列出待导入的书)。

**工具**:所有提取操作都用 `studykit`(各子命令加 `--help` 看用法)。先运行 `studykit --version`;命令不存在就停止,汇报"需要先由 study-setup 安装 studykit"。

## 本技能用到的约定
- 章文件名 `chNN-<slug>.md`:NN 两位,slug 为小写字母数字和短横线(studykit 会校验)。前言 `ch00`,章号与书中一致,结论、附录、索引顺延。
- 章号 `chNN` 是单元的唯一标识。`progress.md` 的"单元"列只写 `chNN`,不带 slug。
- 初始进度表由本技能直接写(全部 `未开始`,索引等 `跳过`);此后的状态变更一律走 `studykit progress set`,本技能不涉及。
- 页码标记 `<!-- p.N -->`(书印页码,前言罗马数字)。
- 其余格式(source.md、outline.md、glossary.md、检视阅读)见类型档案 `<skill-dir>/../study/references/types/book.md` 和套件约定 `<skill-dir>/../study/references/conventions.md` 的"目录结构""学习顺序"两节。

## 铁律
- 原书文件只读,绝不修改或移动。OCR 产物放到 `<book>/_text/_ocr/`。
- 不安装任何软件。缺 OCR 工具就停下来,在汇报里写清缺什么、怎么装(照抄 `studykit env` 的 `hints`)。
- **临时文件(spec 草稿等)放系统临时目录,不放工作区内。** 开始时运行 `studykit tmpdir` 创建一个,记下路径为 `TMP`;结束(含失败退出)前运行 `studykit tmpdir --remove <TMP>` 删除。
- 只在 `<book>/` 内写文件。
- 不要在汇报里倾倒书的正文。
- 提取规则由 studykit 负责,不要自己另写清洗逻辑;提取有缺陷时在汇报里说明,不要悄悄绕过。

## 步骤

1. **定位原书**:在 `<book>/` 内找 `.pdf` 或 `.epub`。找不到或有多个无法判断,停止并汇报。`<book>/_meta/source.md` 已存在说明已导入过,停止并汇报(不覆盖)。列出工作区根和 `materials/` 各类型目录的直接子目录,记为基线(第 12 步用)。
2. **环境检查**:`studykit env`,记下 `studykit` 版本和 `ocr_ready`。

### PDF
3. `studykit pdf textlayer <pdf>` 判断文本层。
   - 有文本层:继续。
   - 无文本层:`ocr_ready` 为 `true` 时运行 `ocrmypdf -l chi_sim+eng <pdf> <book>/_text/_ocr/<原文件名>`(语言按书调整),后续从输出提取;否则停止汇报缺什么。
4. **找章节边界**:读目录页(`studykit pdf pages --pdf <pdf> --first A --last B`)得到章标题;用 `studykit pdf find --pdf <pdf> --pattern "<章首行正则>"` 定位各章起始页(如 `^CHAPTER \d+`、`^Chapter \d+`、`^第.+章`)。确定:每章起止 PDF 页、`body_start_pdf`(正文第一页)、`page_offset`(PDF 页 − 书印页,用页脚页码交叉验证)、前置部分的 `roman_offset`。页码不确定时,`studykit page render --source <book> --pdf-page N` 渲染该页看页脚。前言、目录、结论、附录也各自成一个文件。
5. 写 spec 到 `<TMP>/spec.json`(格式见 `studykit pdf extract --help`),slug 形如 `ch00-preface`、`ch01-introduction`。书印页码会自动从页眉页脚里去掉;其他固定的页眉页脚(如每页的书名、"××专享"水印)写进 `extra_header_footer`。
6. `studykit pdf extract --pdf <pdf> --out <book>/_text --spec <TMP>/spec.json`。读输出:`suspect_pages` 非空的页,渲染出来核对是真空白/插图页还是提取失败;`rotated_text_pages` 里的页有旋转文字(侧边栏、竖排表格)被略去,渲染看是否丢了正文。

### EPUB
3. `studykit epub toc --epub <epub>`,看 spine 序号、文件名、字数、首行标题,确定每章的 spine 区间(封面、版权页等不属于章的跳过)。
4. 写 spec 到 `<TMP>/spec.json`,章号规则同上。
5. `studykit epub extract --epub <epub> --out <book>/_text --spec <TMP>/spec.json`。部分 EPUB 带书印页码标记,输出为 `<!-- p.N -->`,此时引用用页码;没有标记的 EPUB `page_offset` 记为"无",引用用"章名 + 小节标题"。在 `source.md` 里写明是哪种。

### 之后(PDF 与 EPUB 相同)
7. **保存 spec**:把 `<TMP>/spec.json` 复制为 `<book>/_meta/extract_spec.json`(重新提取、页码换算、图表定位都要用它)。
8. **图表清单**:`studykit figures index --source <book>`,生成 `_meta/figures.md`。读输出的 `total`、`by_kind` 和 `unlocated`(没定位到原页或原图的条目)。挑一张图 `studykit figures show --source <book> --id "<编号>"`,确认渲染出的页面确实含该图。
9. **抽查质量**:随机读 2 个章节文件的前 60 行,确认:代码块保留了换行和缩进(与 `studykit figures show` 渲染的代码清单页对照一处)、复合词连字符正确(如 `single-node` 不是 `singlenode`)、段落分行合理。有明显问题写进汇报的"已知质量问题"。扫描件另写 `<book>/_meta/ocr_report.md` 列出疑似乱码页。
10. **建立骨架**:创建 `_meta notes/units notes/permanent cards quizzes sessions review`(已存在则跳过),并写:
    - `_meta/source.md`:第一行 `# <书名>`,第二行 `- type: book`,之后 `- 键: 值`:`goal`、`level`、`deadline`、`时效敏感度`(`高`/`中`/`低`,后附一句理由:技术、医学、法规、市场等快速变化的领域为高,数学、哲学、经典理论为低,其余为中;出版距今越久越往高调)、`作者`(若能识别)、`出版年`(版权页或前言中识别,识别不到写"未知")、`page_offset`、`原书文件`、`提取方式`(`studykit <版本>`,PDF 另注 OCR 与否,EPUB 注明有无页码标记)、`图表数`(来自第 8 步)。
    - `_meta/outline.md`:目录树(章号、标题、页码范围或 spine 区间、一句话主题)、章节依赖关系(Mermaid `flowchart`,节点不超过约 10 个,超出则按部分归并)、每章难度(1-5)、图表数和预估学习时长(图表多的章时长往上调)。
    - `_meta/glossary.md`:标题 `# 术语表` 和表头 `| 术语 | 释义 | 首次出现 |`。
    - `_meta/progress.md`:标题 `# 学习进度`,表格 `| 单元 | 标题 | 状态 | 模式 | 测验 | 更新 |`,**`_text/` 下每个 `chNN-*.md` 一行**,"单元"列只写 `chNN`。状态为 `未开始`;索引、术语表等只供查阅、不需要学习的部分写 `跳过`。模式和测验留空,更新写今天(`studykit today`)。
11. **检视阅读**(Adler 第一层次):基于目录、前言、结论、各章首尾段,在 `outline.md` 末尾加一节 `## 检视阅读`,写:这本书讲什么(一段)、内容怎么组织(一段)、哪些章节是核心、结合 `goal` 和 `level` 建议的学习路径(可跳读的章节要说明理由)、时效性(一句话:哪些内容可能已过时,学习时会与权威资料核对)。
    本节最后单独一行写机器可读的建议顺序,只列建议学的章,逗号分隔:`学习顺序: ch01, ch02, ch03, ...`。
12. **清理** `TMP`(见铁律),再列出工作区根和 `materials/` 各类型目录的直接子目录,和第 1 步的基线对比,确认除 `<book>/` 外没有新增的。

## 返回给调用者(不超过 15 行)
章节文件数、总页数(或 spine 数)、是否 OCR、`page_offset`、`suspect_pages` 与旋转文字页的核对结论、图表数与未定位条目、检视阅读的 3 句话结论、出版年与时效敏感度、学习顺序与被跳过的章、已知质量问题、阻塞或需要用户确认的事项。
