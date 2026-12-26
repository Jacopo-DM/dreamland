"""The parts that a page is made of.

A part becomes JSON for the web page. A function cannot, so its place is taken
by its number in a list of calls. Bytes, such as those of a picture, are left
out too, and a key stands in their place. A `Drawing` keeps both, as the context
of the serialization.
"""

from dreamland.parts.base import Call, Drawing, Part, Row
from dreamland.parts.buttons import (
    Button,
    CopyButton,
    Icon,
    Link,
    Menu,
    OpenButton,
    OpenPictureButton,
    SaveButton,
)
from dreamland.parts.charts import (
    AreaChart,
    BarChart,
    LineChart,
    Plot,
    PlotLine,
    ProgressBar,
    ProgressRing,
)
from dreamland.parts.frame import CropBox, Frame, PaintBox, Picture
from dreamland.parts.holders import (
    Empty,
    Fold,
    Grid,
    List,
    Number,
    Panel,
    PanelKind,
    Post,
    Section,
    Table,
    copyable,
)
from dreamland.parts.inputs import (
    Checkbox,
    Choice,
    Dropdown,
    Field,
    NumberBox,
    Slider,
    TextBox,
)
from dreamland.parts.page import (
    LinkGroup,
    Message,
    Page,
    Question,
    Search,
    Sidebar,
)
from dreamland.parts.texts import (
    Bullets,
    Code,
    Heading,
    Loading,
    Status,
    StatusKind,
    Text,
    TextKind,
    quiet,
)
from dreamland.parts.trees import Branch, Outline, Tree, Twig

__all__ = [
    "AreaChart",
    "BarChart",
    "Branch",
    "Bullets",
    "Button",
    "Call",
    "Checkbox",
    "Choice",
    "Code",
    "CopyButton",
    "CropBox",
    "Drawing",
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
    "Menu",
    "Message",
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
    "Picture",
    "Plot",
    "PlotLine",
    "Post",
    "ProgressBar",
    "ProgressRing",
    "Question",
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
    "copyable",
    "quiet",
]
