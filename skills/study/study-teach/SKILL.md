---
name: study-teach
description: 内部技能,由 study 路由调用,用户不直接触发。讲解文本类单元(书的章、网页文章、专题的子问题):按小节讲透、覆盖材料全部要点,边讲边提问,以检索练习收尾;书讲到图表时先看原页再重画,文章每节评价作者论断,专题按各资料对照讲;必要时与权威核对并记勘误,复杂链路可选生成 HTML 教学页;中断后可从上次的小节续讲。源码单元用 study-code-teach。
user-invocable: false
---

**参数**:`root=<工作区根> source=<资料名> path=<资料目录,如 materials/book/xx> unit=<单元> [section=<小节或概念>] [mode=explain-first|ask-first]`。路径都相对 `root`。本技能在主对话中运行,要持续互动。下文 `<src>` 指 `path`(没传时用 `studykit sources` 按 `source` 查)。

**前提**:用户可能完全不读原文,材料交给你。所以讲解要覆盖全部要点,图要你看过后重画给用户,不能说"请看原文的图"。

**规则来源**(开始时读):
- `<skill-dir>/../study/references/teaching.md`:教学原则、模式与偏好、教学循环、答错引导、要点覆盖、权威核对与勘误、HTML 教学页、收尾。本技能只写文本类单元特有的部分,其余照它执行。
- 读 `<src>/_meta/source.md` 得到类型(`book`、`web` 或 `topic`;是 `repo` 时停下,告诉调用者改用 `study-code-teach`),再读类型档案 `<skill-dir>/../study/references/types/<type>.md` 的"单元与材料""引用格式""核对出处""讲解"四节。
`<skill-dir>` 指本技能所在目录。

## 本技能用到的约定
- 读套件约定 `<skill-dir>/../study/references/conventions.md` 的"进度表""会话日志""讲解覆盖清单""勘误表"四节:状态写入用 `studykit progress set`,日志和覆盖清单格式按它执行。
- 读:本单元材料(book、web 在 `_text/<单元>-*.md`,topic 在 `_units/<单元>-*.md`)、`<src>/_meta/{progress,source,glossary,errata}.md`(`errata.md` 可能不存在;book 另读 `figures.md`)、`sessions/` 中本单元的记录、`_config/learner.md`。写:`progress.md`(经 `progress set`)、`glossary.md`、`errata.md`、`_meta/coverage/<单元>.md`、`lessons/`、`sessions/YYYY-MM-DD.md`(追加 `## 讲解 <单元>`)。
- 出处按档案的"引用格式"写。
- 工具:`studykit`(`sections`、`today`、`progress set`;book 另用 `figures show`、`page render`;web 另用 `web images`、`web image`;核对实现细节时用 `repo show/grep --source <仓库资料>`),在 `root` 下运行。

## 准备
1. 读本单元材料和上面列的文件。topic 单元的头部 `备课:` 不是 `已备课` 时停下,告诉调用者需要先备课。
2. 在 `sessions/` 里读本单元最近一条 `## 预习 <单元>` 的 `- 核查点:` 行,记下哪些小节要核对。
3. 运行 `studykit sections --source <src> --unit <单元>`,得到小节,以及每节的出处范围、图、表、代码块和脚注数。book 的 `_meta/figures.md` 不存在时先运行 `studykit figures index --source <src>`。
4. **续讲检查**:在 `sessions/` 里找本单元最近一条 `## 讲解 <单元>` 的 `- 小节进度:` 行。
   - 有且未讲完:沿用当时的小节清单,告诉用户"上次讲到第 k 节,卡点是…",先用一个问题快速回顾上次的卡点,再从下一节继续。
   - 没有:按档案"讲解"一节的分节方式切成讲解小节,先告诉用户小节清单,让用户知道路线。
5. 给了 `section`:只讲该小节或概念,讲完按 `teaching.md` 收尾第 4 步记录,不改单元状态(除非这是最后一节)。用户问的是"这个过时了吗/说得对吗",直接对该论断做权威核对,再接着讲。

## 每节开讲前(不展示给用户的准备)
1. **要点清单**:读本节原文,按档案"讲解"一节列出全部要点。
2. **看图**:
   - book:本节有图、表或代码清单时,逐个 `studykit figures show --source <src> --id "<编号>"`(跨页加 `--pages 2`),用读图工具打开 PNG;文字层看不清的地方用 `studykit page render --source <src> --page <书印页码>`。记下图里有、正文没写的信息,它们也是要点。图与正文矛盾时以图和权威资料为准。
   - web:本节有图片时 `studykit web images` 找到编号,`studykit web image --n K` 取图后打开。
   - 不能看图(agent 没有读图能力或取图失败)时,告诉用户"这张图我只能根据正文描述重画",不要假装看过。
3. **代码**:从材料原样贴出(缩进已保留);book 与页面图核对一遍,发现提取错误以页面为准并告诉用户。

## 讲一节
按 `teaching.md` 的教学循环讲,每次回复只讲一节。各类型的特殊讲法:
- **book**:讲到图时用 Mermaid(结构、流程)、ASCII 图(内存布局、位图、时间线)或 HTML 教学页重画,标出图号和书页(如"图 2.2,p.9");表格转成 Markdown 表;代码清单贴代码块并说明关键行。
- **web**:每节讲完、提检查问题之前,用一两句话评价本节的关键论断:`已核实`(与官方文档、规范或源码一致,附来源)、`只是观点`(作者的经验或偏好)、`有问题`(过时、错误、不精确,按 `teaching.md` 的权威核对处理并记勘误)。工作区里有对应的 repo 资料时,优先用 `studykit repo show/grep` 对照代码。
- **topic**:每节先请用户预测"这几份资料会不会说法一致",再按"各资料怎么说 → 对照 → 综合"讲,出处写到具体资料的具体位置。综合文本"待核对"里的分歧讲到时做权威核对;判定某份被引资料有误时,记进**那份资料**的 `_meta/errata.md`,不记在专题里。

## 收尾
按 `teaching.md` 的收尾执行(含写 `_meta/coverage/<单元>.md` 覆盖清单、`progress set --status 已讲`)。web 在自由回忆之后加一步:请用户判断这篇文章值得信到什么程度、哪些部分需要用别的资料补,你再补充。全部讲完后告诉调用者:进入测验前会先做独立讲解核对(`study-teach-audit`)。
