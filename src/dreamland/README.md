# The Python package

An app is a Python class whose method `page()` returns a description of what is on the screen. This package shows that page in the browser, and it can install the app on the Mac or the iPhone. `CODEMAP.md`, in the root of the repo, lists the package's modules.

The package assumes that one Python file holds the app, and that the app's pictures and other files are in a folder next to it with the same name: those of `todo.py` are in `todo/`. It also assumes that `dreamland.js` and `dreamland.css`, in the folder `web/` here, are up to date. After a change in the folder `web/src/` in the root of the repo, run `npm --prefix web run build` there to make them again.

The package must never depend on:

- any Python package except pydantic and the standard library
- one particular app, or anything in `examples/`, `tests/` or `tools/`

The modules `app`, `formats`, `model`, `parts`, `session` and `shapes` must also never import the other modules of this package. They can run inside the browser, with Pyodide (Python for the browser), which cannot reach the computer's files and programs.
