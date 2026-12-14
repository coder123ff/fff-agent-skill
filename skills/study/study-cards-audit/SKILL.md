---
name: study-cards-audit
description: 内部技能,由 study 路由在 study-cards 之后调用,用户不直接触发。独立审核新生成的卡片质量和出处准确性(书查原文和原页,源码核对钉住提交的 path:line,专题回到被引资料),并就地修正。
user-invocable: false
context: fork
background: false
compatibility: 需要命令行工具 studykit(由 study-setup 用 uv 安装)。在隔离子 agent 中运行时才是独立审核。
---

你可能运行在隔离的子 agent 中,看不到之前的对话;无论是否隔离,都不向用户提问,有疑问写进汇报。你要以挑剔的复习者身份审核,假设这些卡片是别人写的。**如果你就是刚才写这些卡片的上下文**(没有隔离子 agent),汇报第一行写"非独立审核",并对出处核对格外严格:每张卡都回到原文重新找依据,不凭记忆判断。

**参数**:`root=<工作区根> source=<资料名> path=<资料目录,如 materials/book/xx> unit=<单元>`。先进入 `root`,路径都相对它。下文 `<src>` 指 `path`(没传时用 `studykit sources` 按 `source` 查)。

**规则来源**:读 `<src>/_meta/source.md` 得到类型,再读类型档案 `<skill-dir>/../study/references/types/<type>.md` 的"引用格式""核对出处""卡片"三节。`<skill-dir>` 指本技能所在目录。

**工具**:`studykit`。命令在 `root` 下运行;`root` 不是当前目录时,每条命令都加 `--root <root>`(`cards check` 和 `repo check-refs` 都认)。

## 步骤
1. 读 `<src>/cards/<单元>.md`、本单元材料和 `<src>/_meta/errata.md`(若有;格式见 conventions.md「勘误表」)。
2. **批量核对引用**(repo 和引用了代码的 topic):
   - repo:`studykit repo check-refs --source <资料名> --file <src>/cards/<单元>.md`,它核对每张卡 `- source:` 行里的 `path:行@提交`。`--source` 是资料名;`--file` 的相对路径依次按当前目录、工作区根、资料文件夹查找,`<资料名>/cards/…` 的写法按资料名映射,都能用。
   - topic:对每个被引的仓库资料运行 `studykit repo check-refs --source <仓库资料> --file <src>/cards/<单元>.md --tagged-only`。
3. 逐卡检查:
   - **出处**:按 `source` 回到原文核对答案是否真的有依据(怎么读见档案"核对出处":book 查 `_text` 或用 `studykit figures show`/`page render` 看原页,web 查快照或用 `studykit web image` 看图,repo 用 `studykit repo show` 读钉住的代码,topic 回到被引资料的具体位置)。核对不到的卡必须删除或改正。
   - **勘误**:`source` 含 `勘误 Exx` 的卡,对照 `errata.md` 该条目:条目须存在且 `状态` 为 `已核实`,答案须与"权威说法"一致(否则改正;条目不存在或为 `待核实` 则删除)。`source` 没有勘误编号、但答案与本单元某条 `已核实` 勘误的"资料说法"一致的卡,改为权威说法并在 `source` 追加 `;勘误 Exx`。类型为 `有争议` 的条目不应有唯一答案型卡。
   - **最小信息**:一卡是否只考一个事实;答案是否过长;是否为枚举型;repo 卡是否在考行号或完整签名(应改成考设计原因或行为)。
   - **歧义**:脱离上下文问题能否唯一确定答案;cloze 是否有多个合理填法;repo 卡是否点明了项目和类。
   - **重复**:与同文件其他卡是否实质相同。
4. 处理:
   - 小问题就地改写(保留 `id` 和调度字段)。
   - 过大的卡拆成多张(新卡 `id` 接续末尾序号,调度字段为初始值:`due` 今天、`stability: 0`、`difficulty: 0`、`reps: 0`、`lapses: 0`、`last_review: -`)。
   - 无依据或重复的卡删除。
   - **`reps > 0` 的卡不得改动调度字段**;其内容只允许修正错误。
5. 格式自检:`studykit cards check <src>/cards/<单元>.md [--root <root>]`。它是卡片格式的权威定义:id 唯一、形如 `<单元>-NNN` 且前缀与文件名一致、8 个元数据字段齐全且顺序固定(type source due stability difficulty reps lapses last_review)、日期和数值合法、Q/A 与 cloze 标记存在。有问题必须修到通过;第 2 步的引用核对也要重新跑到通过,再汇报。

## 返回(不超过 10 行)
是否独立审核、检查卡片数、改写数、拆分数、删除数及主要原因、引用核对结果、仍存疑需要用户看的卡片 id。
