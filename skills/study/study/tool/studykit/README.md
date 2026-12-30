# studykit

Command-line tool for the single `study` skill. Everything in the stages that needs a program calls it:

- book: PDF/EPUB chapter extraction, figure index, and original book page rendering;
- web: web article body snapshots (fetch or read a saved HTML file) and image extraction (local `file:` images only from `saved-html` snapshots, restricted to the original HTML directory);
- repo: source repository overview, pinned-commit file reading and search, `path:line` reference verification, and history (both git and archive snapshots without `.git`);
- general: unit section listing, card validation (rejecting empty card files), cross-material spaced-repetition scheduling (FSRS), gated progress table state transitions (`progress set`, validated, atomic write-back, escaped table cells), errata listing (`errata list`), and material listing plus layout/contract checks (`sources`).

Materials live under the workspace at `materials/<type>/<material-name>/`; `--source` takes the material name (the legacy layout, direct child directories of the root, is still supported and `sources` suggests migration). Workspace contract version 3 adds the `genre:` field, `_meta/teaching/<unit>.md`, and per-question quiz records; `sources` reports `contract_problems` until old workspaces are migrated as described in `skills/study/study/references/conventions.md`.

Use mature libraries instead of hand-writing: dependencies are pure Python or ship prebuilt wheels on each platform, so `uv tool install` installs everything in one command:

| Purpose | Library |
|---|---|
| PDF text layer per-character coordinates and page rendering | [pypdfium2](https://pypi.org/project/pypdfium2/), [Pillow](https://pypi.org/project/pillow/) |
| EPUB package structure and table of contents | [EbookLib](https://pypi.org/project/EbookLib/) |
| HTML preprocessing and conversion to Markdown | [BeautifulSoup](https://pypi.org/project/beautifulsoup4/), [markdownify](https://pypi.org/project/markdownify/) |
| Markdown block splitting (sections, code blocks) | [markdown-it-py](https://pypi.org/project/markdown-it-py/) |
| Web body and metadata extraction, fetching | [trafilatura](https://pypi.org/project/trafilatura/), [requests](https://pypi.org/project/requests/) |
| Source repositories (pinned-commit file reading, search, history, clone) | [GitPython](https://pypi.org/project/GitPython/) (requires system git) |
| Spaced-repetition scheduling (FSRS) | [py-fsrs](https://pypi.org/project/fsrs/) |

Still hand-written: PDF layout reconstruction (`pdftext.py`, turning per-character coordinates into chapter text that preserves code indentation, deskews skewed pages, separates two-column layouts, and handles Chinese/Japanese typesetting; no mature library does this equally well and the PyMuPDF family is AGPL-licensed), the card file format, and the `path:line` citation recognition rules.
Scanned PDF OCR additionally needs ocrmypdf and tesseract (optional; `studykit env` prints hints).

## User installation

The `setup` stage usually installs it for you, or manually:

```bash
uv tool install --force <skills directory>/study/tool/studykit
studykit selftest
```

## Development

```bash
cd skills/study/study/tool/studykit
uv sync
uv run pytest -q
uv run studykit selftest
```

After changing PDF extraction (`pdftext.py`, `pdf.py`), run a regression on an imported book: extract the book again into a temporary directory, compare it character by character with `<book>/_text/` after stripping whitespace, and make sure differences come only from intentional improvements. After changing web extraction (`web.py`, `htmlmd.py`), in addition to the local fixtures in selftest, compare saved pages from several common platforms against the output.

## Release

Update the version in `pyproject.toml` and `src/studykit/__init__.py` (both must match) and commit; no packaging step is needed. `study` compares `studykit --version` with the version in `pyproject.toml` at the start of a session and prompts the user to upgrade when the installed tool is old; on upgrade the `setup` stage rebuilds and installs from the source directory with `uv tool install --force`.
