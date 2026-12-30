# Contributing to dreamland

## Setup

You need macOS or Linux, git and [uv](https://docs.astral.sh/uv/). CI uses uv 0.14.0 and Python 3.13. You need Node with npm only to change the TypeScript and CSS in `web/src/`, which run in the page that shows an app.

Fork the repository on GitHub, clone your fork, and make a branch for your change:

```bash
git clone https://github.com/<your name>/dreamland.git
cd dreamland
git switch -c <your branch>
uv sync --locked
uv run pre-commit install
```

`uv sync` downloads the packages that `uv.lock` names. `pre-commit install` adds the checks that run before each commit and each push. The first commit downloads the uv version that `.pre-commit-config.yaml` names.

The tests need two more downloads:

```bash
PLAYWRIGHT_SKIP_BROWSER_GC=1 uv run --locked playwright install --only-shell chromium webkit firefox
PYTHONPATH=tests uv run --locked python -c "import browsers; browsers.pyodide.fetch(browsers.FILES)"
```

The first command gets Playwright's own Chromium, WebKit and Firefox. Without the variable, it can delete the Playwright browsers of your other projects. On Linux, add `--with-deps`, which also installs system libraries and needs `sudo`. The second command puts Pyodide (9 MB), the Python that runs inside the page, into `~/.cache/dreamland`.

Some tests work offline: they install dreamland into a new project from uv's cache. Fill the cache once, from the repository's root and with a connection, or these tests fail:

```bash
repo="$PWD"
versions="$(mktemp)"
uv export --quiet --locked --no-default-groups --no-emit-project --no-hashes --output-file "$versions"
(cd "$(mktemp -d)" && uv init --bare --name cache --python 3.13 && uv add --no-workspace --constraints "$versions" "$repo")
```

To see an app, run `uv run dreamland run examples/todo.py`. It opens at `http://localhost:8051` and runs until you press Control+C.

## Checks and Tests

```bash
uv run ruff format
uv run ruff check
uv run mypy .
uv run pytest -n 4 --no-cov -k "not webkit and not firefox"
```

The two `ruff` commands can rewrite your files. The last command is the quick test run, which leaves out WebKit and Firefox. Add `-m "not mac"` to it unless you have a Mac with Xcode and [XcodeGen](https://github.com/yonaskolb/XcodeGen).

Before you open a pull request, run all tests with the command for your computer. On a Mac with Xcode and XcodeGen, this command also fails if the coverage is below 100%:

```bash
uv run pytest -n 4
```

On any other computer, leave out the four tests that need such a Mac, and turn off the coverage, which cannot reach 100% without them. CI does the same:

```bash
uv run pytest -n 4 --no-cov -m "not mac"
```

Do not start two test runs in the same folder at once, because they delete each other's coverage file. `DESIGN.md`, under "Running the tests" and "Gotchas", explains failures on a busy computer.

On a Mac with Xcode, XcodeGen and an iPhone 17 simulator, this command tests the to-do app in the simulator. It takes about 5 minutes. Delete the result folder before you run it again:

```bash
uv run python tools/simulator/test.py "iPhone 17" /tmp/todo.xcresult
```

## Build

`dreamland.js` and `dreamland.css` in `src/dreamland/web/` are built from `web/src/` and are committed. After a change in `web/src/`, build them again and commit them with your change. CI fails if they differ from what the build makes.

```bash
npm --prefix web ci --ignore-scripts
npm --prefix web run build
npm --prefix web run check
```

The first command downloads the TypeScript tools that `web/package-lock.json` names. Run it again only when that file changes.

A part is a building block of a page, such as a `Button` or a `Table`. After you change what a part does or how it looks, or its docstring, make `docs/parts.md` and its pictures again:

```bash
PYTHONPATH=tests:examples uv run python -c "from pathlib import Path; import parts_page; parts_page.write(Path('docs'))"
uv run python tools/compress_images.py docs examples
```

On Linux the pictures come out with other fonts. There, commit only `docs/parts.md`, undo the changes to the pictures, and say in the pull request that the pictures have to be made on a Mac.

These commands build the docs site and the package. The first one downloads Sphinx the first time:

```bash
uv run --locked --group docs sphinx-build -W --keep-going -b html docs docs/_build/html
uv build
```
