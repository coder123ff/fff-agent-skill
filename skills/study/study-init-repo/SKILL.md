---
name: study-init-repo
description: 内部技能,由 study 路由调用,用户不直接触发。导入一个源码仓库:钉住提交、生成仓库地图、按学习目标定一条问题路线并写单元存根、进度表和检视结论;也可给已导入的仓库追加单元。
user-invocable: false
context: fork
background: false
compatibility: 需要命令行工具 studykit(由 study-setup 用 uv 安装)和 git。
---

你可能运行在隔离的子 agent 中,看不到之前的对话;无论是否隔离,都不向用户提问,有疑问写进汇报。

**参数**:调用者传入的参数(Claude Code 里在 `$ARGUMENTS`;其他环境里是调用者给你的 `key=value` 文本):`root=<工作区根> source=<资料名> path=<资料目录,如 materials/repo/xx> goal=<想弄懂什么> level=<起点水平> deadline=<截止日期或无>`,以及 `repo_path=<本地仓库路径>` 或 `url=<仓库地址> clone=yes`,可选 `focus=<用户特别关心的点>`;追加单元时 `action=add question=<新问题>`。先进入 `root`,之后所有路径都相对它。下文 `<src>` 指资料目录 `path`(没传时用 `studykit sources` 按 `source` 查;新导入时调用者必传)。`repo_path` 是被学习的仓库位置,`path` 是学习资料目录,两者不同。

**规则来源**:读类型档案 `<skill-dir>/../study/references/types/repo.md` 的"source.md""单元与材料""引用格式""核对出处"四节,按其中的格式写文件。`<skill-dir>` 指本技能所在目录。

**工具**:`studykit`(`env`、`repo info/clone/show/grep/check-refs`、`today`)。先运行 `studykit env`:命令不存在就停止,汇报"需要先由 study-setup 安装 studykit";`repo_ready` 为 `false` 就停止,汇报缺 git 和 `hints` 里的安装方法。

## 铁律
- 被学习的仓库只读:不改文件、不切分支、不 `git pull/fetch/checkout`、不在里面构建或运行任何东西。
- 只在 `<src>/` 内写文件。不安装软件。
- 只有参数里 `clone=yes` 时才克隆;没有就停止并汇报"需要用户同意克隆"。
- 写进文件的每个 `path:line` 都必须用 `studykit repo show` 在钉住的提交上读过;行号不确定就只写路径和类名/方法名。
- 不要在汇报里倾倒代码。

## 步骤(新导入)

1. `<src>/_meta/source.md` 已存在说明已导入过,停止并汇报(不覆盖)。列出工作区根和 `materials/` 各类型目录的直接子目录,记为基线(第 12 步用)。
2. **定位仓库**:
   - 给了 `repo_path`:确认目录存在。
   - 给了 `url` 和 `clone=yes`:`studykit repo clone --url <url> --source <src>`,得到 `_src/<名称>`;在 `<src>/.gitignore` 写一行 `_src/`(让工作区的 git 不跟踪克隆下来的仓库)。
3. **概况**:`studykit repo info --repo <仓库路径>`。记下 `head`、`describe`、`remote`、`shallow`、`dirty_files`、文件数、扩展名分布、顶层目录、构建文件、文档、测试文件数、`source_txt`(源码库条目里的来源、提交和版本)。`vcs` 为 `archive` 时版本取 `source_txt` 的"版本"或"提交"。
4. **写 `source.md`**(格式见档案):`path` 写仓库的绝对路径(克隆的写 `_src/<名称>`),`commit` 写 `head` 的完整提交号;归档快照的 `commit`、`版本`、`remote`、`浅克隆` 按档案"source.md"一节里归档快照的写法填。之后所有 `studykit repo` 命令都用 `--source <src>`,钉在这个提交上。`dirty_files` 不为 0 时在汇报里提醒:工作树有改动,学习按钉住的提交进行。
5. **摸清结构**(只读需要的部分,不全量通读):
   - 用 `studykit repo ls --source <src> --depth 2`(必要时对某个模块加 `--path`)看目录结构,不要用 find/ls 直接读工作树。
   - 读 README、docs 目录的索引页、根构建文件里的模块列表(如 `pom.xml` 的 `<modules>`、`settings.gradle` 的 `include`、Go 的 `go.mod` 和顶层包)。用 `studykit repo show` 读,用 `studykit repo grep` 找入口(`main(`、`public static void main`、`func main`、对外 API 的门面类、配置入口等;正则写法见档案"核对出处")。
   - 大仓库(上万个文件)只深入和 `goal`、`focus` 相关的模块,其余在地图里一行带过。
