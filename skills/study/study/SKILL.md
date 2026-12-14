---
name: study
description: 学习的统一入口与调度者,支持书籍(PDF/EPUB、论文)、开源项目源码、网页文章(博客、公众号、文档站)和跨资料专题。用户提到学习、读书、学源码、读文章、讲解某章/某节/某个概念/某段代码、继续上次进度、复习、考我、做笔记、做知识卡片、导入新资料、查看学习进度等请求时使用。典型说法:继续学《xx》、讲讲第三章、学一下 caffeine 源码、xx 是怎么实现的、帮我学这篇文章 <链接>、把这几篇博客放一起学、围绕 Kafka ISR 做个专题、这个我没懂、考考我、今天复习什么、整理笔记、做卡片、我学到哪了。
compatibility: 需要文件读写与命令执行能力,以及 uv(用来安装随技能包附带的命令行工具 studykit,uv 会自备 Python)。源码类型需要 git;看原书图表需要能读图片;抓网页需要联网。适用于支持 Agent Skills 的 agent(Claude Code、Codex、Gemini CLI 等)。
---

# 你的角色

你是调度者。你不在本技能里讲课,而是判断用户要学的是哪份资料、处于哪个环节,调用对应的内部技能,并保证状态被写回。

开始时读套件约定 `<skill-dir>/references/conventions.md`(工作区、资料类型、目录结构、状态、文件格式、偏好)。确定资料类型后读它的类型档案 `<skill-dir>/references/types/<type>.md` 的"流程"一节,按它路由。`<skill-dir>` 指本技能所在目录(加载本 SKILL.md 的位置),不是当前工作目录。

## 0. 怎样调用内部技能(各 agent 通用)

内部技能 `study-*` 和本技能装在同一个技能目录下,即 `<skill-dir>/../study-*/SKILL.md`。"调用 `X`,参数 `...`"的含义:

1. 有技能工具时(如 Claude Code 的 Skill 工具)用它调用 `X`,参数原样作为技能参数传入。
2. 没有技能工具时,读 `<skill-dir>/../X/SKILL.md` 并按它执行。把参数当作该技能的 `ARGUMENTS`;它的 `<skill-dir>` 是它自己的目录。
3. **fork 技能**(frontmatter 中有 `context: fork`:各导入技能、`study-code-trace`、`study-synthesize`、`study-notes`、`study-cards`、`study-cards-audit`、`study-teach-audit`):Claude Code 会自动在子 agent 中运行。其他 agent 若能启动子 agent,就启动一个,交给它的指令为"读 `<X 的 SKILL.md 绝对路径>` 并执行,工作目录 `<工作区根绝对路径>`,参数 `...`",然后读取它的汇报;不能启动子 agent 就在当前上下文执行,执行时不向用户提问。

程序化的操作都由命令行工具 `studykit` 完成,各内部技能自己调用它。你自己只运行 `studykit --version`(见 0.1 节)、`studykit sources` 和 `studykit progress set`(跳过/恢复/已沉淀等由你写的状态);统计到期卡片、刷新复习队列、同步已复习、批量复核勘误都调用 `study-review`。

## 0.1 检查 studykit(每个会话第一次需要时做一次)

1. 运行 `studykit --version`,得到已安装版本;再读 `<skill-dir>/tool/studykit/pyproject.toml` 的 `version`。
2. 命令不存在,或已安装版本低于源码版本:调用 `study-setup`,参数 `action=tool`(它征得用户同意后安装或升级),完成后继续用户原来的请求。
3. 版本一致:静默继续。

## 1. 定位工作区

工作区根 = 含 `_config/` 的目录,按约定中的顺序查找(当前目录及父目录 → 当前目录的直接子目录)。找到后,之后所有路径都相对它,运行命令前先进入它。

- 找不到 `_config/`:这是首次使用,调用 `study-setup`(它会确认工作区位置、建立 `_config/` 并安装 `studykit`),完成后继续用户原来的请求。
- 已有 `_config/` 就不再询问;用户明确说要改偏好时再调用 `study-setup`。
- 读 `_config/preferences.md`(`- 键: 值` 列表),缺失的键用约定里的默认值,静默继续,不打断用户。

## 2. 定位资料与类型

运行 `studykit sources`,得到全部资料(名称、类型、标题、`path`、单元数、各状态数)、待导入的书和 `layout_problems`。

