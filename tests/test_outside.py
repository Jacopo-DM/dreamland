"""Tests of reading what other programs wrote."""

import json
import plistlib
from collections.abc import Callable
from contextlib import suppress

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from dreamland import outside

INFO = {"CFBundleIdentifier": "mine", "CFBundleName": "My app"}
TEAMS = {
    "IDEProvisioningTeamByIdentifier": {
        "me": [
            {"teamID": "PAID", "isFreeProvisioningTeam": False},
            {"teamID": "FREE", "isFreeProvisioningTeam": True},
        ]
    }
}
LOCK = b"""
version = 1

[[package]]
name = "folder"
source = { directory = "../folder" }

[[package]]
name = "project"
source = { editable = "." }

[[package]]
name = "other"
source = { registry = "https://pypi.org/simple" }
"""


def device(udid: str, kind: str, reality: str, tunnel: str) -> object:
    return {
        "connectionProperties": {"tunnelState": tunnel},
        "hardwareProperties": {
            "udid": udid,
            "deviceType": kind,
            "reality": reality,
        },
    }


DEVICES = [
    device("here", "iPhone", "physical", "connected"),
    device("away", "iPhone", "physical", "unavailable"),
    device("pretend", "iPhone", "virtual", "connected"),
    device("tablet", "iPad", "physical", "connected"),
]
XML = plistlib.dumps(INFO)
BINARY = plistlib.dumps(INFO, fmt=plistlib.FMT_BINARY)


def nest(depth: int) -> bytes:
    # plistlib itself cannot write lists that are this deep in each other.
    numbers = [number.to_bytes(2) for number in range(1, depth + 1)]
    lists = [b"\xa1" + number for number in numbers]
    places = [(8 + 3 * each).to_bytes(2) for each in range(depth + 1)]
    content = b"".join((b"bplist00", *lists, b"\x10\x01"))
    sizes = bytes(6) + b"\x02\x02"
    counts = (depth + 1, 0, len(content))
    end = b"".join(each.to_bytes(8) for each in counts)
    return b"".join((content, *places, sizes, end))


# What reads a file, a file, and what it holds.
CASES: list[tuple[Callable[[bytes], object], bytes, object]] = [
    (outside.identifier, XML, "mine"),
    (outside.identifier, BINARY, "mine"),
    (outside.packages, LOCK, ("folder", "project")),
    (outside.paid_teams, plistlib.dumps(TEAMS), {"PAID"}),
    (outside.paid_teams, plistlib.dumps({}), set()),
    (
        outside.iphones,
        json.dumps({"result": {"devices": DEVICES}}).encode(),
        ("here",),
    ),
]
NAMES = ["info", "binary info", "lock", "teams", "no teams", "devices"]


@pytest.mark.parametrize(("read", "file", "expected"), CASES, ids=NAMES)
def test_read(
    read: Callable[[bytes], object], file: bytes, expected: object
) -> None:
    """Each function finds what it looks for."""
    assert read(file) == expected


@pytest.mark.parametrize(
    ("read", "file"), [case[:2] for case in CASES], ids=NAMES
)
@given(
    start=st.integers(0, 1000),
    length=st.integers(0, 1000),
    new=st.binary(max_size=10),
)
@example(start=0, length=0, new=b"")
@example(start=0, length=1000, new=b"")
def test_boundary(
    read: Callable[[bytes], object],
    file: bytes,
    start: int,
    length: int,
    new: bytes,
) -> None:
    """Any file can be read or gives a ValueError, nothing else."""
    damaged = file[:start] + new + file[start + length :]
    with suppress(ValueError):
        read(damaged)


@given(st.binary())
def test_any_bytes(file: bytes) -> None:
    """The same goes for bytes that were never a good file."""
    for read, _, _ in CASES:
        with suppress(ValueError):
            read(file)


@pytest.mark.parametrize(
    "file",
    [
        XML + b"more",
        XML[:-10],
        XML.replace(b"UTF-8", b"UTF-9"),
        XML.replace(b"string>", b"date>"),
        b"<plist><key>a</key></plist>",
        BINARY[:-10],
        nest(10_000),
        b"",
    ],
    ids=[
        "more",
        "cut",
        "encoding",
        "date",
        "key",
        "cut binary",
        "deep",
        "empty",
    ],
)
def test_damaged(file: bytes) -> None:
    """Each way in which plistlib fails becomes a ValueError."""
    with pytest.raises(ValueError, match=r"."):
        outside.identifier(file)
