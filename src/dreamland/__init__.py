"""Build apps with one look for the Mac, the iPhone and the web."""

from importlib import import_module
from typing import TYPE_CHECKING

from dreamland.app import App, LocalApp, Record, UserError
from dreamland.formats import clock, duration, plural
from dreamland.parts import (
    AreaChart,
    BarChart,
    Branch,
    Bullets,
    Button,
    Checkbox,
    Choice,
    Code,
    CopyButton,
    CropBox,
    DateBox,
    Dropdown,
    Empty,
    Field,
    Fold,
    Frame,
    Grid,
    Heading,
    Icon,
    LineChart,
    Link,
    LinkGroup,
    List,
    Loading,
    Menu,
    Number,
    NumberBox,
    OpenButton,
    OpenPictureButton,
    Outline,
    Page,
    PaintBox,
    Panel,
    PanelKind,
    Part,
    Pdf,
    Picture,
    Plot,
    PlotLine,
    Post,
    ProgressBar,
    ProgressRing,
    Question,
    Row,
    SaveButton,
    Search,
    Section,
    Sidebar,
    Slider,
    Status,
    StatusKind,
    Table,
    Text,
    TextBox,
    TextKind,
    Tree,
    Twig,
    copyable,
    quiet,
)

if TYPE_CHECKING:
    from dreamland.server import PortError as PortError
    from dreamland.start import serve as serve
else:

    def __getattr__(name: str) -> object:
        """Load what starts an app only when it is used, so never inside a page.

        Parameters
        ----------
        name : str
            What to load.

        Returns
        -------
        object
            What has this name.

        Raises
        ------
        AttributeError
            If nothing has it.
        """
        if name == "serve":
            return import_module("dreamland.start").serve
        if name == "PortError":
            return import_module("dreamland.server").PortError
        message = f"module {__name__!r} has no attribute {name!r}"
        raise AttributeError(message)


# Not `PortError` and `serve`, because `from dreamland import *` must also work
# inside a page, which cannot start a server.
__all__ = [
    "App",
    "AreaChart",
    "BarChart",
    "Branch",
    "Bullets",
    "Button",
    "Checkbox",
    "Choice",
    "Code",
    "CopyButton",
    "CropBox",
    "DateBox",
    "Dropdown",
    "Empty",
    "Field",
    "Fold",
    "Frame",
    "Grid",
    "Heading",
    "Icon",
    "LineChart",
    "Link",
    "LinkGroup",
    "List",
    "Loading",
    "LocalApp",
    "Menu",
    "Number",
    "NumberBox",
    "OpenButton",
    "OpenPictureButton",
    "Outline",
    "Page",
    "PaintBox",
    "Panel",
    "PanelKind",
    "Part",
    "Pdf",
    "Picture",
    "Plot",
    "PlotLine",
    "Post",
    "ProgressBar",
    "ProgressRing",
    "Question",
    "Record",
    "Row",
    "SaveButton",
    "Search",
    "Section",
    "Sidebar",
    "Slider",
    "Status",
    "StatusKind",
    "Table",
    "Text",
    "TextBox",
    "TextKind",
    "Tree",
    "Twig",
    "UserError",
    "clock",
    "copyable",
    "duration",
    "plural",
    "quiet",
]
