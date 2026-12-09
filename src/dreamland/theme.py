"""The colours, font and sizes of the built-in looks."""

from dreamland.model import Model


class Theme(Model):
    """What a look is made of. Its defaults are the dark look."""

    # The page fades from the first colour to the last.
    page_light: str = "#2a2d35"
    page: str = "#21242b"
    page_dark: str = "#191b21"
    # The light from the top left, and the shadow that it leaves.
    light: str = "#e8ecff"
    shadow: str = "#04050c"
    text: str = "#ffffff"
    muted: str = "#b3b7c6"
    line: str = "#8a8fa2"
    button_light: str = "#313540"
    button: str = "#282b34"
    main_light: str = "#964fc6"
    main: str = "#75399c"
    accent_bright: str = "#c477f8"
    accent: str = "#8342ae"
    # The other colours that a card can have. The accent above is the purple.
    blue_bright: str = "#709bff"
    blue: str = "#305bc0"
    emerald_bright: str = "#70ffdb"
    emerald: str = "#1a6855"
    gold_bright: str = "#ffcf70"
    gold: str = "#866013"
    ruby_bright: str = "#ff70a5"
    ruby: str = "#a52957"
    error: str = "#ffa9b4"
    error_fill: str = "#3b353c"
    good: str = "#6fdfa8"
    warning: str = "#ffc766"
    # web/ has the first font. The others are for a frame, which cannot use it.
    font: str = "'Atkinson Hyperlegible Next', Verdana, sans-serif"
    badge_font: str = "Monaco, ui-monospace, monospace"
    card_corner: str = "9px"
    corner: str = "4px"
    padding: str = "20px"
    gap: str = "12px"

    def css(self, root: str = ":root") -> str:
        """Write the theme as CSS.

        Parameters
        ----------
        root : str
            The CSS selector of the pages that have the theme.

        Returns
        -------
        str
            A rule that sets one variable for each value.
        """
        values = "".join(
            f"--{name.replace('_', '-')}:{value};" for name, value in self
        )
        return f"{root}{{{values}}}"

    def colours(self) -> str:
        """Write the colours as CSS for a project that does not use dreamland.

        Returns
        -------
        str
            A rule with one line for each colour, under the name that it has
            in a frame.
        """
        lines = "".join(
            f"    --dreamland-{name.replace('_', '-')}: {value};\n"
            for name, value in self
            if value.startswith("#")
        )
        return f":root {{\n{lines}}}\n"


class Silver(Theme):
    """The light look in cool grey."""

    page_light: str = "#f4f6fb"
    page: str = "#e8ebf3"
    page_dark: str = "#dce0ea"
    # Dark, because on a light page only dark tints and edges show.
    light: str = "#1b2340"
    shadow: str = "#4c5985"
    text: str = "#171b2a"
    muted: str = "#4c5266"
    line: str = "#747b93"
    button_light: str = "#f7f8fc"
    button: str = "#e4e8f1"
    main_light: str = "#9750cb"
    main: str = "#7a3aa8"
    accent_bright: str = "#7429ab"
    accent: str = "#8b44c2"
    blue_bright: str = "#1f49a8"
    blue: str = "#3a69d6"
    emerald_bright: str = "#065a46"
    emerald: str = "#178068"
    gold_bright: str = "#6f4800"
    gold: str = "#96670a"
    ruby_bright: str = "#981949"
    ruby: str = "#c73a71"
    error: str = "#9c1a31"
    error_fill: str = "#fbe4e7"
    good: str = "#075c36"
    warning: str = "#704400"


class Ivory(Silver):
    """The light look in warm cream."""

    page_light: str = "#fbf7f0"
    page: str = "#f3ede3"
    page_dark: str = "#e9e0d2"
    light: str = "#33261a"
    shadow: str = "#7b6344"
    text: str = "#221a12"
    muted: str = "#5a4f42"
    line: str = "#8c7d69"
    button_light: str = "#fdfaf4"
    button: str = "#efe7da"
