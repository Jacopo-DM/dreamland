"""What the user types into or chooses from."""

from collections.abc import Callable, Iterable, Mapping
from datetime import date
from functools import partial
from math import isfinite
from typing import Literal

from pydantic import SerializationInfo, SerializeAsAny, field_serializer

from dreamland.parts.base import (
    Call,
    Drawing,
    Key,
    OnDate,
    OnNumber,
    OnPress,
    OnText,
    Part,
)


class TextBox(Part):
    """A box to type in.

    *   Without `text`, it is for something new: the box is empty again after
        the text went to `on_enter`.
    *   With `text`, it is for something that the app already has. The box shows
        `text`, and keeps what the user types over it until the app has it.
    *   `on_enter` gets the text when the user presses Enter or the button, or,
        in a box without a button, when the user leaves the box.
    *   `on_type` gets it at each key, as for a search.
    *   `hint` is what the empty box shows, if not its label.
    *   `key` is the key that puts the cursor in the box, as in `Page`. Escape
        then leaves the box.
    *   One of kind "password" hides the text, and one of kind "lines" has
        several lines, where Enter starts a new line.
    """

    part: Literal["text_box"] = "text_box"
    label: str
    hint: str | None
    text: str | None
    button: str | None
    on_enter: OnText | None
    on_type: OnText | None
    key: Key | None
    kind: Literal["normal", "password", "lines"]

    def __init__(  # ruff: ignore[too-many-parameters]  # all but one have names
        self,
        label: str,
        *,
        hint: str | None = None,
        text: str | None = None,
        button: str | None = None,
        on_enter: Callable[[str], None] | None = None,
        on_type: Callable[[str], None] | None = None,
        key: str | None = None,
        kind: Literal["normal", "password", "lines"] = "normal",
    ) -> None:
        if on_enter is None and (on_type is None or button is not None):
            message = f"The text box {label!r} needs an on_enter"
            raise ValueError(message)
        super().__init__(
            label=label,
            hint=hint,
            text=text,
            button=button,
            on_enter=on_enter,
            on_type=on_type,
            key=key,
            kind=kind,
        )


class Checkbox(Part):
    """A text that can be ticked, with a smaller note below it.

    `on_change` gets True when the user ticks it, and False when they untick
    it. One of kind "task" is struck through when it is ticked. One of kind
    "switch" looks like a switch that is on or off.
    """

    part: Literal["checkbox"] = "checkbox"
    text: str
    note: str
    checked: bool
    on_press: OnPress
    kind: Literal["task", "choice", "switch"]

    def __init__(
        self,
        text: str,
        *,
        checked: bool,
        on_change: Callable[[bool], None],
        note: str = "",
        kind: Literal["task", "choice", "switch"] = "task",
    ) -> None:
        super().__init__(
            text=text,
            note=note,
            checked=checked,
            # The page shows `checked` until the app changes it, so a press
            # always asks for the opposite.
            on_press=partial(on_change, not checked),
            kind=kind,
        )


def _options(
    name: str, options: Iterable[str] | Mapping[str, str], chosen: str
) -> tuple[tuple[str, str], ...]:
    if not isinstance(options, Mapping):
        options = {option: option for option in options}
    if chosen not in options:
        message = f"{name} has no option {chosen!r}"
        raise ValueError(message)
    return tuple(options.items())


class Dropdown(Part):
    """A choice of one of several options.

    `options` are texts, or a dict from each option to the text that the user
    sees. `on_choose` gets the option.
    """

    part: Literal["dropdown"] = "dropdown"
    label: str
    options: tuple[tuple[str, str], ...]
    chosen: str
    on_choose: OnText

    def __init__(
        self,
        label: str,
        options: Iterable[str] | Mapping[str, str],
        *,
        chosen: str,
        on_choose: Callable[[str], None],
    ) -> None:
        super().__init__(
            label=label,
            options=_options(f"The dropdown {label!r}", options, chosen),
            chosen=chosen,
            on_choose=on_choose,
        )


class Choice(Part):
    """A choice of one of a few options, all of which the user sees.

    *   `options` and `on_choose` are as in `Dropdown`. Without `on_choose`,
        each option is the name of one of the app's `pages`, which opens when
        the user chooses it.
    *   One of kind "list" has the options below each other, one of kind
        "buttons" in a box, and one of kind "tabs" above a line. One of kind
        "boxes" has each option in a box of its own, all of one width, in as
        many rows as it needs. In no section, it stands on the page without a
        card.
    *   `counts` has the number that stands next to an option, such as how many
        messages wait there.
    """

    part: Literal["choice"] = "choice"
    label: str
    options: tuple[tuple[str, str], ...]
    chosen: str
    on_choose: OnText | None
    kind: Literal["list", "buttons", "tabs", "boxes"]
    counts: Mapping[str, int]

    def __init__(  # ruff: ignore[too-many-parameters]  # most have names
        self,
        label: str,
        options: Iterable[str] | Mapping[str, str],
        *,
        chosen: str,
        on_choose: Callable[[str], None] | None = None,
        kind: Literal["list", "buttons", "tabs", "boxes"] = "list",
        counts: Mapping[str, int] | None = None,
    ) -> None:
        shown = _options(f"The choice {label!r}", options, chosen)
        counts = dict(counts or {})
        if not counts.keys() <= dict(shown).keys():
            message = f"The choice {label!r} counts an option that it lacks"
            raise ValueError(message)
        super().__init__(
            label=label,
            options=shown,
            chosen=chosen,
            on_choose=on_choose,
            kind=kind,
            counts=counts,
        )


