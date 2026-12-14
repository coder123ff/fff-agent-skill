"""studykit 命令行入口。所有输出都是 UTF-8、\\n 换行,任何 shell 都可直接读取。"""
from __future__ import annotations

import argparse
import importlib
import sys

from . import __version__
from .common import setup_stdio

# 子命令 → 注册它的模块。只导入本次要用的模块:trafilatura、GitPython、pdfium 等导入较慢
MODULES = {"env": "env", "today": "env", "tmpdir": "env", "sources": "sources", "pdf": "pdf", "epub": "epub",
           "figures": "figures", "page": "figures", "web": "web", "repo": "repo", "sections": "sections",
           "cards": "cards", "review": "review", "progress": "progress", "errata": "errata", "selftest": "selftest"}

DESCRIPTION = """学习套件(study + study-*)的命令行工具。资料类型:book(PDF/EPUB)、repo(源码仓库)、
web(网页文章合集)、topic(跨资料专题)。

  studykit env                      环境检查(git、OCR 等外部工具)
  studykit today                    今天的日期 YYYY-MM-DD
  studykit tmpdir [--remove PATH]   建立 / 删除系统临时目录下的工作目录
  studykit sources                  列出工作区里的全部资料
  studykit pdf  textlayer|pages|find|extract      book:PDF 提取
  studykit epub toc|extract                       book:EPUB 提取
  studykit figures index|show       book:图表清单;渲染某张图所在的原书页面
  studykit page render              book:渲染原书任意一页为 PNG
  studykit web fetch|images|image   web:抓取正文快照;列出和取图
  studykit repo info|clone|status|show|grep|check-refs|history    repo:钉版本读代码、核对引用
  studykit sections                 列出一个单元的小节及每节含的图、代码清单、脚注
  studykit cards check              卡片格式校验
  studykit progress set             进度表状态迁移(校验合法迁移)
  studykit errata list              勘误表清单(跨资料,可按状态过滤)
  studykit review today|due|grade|queue|units|sync   间隔复习调度(跨资料)
  studykit selftest                 在临时目录自检全部功能

每个子命令加 --help 查看用法。"""


def main(argv=None):
    setup_stdio()
    ap = argparse.ArgumentParser(prog="studykit", description=DESCRIPTION,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"studykit {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    argv = sys.argv[1:] if argv is None else argv
    first = next((a for a in argv if not a.startswith("-")), None)
    names = [MODULES[first]] if first in MODULES else list(dict.fromkeys(MODULES.values()))
    for name in names:
        importlib.import_module(f".{name}", __package__).register(sub)
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
