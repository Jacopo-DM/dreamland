"""Sphinx configuration.

Name and version are read from ``pyproject.toml``, so nothing here changes
from one library to the next. Build with ``uv-docs build``; preview with
``uv-docs``.
"""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class _Project(BaseModel):
    """The ``[project]`` fields this file needs."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    name: str
    version: str


class _Pyproject(BaseModel):
    """The part of ``pyproject.toml`` this file reads."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    project: _Project


_PYPROJECT = Path(__file__).resolve().parent.parent / "pyproject.toml"
_META = _Pyproject.model_validate(tomllib.loads(_PYPROJECT.read_text("utf-8")))

project = _META.project.name
release = _META.project.version
author = "jmdm"
project_copyright = f"{project} authors"

extensions = [
    "myst_parser",
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.napoleon",
    "sphinx.ext.intersphinx",
    "sphinx.ext.viewcode",
]

source_suffix = {".md": "markdown", ".rst": "restructuredtext"}
exclude_patterns = ["_build"]
# Module pages document every member: the default autosummary template
# lists names with their first docstring line only.
templates_path = ["_templates"]
html_theme = "furo"

# Markdown sources (MyST). Docstrings stay numpy style, as in core.md.
# html_image copies the pictures of <img> tags, which GitHub also shows.
myst_enable_extensions = ["colon_fence", "deflist", "html_image"]
# Headings get the anchors that GitHub gives them, so a link such as
# [Page](#page) works on both and is not read as a cross-reference.
myst_heading_anchors = 3
napoleon_google_docstring = False
napoleon_numpy_docstring = True
# An "Attributes" section becomes field notes, not attribute entries, so
# the module pages' members do not describe each attribute twice.
napoleon_use_ivar = True

autosummary_generate = True
autodoc_typehints = "description"
autodoc_member_order = "bysource"
intersphinx_mapping = {"python": ("https://docs.python.org/3.13", None)}