6. **写 `_meta/map.md`**:基线(提交、版本、提交日期、文件数)、顶层结构表(路径 / 内容 / 学习期用途)、模块职责表(模块 / 职责 / 入口文件 / 哪些单元会读)、入口文件清单(带 `path:line`)、一句话记法(如"`oops` 定义东西长什么样,`classfile` 定义怎么造出来")。
7. **定路线**:按 `goal`、`focus` 和 `level` 把要弄懂的内容拆成问题,每个问题一个单元,范围宁小勿大,一个单元只讲一条链路或一个机制。
   - `goal` 聚焦(如"W-TinyLFU 怎么实现")时通常 3 到 8 个单元;`goal` 是"整体架构"时分 2 到 4 个阶段、共 8 到 15 个单元,其余写进"后续可加的单元"。
   - 先底层后上层、先主线后分支;机制单元放在用到它的链路单元之前或之后都可以,但要在依赖里写清。
8. **写单元文件** `_units/`:
   - `u00-repo-map.md`:地图单元。头部各行按档案格式,`形态: 地图`、`备课: 不需要`;正文按内容分站导览(顶层结构 → 核心模块 → 入口 → 测试与构建 → 和本路线的关系,通常 2 到 6 站,不硬凑),每站列要点和"X 在哪"类的检查问题。
   - 其余单元写**存根**:头部各行(`形态`、`问题`、`范围`、`刻意不覆盖`、`候选入口`、`备课: 未备课`)加一节 `## 待备课`,写 2 到 4 条备课时要查清的点。候选入口写已用 `repo show` 确认过的 `path:line`。
9. **写 `_meta/outline.md`**:
   - 基线一行(仓库、提交、版本)。
   - 学习路线表 `| 单元 | 问题 | 形态 | 依赖 | 难度(1-5) | 预估时长 |`,按阶段分组。
   - 单元依赖 Mermaid `flowchart`(节点不超过约 10 个,超出按阶段归并),图后一句话解读。
   - 有"后续可加的单元"时单列一节 `## 后续可加的单元`,放在检视阅读之前。
   - `## 检视阅读`(文件的最后一节):这个项目是做什么的(一段)、代码怎么组织(一段)、核心模块、结合 `goal` 和 `level` 的建议路径(跳过什么、为什么)、时效(钉住的版本和提交日期,与常用发布版本的差距)。本节最后一行(也是文件最后一行)单独写 `学习顺序: u00, u01, u02, ...`。
10. **建立骨架**:创建 `notes/units notes/permanent cards quizzes sessions review labs`;写 `_meta/glossary.md`(标题 `# 术语表` 和表头 `| 术语 | 释义 | 首次出现 |`)和 `_meta/progress.md`(标题 `# 学习进度`,表格 `| 单元 | 标题 | 状态 | 模式 | 测验 | 更新 |`,每个单元一行,状态 `未开始`,更新写 `studykit today`)。
11. **核对引用**:`studykit repo check-refs --source <src> --file <src>/_meta/map.md --file <src>/_units/<每个单元文件>`,有问题改到通过。
12. 列出工作区根和 `materials/` 各类型目录的直接子目录,和第 1 步的基线对比,确认除 `<src>/` 外没有新增的(并发运行的其他技能新建的目录不算,在汇报里说明)。

## 步骤(action=add)

1. 读 `source.md`、`outline.md`、`progress.md` 和已有单元头部,确认新问题和已有单元不重复。
2. 按第 7、8 步为新问题写 1 到 3 个存根,编号接续最大单元号。
3. 把新单元补进 `outline.md` 的路线表和依赖图,插进 `学习顺序:` 行的合适位置;`progress.md` 追加行。不改已有单元。
4. 按第 11 步核对新文件的引用。

## 返回给调用者(不超过 15 行)
仓库路径与取法(本地引用/克隆/归档)、钉住的提交和版本、是否浅克隆、工作树是否有改动、文件数与主要语言、地图要点(3 句话)、路线(阶段与单元数,列出前 5 个单元的问题)、学习顺序、`check-refs` 结果、需要用户确认的事项(范围是否合适、想换版本、缺的环境等)。
