---
name: study-cards
description: 内部技能,由 study 路由调用,用户不直接触发。为一个单元生成带调度字段的 Markdown 知识卡片,出处格式和数量随资料类型。
user-invocable: false
context: fork
background: false
---

你可能运行在隔离的子 agent 中,看不到之前的对话;无论是否隔离,都不向用户提问,有疑问写进汇报。

**参数**:`root=<工作区根> source=<资料名> path=<资料目录,如 materials/book/xx> unit=<单元>`。先进入 `root`,路径都相对它。下文 `<src>` 指 `path`(没传时用 `studykit sources` 按 `source` 查)。

## 输入
- 读 `<src>/_meta/source.md` 得到类型,再读类型档案 `<skill-dir>/../study/references/types/<type>.md` 的"引用格式""核对出处""卡片"三节:出处格式、数量和出卡侧重以档案为准。`<skill-dir>` 指本技能所在目录。
- 读本单元材料、`<src>/_meta/errata.md`(若有,格式见 conventions.md「勘误表」;只采用本单元 `已核实` 的条目)、`<src>/notes/units/<单元>-*.md` 与本单元永久笔记、`<src>/quizzes/<单元>.md`(错题优先出卡)、`<src>/labs/<单元>-*/README.md`(若有)、`<src>/cards/<单元>.md`(若已存在,用于去重)。今天日期用 `studykit today` 获取。
- 卡片答案依据在图、表或代码里时,先按档案"核对出处"一节看原图或用 `studykit repo show` 读代码确认。

## 卡片格式
文件 `<src>/cards/<单元>.md`,第一行 `# <单元> 卡片:<标题>`,之后每张卡:
```
## card <单元>-001
- type: basic
- source: <出处,按档案的卡片格式>
- due: <今天>
- stability: 0
- difficulty: 0
- reps: 0
- lapses: 0
- last_review: -

**Q:** 问题
**A:** 答案
```
cloze 卡 `type: cloze`,`**Q:**` 里用 `{{c1::被遮的词}}`,`**A:**` 可写补充说明(无则写一个空格)。文件已存在时**追加**新卡(序号接续),不修改旧卡。

格式的权威定义是 `studykit cards check`(`study-cards-audit` 审核时会运行),写完后由它校验,你不需要自己运行。

## 质量规则(Wozniak 最小信息原则)
1. 一卡一个事实;答案要短(一两句以内),长的拆开。
2. 问题明确无歧义,脱离上下文也能看懂(repo 卡要在问题里点明项目和类,如"caffeine 的 FrequencySketch 里……");不要问"是什么"式的开放大题。
3. 不用集合型/枚举型卡("列出所有…"),拆成多张或用 cloze。
4. 优先:测验错题涉及的内容 > 已核实勘误 > 核心概念定义 > 因果与"为什么" > 易混淆概念的区分 > 关键数字与例子。各类型的侧重见档案(如 repo 侧重设计原因、反事实、不变量和边界)。
5. 定义和术语用 cloze;理解类用 basic("为什么…""…和…的区别是什么""去掉…会怎样")。
6. 数量以档案的"卡片"一节为准:基于 `_config/preferences.md` 的 `cards_per_unit`(缺失用 10-25,读取不到也不要中断)取参考上限,各类型再按档案调整;不设下限,宁缺毋滥,不为凑数出卡,没有可考内容就不出卡。语言用 `language`(缺失用中文)。
7. 每张都有 `source`,答案必须能在材料该位置或对应的 `已核实` 勘误条目找到依据,不写两者都没有的内容。repo 的推断(设计意图)只有置信度为高时才出卡,并在答案里写"(设计意图)"。
8. 涉及勘误的卡:答案用权威说法,`source` 追加 `;勘误 E03`;不要出按资料旧说法作答的卡。类型为 `有争议` 的不出唯一答案型卡。
9. 不出卡:纯目录性信息、一次性细节、行号和完整方法签名、你无法核对的内容、`待核实` 勘误。

## 返回(不超过 8 行)
文件路径、新增卡片数、basic/cloze 各多少、其中来自测验错题的数量、引用勘误的卡片数、跳过的重复项数量。
