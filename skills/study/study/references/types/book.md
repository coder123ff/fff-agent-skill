# 类型档案:book(书籍、论文、规范等 PDF/EPUB)

## 识别

用户给的是 `.pdf` 或 `.epub` 文件,或说"学这本书""这篇论文""这份规范(PDF)"。工作区里含 `.pdf`/`.epub` 但没有 `_meta/source.md` 的子目录是待导入的书。

## source.md

```
# <书名>
- type: book
- goal: <应试/工作应用/兴趣>
- level: <陌生/有基础/熟练>
- deadline: <日期或无>
- 时效敏感度: <高/中/低>(一句理由)
- 作者: …
- 出版年: <年份或未知>
- page_offset: <PDF 页 − 书印页;EPUB 无页码标记时写"无">
- 原书文件: <文件名>
- 提取方式: studykit <版本>(PDF 注明是否 OCR;EPUB 注明有无页码标记)
- 图表数: <N>
```

## 流程

| 环节 | 技能 | 说明 |
|---|---|---|
| 导入 | `study-init-book` | 提取分章文本、图表清单、大纲、进度表、检视阅读 |
| 备课 | 无 | 状态从 `未开始` 直接到 `预习` |
| 预习 | `study-preview` | |
| 讲解 | `study-teach` | 收尾写 `_meta/coverage/<单元>.md` 覆盖清单 |
| 讲解核对 | `study-teach-audit` | 全部讲完后、测验前,独立抽查覆盖;有缺口先补讲 |
| 实验 | `study-lab`(可选) | 书讲到可动手验证的内容时(如 MySQL 的锁、JVM 的 GC 日志),用户想做再做 |
| 测验 | `study-quiz` | |
| 沉淀 | `study-notes` → `study-cards` → `study-cards-audit` | |

## 单元与材料

- 单元 = 章,`_text/chNN-<slug>.md`,章号与书中一致,前言 `ch00`,结论、附录、索引顺延;索引、术语表等不需学习的部分标 `跳过`。
- `_text` 里的页码标记 `<!-- p.N -->`(书印页码,前言为罗马数字);EPUB 的图片写成 `<!-- img: 包内路径 -->`。
- `_text` 只有文字层:图里的内容只剩零散标签,表格可能错位。涉及图、表、代码清单时**先看原书页面再用**:
  - `_meta/figures.md` 列出每张图表的编号、标题、章、书页和定位,由 `studykit figures index` 生成。
  - `studykit figures show --source <书> --id "图 2.2"` 渲染该图所在的原书页(EPUB 取出原图),输出 PNG 路径;图或代码跨页时加 `--pages 2`。
  - `studykit page render --source <书> --page <书印页码>` 渲染任意一页(核对脚注、版式、文本层看不清的地方)。
  - agent 不能看图时,明确告诉用户"这张图我只能根据正文描述重画",不要假装看过。

## 引用格式

`第N章 p.NN`;没有页码标记的 EPUB 写 `第N章 小节标题`;依据在图表里时写 `第N章 p.NN 图 2.2`;以勘误为准时追加 `;勘误 E03`。

## 核对出处

按页码在 `_text/chNN-*.md` 中找原文;依据在图、表、代码清单里时用 `studykit figures show` 或 `studykit page render` 看原页核对。

## 预习

读 `_meta/{outline,source,progress,figures}.md` 和本章文本。用 `studykit sections --source <书> --unit chNN` 看小节、图、代码清单数量估时长。核查点看出版年和时效敏感度。

## 讲解

- 分节:以 `studykit sections` 的结果为基础,切成 4 到 8 个讲解小节(太碎合并,太长拆开)。
- 要点:论断、定义、步骤、数字、例子、图、表、代码清单、脚注。
- 看图:本节有图、表或代码清单时,逐个 `studykit figures show`,用读图工具打开 PNG。记下图里有、正文没写的信息(箭头方向、位置关系、数值),它们也是要点。图与正文矛盾时以图和权威资料为准,确属书的错误(含译误)时记勘误。
- 用户手边没有书:图用 Mermaid(结构、流程)、ASCII 图(内存布局、位图、时间线)或 HTML 教学页重画,标出图号和书页(如"图 2.2,p.9");表格转成 Markdown 表;代码清单从 `_text` 原样贴出并说明关键行,与页面图核对,发现提取错误以页面为准并告诉用户。

## 测验

题量 `quiz_questions`(默认 10)。可以出读图或画图题:题干里把图重画出来,出题前用 `studykit figures show` 看原图。

## 笔记

模板 `study-notes/templates/book.md`(Cornell 结构)。写图里的内容前先看原页。

## 卡片

数量 `cards_per_unit`(默认 10-25)。答案依据在图、表里时先看原页确认。

## 时效与版本

导入时按出版年和领域定 `时效敏感度`:技术、医学、法规、市场等快速变化的领域为高,数学、哲学、经典理论为低,其余为中;出版距今越久越往高调。高时预习从严标核查点。
