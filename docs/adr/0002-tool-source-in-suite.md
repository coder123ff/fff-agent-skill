# studykit 源码随技能组分发，安装时就地构建

取代 [ADR 0001](0001-suite-layout.md) 中"wheel 提交进 git""工具源码放顶层 `tools/`"两条。

studykit 源码放在 `skills/study/study/tool/studykit/`，随技能组复制到目标机，`study-setup` 用 `uv tool install <源码目录>` 构建并安装。版本以该目录 `pyproject.toml` 的 `version` 为准。仓库不再提交 wheel，也没有构建脚本。

## Considered Options

- 继续提交 wheel：每次改源码都要重建并提交二进制，源码与 wheel 可能不同步，没有机制拦截。否决。
- 源码放顶层 `tools/` 并在安装时拷贝：安装单位是技能组，顶层目录不会被分发。否决。

## Consequences

- 源码即安装内容，不再违反"技能组 = 安装的最小整体单位"。
- 首次安装和升级多一次本地构建，需要联网下载构建后端 `uv_build`（依赖本来就要联网下载）。
- `install.py` 复制时忽略 `.venv`、`dist`、`__pycache__` 等开发产物；`check` 读 `pyproject.toml` 判断源码是否齐全。
- `uv.lock` 只服务开发环境，安装以 `pyproject.toml` 的依赖范围为准。
