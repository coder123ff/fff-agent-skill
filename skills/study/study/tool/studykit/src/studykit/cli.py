"""studykit command-line entry point. All output is UTF-8 with \\n line endings, readable directly from any shell."""
from __future__ import annotations

import argparse
import importlib
import sys

from . import __version__
from .common import setup_stdio

# subcommand -> module that registers it. Import only the needed module: trafilatura, GitPython, pdfium, etc. are slow to import
MODULES = {"env": "env", "today": "env", "tmpdir": "env", "sources": "sources", "pdf": "pdf", "epub": "epub",
           "figures": "figures", "page": "figures", "web": "web", "repo": "repo", "sections": "sections",
           "cards": "cards", "review": "review", "progress": "progress", "errata": "errata", "selftest": "selftest"}

DESCRIPTION = """Command-line tool for the single study skill. Material types: book (PDF/EPUB), repo (source repository),
web (collected web articles), topic (cross-material topic). Genres: technical, nonfiction, math, language, paper.

  studykit env                      environment check (external tools such as git and OCR)
  studykit today                    today's date YYYY-MM-DD
  studykit tmpdir [--remove PATH]   create / remove a private working directory under the system temp directory
  studykit sources                  list all materials in the workspace
  studykit pdf  textlayer|pages|find|extract      book: PDF extraction (see pdf extract --help for spec format)
  studykit epub toc|extract                       book: EPUB extraction (see epub extract --help for spec format)
  studykit figures index|show       book: figure index; render the original page containing a figure
  studykit page render              book: render any original book page as PNG
  studykit web fetch|images|image   web: fetch a body snapshot; list and fetch images
  studykit repo info|clone|status|show|grep|check-refs|history    repo: pinned-version code reading, citation checking
  studykit sections                 list a unit's sections and each section's figures, code listings, footnotes
  studykit cards check              card format check (rejects empty files)
  studykit progress set             progress transitions with quiz/audit/cards gates and logged skip flags
  studykit errata list              errata list (cross-material, filterable by status)
  studykit review today|due|grade|queue|units|sync    spaced review scheduling (cross-material)
  studykit selftest                 self-test all features in a temporary directory

Spec formats are in the --help output of `studykit pdf extract` and `studykit epub extract`.
Run any subcommand with --help for usage."""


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