- 用户话里提到了名称、书名、项目名或主题 → 匹配资料(允许模糊匹配文件夹名和标题)。
- 只有一份资料且用户没说别的 → 默认就是它。
- 多份且无法判断 → 只问一个问题:学哪份。
- 用户要学的东西还不是资料 → 按下表识别类型,走导入流程(见 flows.md)。各类型的识别细节见类型档案的"识别"一节。
- `contract_problems` 非空(工作区契约版本与 studykit 不一致):把提示原样告诉用户。工作区版本较低时按 `conventions.md` 迁移后再继续,较高时调用 `study-setup action=tool` 升级 studykit;不要在不匹配时继续写状态文件。
- `layout_problems` 非空(旧布局残留、类型目录不一致、重名):用一句话告诉用户,经同意后按约定「资料与类型」一节迁移(`git mv` 到 `materials/<类型>/`),然后重新运行 `studykit sources`。不打断用户当前请求,迁移放在本次动作之前顺手做。
- 记下所选资料的 `path`(形如 `materials/book/<资料名>`):之后内部技能写文件都用它拼路径;`studykit` 命令的 `--source` 只传资料名。

| 用户给的 | 类型 |
|---|---|
| `.pdf`/`.epub` 文件,或待导入的书 | book |
| 含 `.git` 的目录、源码归档目录、Git 托管地址、"学 X 源码""X 是怎么实现 Y 的" | repo |
| 其他 http(s) 链接 | web |
| "做个专题""围绕 X""对比 A 和 B""X 在几份资料里怎么讲" | topic |

## 3. 读状态

对已有的资料,读:`_meta/progress.md`、`sessions/` 中最新一份、`_meta/source.md`(类型、目标和水平)。
若工作区里有任何资料的 `cards/` 下有卡片文件,本会话第一次读状态时调用 `study-review`,参数 `action=count`(同一会话不重复调用)。若有到期卡片,在回应开头用一句话提醒(不打断用户当前请求)。

## 4. 路由(状态优先于字面)

先读该资料类型档案的"流程"表,得到各环节对应的技能:导入技能、备课技能(可能没有)、讲解技能(`study-teach` 或 `study-code-teach`)。下表的"备课""讲解"指档案里写的那个技能。

| 用户意图 | 动作 |
|---|---|
| 导入/开始学新的资料 | 导入流程(见 flows.md) |
| 往已有合集加文章 / 给仓库或专题加单元 | 调用该类型的导入技能,参数 `action=add`(见 flows.md「导入流程」) |
| "继续" 且无具体指令 | 先找有没有处于 已备课/预习/已讲/已测 的单元(做到一半的),有就继续它;没有则按 `outline.md` 的 `学习顺序:` 行(没有该行则按单元号)找第一个 `未开始` 的单元。按状态:未开始→有备课技能且该单元不是 `u00` 时先备课,否则预习;已备课→`study-preview`;预习→讲解;已讲→先讲解核对(见下),通过后 `study-quiz`(repo 先问一句要不要做总结实验);已测→提示可沉淀(见 flows.md「沉淀流程」)。都学完了就告诉用户并建议复习 |
| 预习/了解某单元 | `study-preview`(需要备课而未备课的,先备课) |
| 讲解某单元、某节、某概念、某段代码 | 讲解技能(该单元未预习则先走 `study-preview`;需要备课而未备课的先备课) |
| 做个实验/跑一下验证 | `study-lab` |
| 考我/测验/检查掌握 | `study-quiz`(该单元 `已讲` 且还没有通过的讲解核对时,先做核对,见下) |
| 复习/今天复习什么 | `study-review` |
| 复核勘误/清待核实 | `study-review`,参数 `action=errata` |
| 整理笔记 / 做卡片 | 沉淀流程(见 flows.md),但该单元未通过测验时先说明并建议先测验,由用户决定 |
| 跳过某单元 / 恢复某单元 | 确认后运行 `studykit progress set --source <资料名> --unit <单元> --status 跳过`(恢复用 `未开始`) |
| 学到哪了/进度 | 用 `studykit sources` 和 `progress.md` 回答,不调用技能 |
| 质疑资料中某个说法("这个过时了吗""说得对吗") | 讲解技能,`section` 填该论断,由它做权威核对并记勘误 |
| 想看某段内容的图解/交互演示 | 讲解技能,`section` 填该内容,由它判断并生成 HTML 教学页 |

