# 不提供安装脚本，安装即手动复制

取代 [ADR 0001](0001-suite-layout.md) 中"`install.py` 是唯一分发机制"一条。

不提供安装脚本。使用者从 git 克隆（或发布包）取得仓库，把 `skills/<技能组>/` 下的全部技能目录复制到目标的技能目录（`.claude/skills/`、`.agents/skills/`，或用户级的 `~/.claude/skills/`、`~/.agents/skills/`）。安装说明放在仓库根 `README.md`。

## Considered Options

- 保留 `install.py`（放在 study 技能内）：脚本在待安装的包里面，使用者必须先拿到技能目录才能运行它，而拿到目录后一条复制命令就能完成同样的事。它的完整性检查与 studykit 版本提示分别被 `study/SKILL.md` 的运行时检查和 `study-setup` 覆盖。否决。
- 脚本放仓库顶层、不随技能分发：能避免先有鸡还是先有蛋的问题，但只为一条复制命令维护一份跨平台脚本，不值得。否决。

## Consequences

- 升级时使用者需先删除旧的同名技能目录再复制，避免残留已删除的文件；README 写明。
- 安装副本不完整时，`study/SKILL.md` 的运行时检查会发现并提示重新复制。
- 若日后技能组增多、分发对象扩大，再评估脚本或插件市场等机制。
