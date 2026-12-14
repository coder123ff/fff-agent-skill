---
name: study-review
description: 内部技能,由 study 路由调用,用户不直接触发。跨资料(书、源码、文章、专题)汇总到期卡片,逐张做间隔复习并回写调度状态;也提供到期数量统计、复习队列刷新、单元巩固状态同步和待核实勘误的批量复核。
user-invocable: false
compatibility: 需要命令行工具 studykit(由 study-setup 用 uv 安装)。
---

**参数**:调用者传入的参数(Claude Code 里在 `$ARGUMENTS`;其他环境里是调用者给你的 `key=value` 文本):
- `root=<工作区根>`:先进入它再运行命令(没传则用当前目录)。
- `action=review`(默认):做一次复习。可选 `source=<资料>`(只复习某份资料)、`limit=<张数>`(默认取 `_config/preferences.md` 的 `review_session_size`,缺失用 20)。
- `action=count`:只统计到期卡片数,一句话返回,不做复习。
- `action=queue`:刷新各资料的 `review/queue.md` 并同步单元的"已复习"状态,一句话返回。
- `action=errata`:批量复核 `待核实` 勘误(见下),可选 `source=<资料>`。

本技能在主对话中运行。调度由 `studykit review` 执行(FSRS 算法,即 Anki 的默认算法;按天调度,不手算)。它从当前目录向上找含 `_config/` 的目录作为工作区根,所以要在工作区根或其子目录运行;也可以加 `--root <工作区根>`。输出统一 UTF-8 和 `\n` 换行,任何 shell 都可直接读取。JSON 里的 `material` 是资料名,`source` 是卡片的出处。

## action=count
运行 `studykit review due --count`,用一句话返回(例:"今天有 12 张卡到期,其中 3 张逾期")。无到期则返回"今天没有到期卡片"。

## action=queue
1. 运行 `studykit review queue`。
2. 运行 `studykit review sync` 同步单元状态(见下文"单元状态")。
3. 返回各资料的卡片总数和今日到期数。

## action=review

1. 取到期卡片:`studykit review due --limit <limit> [--source <资料>]`。输出为 JSON 列表(含 `material`、`file`、`id`、`type`、`front`、`back`、`source`)。没有到期卡片就告诉用户并结束。
2. **交错**:把卡片顺序打散,尽量让不同单元、不同资料的卡片交替出现,不要连续出同一个单元。
3. 开场一句话:今天共 N 张,预计用时(每张约 1 分钟)。然后**逐张**进行:
   - basic 卡:只显示 `front`。cloze 卡:显示 `front`,其中 `{{c1::…}}` 处替换成 `[…]`。
   - **停下等用户作答**(用户可以说"不记得")。
   - 揭晓 `back`(cloze 揭晓被遮部分)和 `source`。
   - 你判断并建议评分:0 忘了 / 1 模糊 / 2 想起 / 3 轻松。用一句话说明理由,允许用户一个数字覆盖。
   - 运行 `studykit review grade --file <file> --id <id> --grade <0-3>`,读取返回的新 `due`。`<file>` 用 `review due` 输出里的 `file` 原样传(形如 `materials/book/<资料>/cards/<单元>.md`)。
   - 评分为 0 的卡,在本次会话末尾再出一次,不再改调度。
4. 结束后:
   - 运行 `studykit review queue` 刷新各资料的 `review/queue.md`。
   - 运行 `studykit review sync` 同步单元状态(见下文)。
   - 汇报:复习张数、各评分数量、遗忘最多的概念(列出,建议回到讲解或补笔记)、下次到期的数量分布。
   - 涉及的每份资料在 `sessions/YYYY-MM-DD.md` 追加 `## 复习` 一节。

## 单元状态
运行 `studykit review sync`(工具按 `studykit review units` 的 `consolidated` 判定,经进度状态机原子写回):
- 该单元所有卡的间隔都 ≥ 21 天且当前状态是 `已沉淀` → 改为 `已复习`。
- 不再满足(有卡片遗忘)且当前状态是 `已复习` → 改回 `已沉淀`。
- 其他状态不动。不手改 `progress.md`。

## action=errata(批量复核待核实勘误)
1. 运行 `studykit errata list --status 待核实 [--source <资料>]`。为空就返回"没有待核实勘误"。
2. 没有联网工具(如 WebSearch/WebFetch)且条目不涉及工作区里的 repo 资料时,只返回积压数量和分布,不做复核。
3. 逐条按套件约定 `<skill-dir>/../study/references/conventions.md` 的"权威核对""勘误表"两节查证(来源分级、`已核实` 门槛照它执行;`<skill-dir>` 指本技能所在目录):
   - 查到高等级来源支持权威说法:更新原条目(状态 `已核实`、补来源和核对日期),不新增 id。
   - 查证后发现资料其实没错:更新条目说明核对结论,类型改为合适的值或按约定删除该条(同一位置同一论断只记一条)。
   - 仍查不到:保持 `待核实`,在汇报里说明卡在哪。
4. 转正的条目若已被卡片或笔记引用为 `待核实`(此前不允许,理论上没有),或对应内容已有按资料旧说法出的卡:列出受影响的卡片 id 和笔记文件,建议用户走一次 `study-cards-audit`,不静默改。
5. 汇报:复核条数、转正数、维持数、受影响卡片;在涉及资料的 `sessions/YYYY-MM-DD.md` 追加 `## 复习` 一节注明本次是勘误复核。

## 规则
- 不要替用户直接评分到 3;没有用户作答依据时不要给 3。
- 不要手算日期和间隔,一律由 `studykit review` 计算。
- 复习只考卡片内容,不展开新知识;用户想深挖时,建议单独回到讲解。
- 用户想看卡片出处的原文时可以给他看,不展开讲解:book 的图表用 `studykit figures show` 或 `studykit page render`(给出图片路径);repo 用 `studykit repo show --source <资料> --path <文件> --lines <范围>` 摘出那几行;web 引用快照里的那一段。
