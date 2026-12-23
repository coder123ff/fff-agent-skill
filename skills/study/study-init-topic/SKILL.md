---
name: study-init-topic
description: 内部技能,由 study 路由调用,用户不直接触发。建立跨资料专题:把问题拆成子问题,在工作区已有资料里找每个子问题的材料,写材料矩阵、单元存根、大纲和进度表,列出建议导入的材料;也可在导入新材料后补进矩阵。
user-invocable: false
context: fork
background: false
compatibility: 需要命令行工具 studykit(由 study-setup 用 uv 安装)。
---

你可能运行在隔离的子 agent 中,看不到之前的对话;无论是否隔离,都不向用户提问,有疑问写进汇报。

**参数**:`root=<工作区根> source=<专题名> path=<资料目录,如 materials/topic/xx> question=<核心问题> goal=<..> level=<..> deadline=<..>`;补材料时 `action=add material=<新导入的资料名>`。先进入 `root`,之后所有路径都相对它。下文 `<src>` 指 `path`(没传时用 `studykit sources` 按 `source` 查;新建时调用者必传)。

**规则来源**:读类型档案 `<skill-dir>/../study/references/types/topic.md` 的"source.md""单元与材料""引用格式"三节。`<skill-dir>` 指本技能所在目录。

**工具**:`studykit sources`、`studykit sections`、`studykit repo grep/show`(引用仓库资料时)、`studykit today`。

## 铁律
- 只在 `<src>/` 内写文件,不改被引资料的任何文件。
- 不联网抓材料,不导入新资料;缺的材料只写进"建议导入"。
- 矩阵里的每个位置都要实际看过(书看 `_text` 对应章节,文章看快照小节,仓库用 `repo show`),不凭标题猜。

## 步骤(新建)

1. `<src>/_meta/source.md` 已存在则停止并汇报。列出工作区根和 `materials/` 各类型目录的直接子目录,记为基线(收尾用)。
2. **拆子问题**:按问题本身的复杂度把 `question` 拆成 1 到 8 个子问题,每个子问题一个单元;只有一个子问题也正常,不硬拆。顺序是先概念后实现、先共识后分歧,最后一个单元通常是"综合与取舍"。
3. **找材料**:`studykit sources` 列出全部资料。先读每份资料的 `_meta/source.md`(`goal`)、`outline.md`、`glossary.md`(repo 另读 `map.md`)判断相关性。**大纲和地图只说明资料自己关心什么,不代表某个机制和专题无关**:资料的目标与专题不同,但其中某个机制能作对照或反例时同样可用,所以每份资料至少用关键词搜一次(如 `studykit repo grep --source <资料> -i --pattern "circuit|breaker"`),不能只凭大纲就排除。
   再到具体位置确认(每个位置都要实际读到):
   - book:`studykit sections --source <资料> --unit chNN` 找小节和页码;
   - web:读 `_meta/articles.md`(作者、发布、来源类型、时效从这里取),再看快照的小节标题;
   - repo:已有单元导读里的位置(未备课的存根里没有可用位置);没有就 `studykit repo grep --source <资料> --pattern <关键词>` 找候选,再用 `studykit repo show` 读过并以 `` `[<资料名>] path:line` `` 引用。
   每个子问题最好有 2 份以上、角色不同(概念/实现/观点/数据/对照)的材料;只有一份时也照写,在汇报里说明。
4. **列建议导入**:某个子问题没有材料、或只有一种角色时,写进 `materials.md` 的"## 建议导入":需要什么材料、为什么、从哪获取(官方文档、某本书、某个仓库,写到能找到的程度,不编造 URL)。
5. **写文件**:
   - 目录:创建 `_meta _units notes/units notes/permanent cards quizzes sessions review`。
   - `_meta/source.md`:第一行 `# <专题标题>`,第二行 `- type: topic`,再写 `goal`、`level`、`deadline`、`时效敏感度`(取被引资料里时效敏感度最高的一档,即最需要小心核对的那一档)、`问题`。
   - `_meta/materials.md`:第一行 `# 材料矩阵`,再按档案格式写矩阵和"## 建议导入"。
   - `_units/uNN-<slug>.md` 存根:头部 `# uNN <子问题>`、`- 问题:`、`- 材料:`(资料名 + 位置)、`- 备课: 未备课`,加一节 `## 待备课`,写这个子问题里预计会有的对照点和分歧。
   - `_meta/outline.md`:专题简介、子问题列表(单元、子问题、材料数、难度、预估时长)、子问题依赖 Mermaid、`## 检视阅读`(这个专题要回答什么、各资料在其中的角色、建议路径、时效和版本提醒);检视阅读是最后一节,最后一行(也是文件最后一行)单独写 `学习顺序: u01, u02, ...`。
   - `_meta/glossary.md`(标题 `# 术语表` 和表头 `| 术语 | 释义 | 首次出现 |`;"首次出现"写单元号)。
   - `_meta/progress.md`:标题 `# 学习进度`,表头 `| 单元 | 标题 | 状态 | 模式 | 测验 | 更新 |`,每个单元一行:`| uNN | <子问题> | 未开始 | | | <studykit today> |`("模式""测验"留空)。

## 步骤(action=add)

1. 读 `materials.md`、`outline.md` 和各单元存根。
2. 在新资料 `material` 里为每个子问题找位置(同第 3 步),补进矩阵;从"建议导入"里删掉已满足的条目。
3. 已备课的单元的 `- 材料:` 行追加新材料,并在该单元头部下加一行 `- 待补充: <material>`(下次备课时由 `study-synthesize` 补进综合文本);未备课的单元直接更新 `- 材料:` 行。
4. 新材料带来新的子问题时,按新建第 2、5 步追加单元,并更新大纲和学习顺序。

## 收尾

列出工作区根和 `materials/` 各类型目录的直接子目录,和第 1 步的基线对比,确认除 `<src>/` 外没有新增的(并发运行的其他技能新建的目录不算,在汇报里说明)。

## 返回给调用者(不超过 12 行)
子问题列表(单元号 + 一句话)、每个子问题的材料数和角色、只有一份材料的子问题、建议导入的材料(逐条,供 study 问用户)、学习顺序。
