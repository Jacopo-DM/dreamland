# Documentation

Build apps with one look for the Mac, the iPhone and the web, in Python.

## Quick start

```console
$ uv add dreamland
```

An app is one Python file with one class that inherits from `App`. This
to-do app is `examples/todo.py`:

```{literalinclude} ../examples/todo.py
:language: python
```

Save it as `todo.py` in your own project and run it:

```console
$ uv run dreamland run todo.py
```

```{toctree}
:maxdepth: 2
:caption: Contents

parts
reference
```