class Slider(Part):
    """A number between `low` and `high` that the user drags.

    `on_change` gets the number when the user lets go.
    """

    part: Literal["slider"] = "slider"
    label: str
    value: float
    low: float
    high: float
    step: float
    on_change: OnNumber

    def __init__(  # ruff: ignore[too-many-parameters]  # most have names
        self,
        label: str,
        value: float,
        *,
        low: float = 0,
        high: float = 100,
        step: float = 1,
        on_change: Callable[[float], None],
    ) -> None:
        if not (low <= value <= high and step > 0):
            message = f"The slider {label!r} cannot show {value}"
            raise ValueError(message)
        super().__init__(
            label=label,
            value=value,
            low=low,
            high=high,
            step=step,
            on_change=on_change,
        )


class NumberBox(Part):
    """A number between `low` and `high` that the user types.

    *   The two arrows in the box, and the up and down keys, go to the next
        `step`, and go on while the user holds them.
    *   `on_change` gets the number when the user presses Enter or leaves the
        box, and shortly after the last press of an arrow.
    *   A number beyond a limit becomes that limit, and one between two steps
        the nearest step, counted from `low`. An empty box goes back to
        `value`.
    """

    part: Literal["number_box"] = "number_box"
    label: str
    value: float
    low: float
    high: float
    step: float
    on_change: Callable[[float], None]

    def __init__(  # ruff: ignore[too-many-parameters]  # most have names
        self,
        label: str,
        value: float,
        *,
        low: float = 0,
        high: float = 100,
        step: float = 1,
        on_change: Callable[[float], None],
    ) -> None:
        # JSON has no infinity.
        if not (low <= value <= high and step > 0 and isfinite(high - low)):
            message = f"The number box {label!r} cannot show {value}"
            raise ValueError(message)
        super().__init__(
            label=label,
            value=value,
            low=low,
            high=high,
            step=step,
            on_change=on_change,
        )

    # Not a function around `on_change`, as an error of the app goes only when
    # the same function of the app runs again.
    @field_serializer("on_change")
    def _number_change(
        self,
        function: Callable[[float], None],
        info: SerializationInfo[Drawing],
    ) -> int:
        def take(text: str, _: bytes) -> None:
            number = float(text)
            # False for nan too.
            if not self.low <= number <= self.high:
                message = f"The number box {self.label!r} cannot take {text}"
                raise ValueError(message)
            function(number)

        return info.context.number(Call(function, take))


class DateBox(Part):
    """A box for one date, which the user types or picks in a calendar.

    *   `value` is the date in the box, or None for an empty box.
    *   `earliest` and `latest` are the first and the last day that the user
        can choose. Without them, any day from the year 1000 to 9999 is fine.
    *   `on_change` gets a `datetime.date` as soon as the user picks one in the
        calendar. It gets a typed one when the user presses Enter or leaves
        the box.
    *   A day outside these limits, or a date that is incomplete or does not
        exist, never reaches the app. It stays in the box, with a message that
        says what is wrong, until the user corrects it or presses Dismiss.
    *   When the user clears the box, it shows `value` again. In Firefox, an
        incomplete date also counts as an empty box, so there is no message.
    *   A `value` outside the limits is an error. So if the first day of a trip
        is the `earliest` of its last day, the app also moves the last day when
        the user moves the first one past it.
    """

    part: Literal["date_box"] = "date_box"
    label: str
    value: date | None
    earliest: date | None
    latest: date | None
    on_change: OnDate

    def __init__(
        self,
        label: str,
        value: date | None,
        *,
        earliest: date | None = None,
        latest: date | None = None,
        on_change: Callable[[date], None],
    ) -> None:
        first = date.min if earliest is None else earliest
        last = date.max if latest is None else latest

        def is_allowed(day: date) -> bool:
            return first <= day <= last

        if first > last or not (value is None or is_allowed(value)):
            message = f"The date box {label!r} cannot show {value}"
            raise ValueError(message)

        def check(day: date) -> None:
            if not is_allowed(day):
                message = f"The date box {label!r} cannot take {day}"
                raise ValueError(message)
            on_change(day)

        super().__init__(
            label=label,
            value=value,
            earliest=earliest,
            latest=latest,
            on_change=check,
        )


class Field(Part):
    """A part of a form, with its title above it, and what is wrong below it."""

    part: Literal["field"] = "field"
    title: str
    inside: SerializeAsAny[Part]
    error: str

    def __init__(self, title: str, inside: Part, *, error: str = "") -> None:
        super().__init__(title=title, inside=inside, error=error)