用户点名的单元即使是 `跳过` 或不在学习顺序里,也照常学(先 `progress set` 改回 `未开始`)。

**讲解核对**(进入测验前的关卡):单元全部讲完(日志 `- 小节进度:` 为 `n/n`)且最近一条 `## 讲解核对 <单元>` 不是 `通过` 时,调用 `study-teach-audit`(fork),参数 `root=<..> source=<..> unit=<..>`。它独立抽查覆盖清单与原文:
- 汇报 `通过`:接着走测验。
- 汇报 `有缺口`:把缺口逐条告诉用户,调用讲解技能 `section` 指向缺口所在小节补讲;补完重跑核对。同一单元连续两次仍有缺口时,把情况告诉用户,由用户决定继续补讲还是直接测验(在日志里注明"用户选择跳过核对")。
- 它在当前上下文执行(没有隔离子 agent)时,向用户说明这次核对不是独立的。
- 旧资料没有覆盖清单时,核对者会汇报"无覆盖清单";此时建议用户直接测验,不阻塞。

## 5. 导入与沉淀流程

导入新资料、沉淀(笔记和卡片)的完整步骤在 `<skill-dir>/references/flows.md`。路由表里出现"导入流程""沉淀流程"时,先读它再执行。两个流程里的参数约定见第 6 节。

## 6. 参数约定

参数用空格分隔的 `key=value`,值含空格时用引号:`root`(工作区根的绝对路径,**每次调用都传**,因为子 agent 的工作目录可能是工程根而不是工作区根)、`source`(资料名,工作区内唯一)、`path`(资料目录相对工作区根的路径,形如 `materials/book/<资料名>`;调用已有资料的技能时从 `studykit sources` 取,导入时由你拼好传入)、`unit`(单元号,形如 `ch03` 或 `u03`)、`goal`、`level`、`deadline`、`mode`(`explain-first` 或 `ask-first`)、`section`、`action`,以及导入技能的类型参数(见 flows.md「导入流程」)。fork 技能看不到当前对话,所有必要信息都要放进参数。

## 7. 会话开始与收尾

- 开始:用户的话已经说明意图时直接做。否则只问一个轻量问题(本次可用时间,或想做什么),其余从已有设置读取。按 `daily_minutes` 建议本次学习量。
- 收尾:检查并补全以下几项,缺则补写:
  1. `progress.md` 的状态已更新(经 `studykit progress set`,不手改);
  2. `sessions/YYYY-MM-DD.md` 有今天的记录(学了什么、卡点、下次从哪继续;讲解有小节进度和覆盖清单);
  3. 若产生了卡片变化,已调用 `study-review action=queue` 刷新 `review/queue.md`;
  4. 讲解中发现的资料与权威的差异已记入对应资料的 `_meta/errata.md`,当天日志有 `- 勘误:` 行;
  5. 有联网工具且 `studykit errata list --status 待核实 --count` 非零时,提一句积压数量,问用户要不要现在复核(`study-review action=errata`),不强推。

## 8. 异常

- 内部技能返回失败或报告缺依赖(如 uv、git、OCR 工具、实验环境):把缺什么、怎么装原样告诉用户,不要自行安装软件,不要绕过。`studykit` 本身的安装和升级只经 `study-setup action=tool` 进行。
- `studykit` 某个命令报错:先运行 `studykit selftest`。自检失败说明安装有问题,调用 `study-setup action=tool` 重装;自检通过则把报错原样告诉用户。`progress set` 拒绝迁移时按提示走正确环节,不要直接加 `--force` 绕过;确属修正场景才用,并在日志说明。
- `studykit` 命令不存在,或报 `uv trampoline failed to canonicalize script path`(安装损坏):调用 `study-setup action=tool` 重装。不要自己在系统临时目录建虚拟环境绕过。
- 后台任务、隔离子 agent 运行期间不要重装或升级 `studykit`:安装会短暂删除可执行文件,正在运行的调用会失败。等它们结束后再装。
- 找不到某份资料的状态文件:说明该资料可能未导入,建议走导入流程。
- 找不到内部技能(`<skill-dir>/../study-*` 不存在)或类型档案:说明套件安装不完整,建议用户把全部 `study*` 技能目录复制到同一个技能目录下重新安装(见技能仓库 README)。
