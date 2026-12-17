"""A greenhouse, made up, laid out on the page's 12 columns.

Run it with: uv run dreamland run examples/grid.py.

The cards take the first 8 columns and the side panel the last 4. On a
window at least 1150 pixels wide, the two cards in the middle row end level,
and the last card stretches down to the side panel's bottom. At the default
page width, two numbers share a row and the third gets one of its own. At a
page width of 200%, set in the Light or dark menu, the three share one row.
"""

from typing import override

from dreamland import LocalApp, Number, Page, Section, Text

# Enough plants that the side panel is taller than the cards.
PLANTS = (
    "Tomatoes, 12 plants",
    "Basil, 8 pots",
    "Peppers, 6 plants",
    "Lettuce, 2 rows",
    "Strawberries, 10 plants",
    "Mint, 3 pots",
    "Cucumbers, 4 plants",
    "Chives, 2 pots",
    "Parsley, 4 pots",
    "Beans, 2 rows",
    "Thyme, 2 pots",
    "Courgettes, 3 plants",
    "Radishes, 1 row",
    "Rosemary, 1 pot",
    "Chillies, 5 plants",
    "Spinach, 1 row",
    "Oregano, 2 pots",
    "Aubergines, 2 plants",
)


class Greenhouse(LocalApp):
    @override
    def page(self) -> Page:
        return Page(
            "Greenhouse",
            (
                Number("Air", "24 °C"),
                Number("Soil", "61 %"),
                Number("Light", "8 h"),
            ),
            (
                Section("Today", Text("Water the tomatoes.")),
                Section(
                    "This Week",
                    Text("Tie up the tomatoes as they grow."),
                    Text("Cut the basil before it flowers."),
                    Text("Pick the strawberries that are red."),
                ),
            ),
            Section("Notes", Text("The east window sticks.")),
            side=Section("Plants", *map(Text, PLANTS)),
        )
