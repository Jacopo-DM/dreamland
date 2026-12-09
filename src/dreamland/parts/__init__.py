"""The parts that a page is made of.

A part becomes JSON for the web page. A function cannot, so its place is taken
by its number in a list of calls, which is the context of the serialization.
"""

from dreamland.parts.base import Calls, Part, Row
from dreamland.parts.buttons import (
    Button,
    CopyButton,
    Icon,
    Link,
    Menu,
    OpenButton,
    SaveButton,
)
from dreamland.parts.charts import (
    AreaChart,
    BarChart,
    LineChart,
    ProgressBar,
    ProgressRing,
)
from dreamland.parts.frame import Frame, Picture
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
    "Calls",
    "Checkbox",
    "Choice",
    "Code",
    "CopyButton",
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
    "OpenButton",
    "Outline",
    "Page",
    "Panel",
    "PanelKind",
    "Part",
    "Picture",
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
