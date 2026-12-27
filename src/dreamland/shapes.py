"""How large a picture is, read from the first bytes of its file.

The page keeps a place of that size until the picture arrives, so that what is
below does not jump. Nothing here raises an error for a damaged file: its size
is unknown, and the page then keeps no place.
"""

from typing import BinaryIO

type Size = tuple[int, int]

# What each kind of file starts with.
_PNG = b"\x89PNG\r\n\x1a\n"
_GIF = (b"GIF87a", b"GIF89a")
_JPEG = b"\xff\xd8"
# Enough for the size in all of them but a JPEG.
_HEAD = 30
# The blocks of a JPEG that hold its size.
_FRAMES = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
# How many bytes it takes there.
_SIDES = 4
_NOTES = 0xE1
_EXIF = b"Exif\0\0"
# A camera writes about ten blocks before the size. A damaged file could hold
# millions, and the page would wait for all of them.
_MOST_BLOCKS = 200
# The note that says how the camera was held, and its values for a picture that
# lies on its side.
_TURN = 0x0112
_ON_ITS_SIDE = range(5, 9)


def read_size(file: BinaryIO) -> Size | None:
    """Read the size at which a browser shows a picture.

    Parameters
    ----------
    file : BinaryIO
        The file, a PNG, JPEG, GIF or WebP picture, at its start.

    Returns
    -------
    Size | None
        The width and the height in pixels, or None if the file does not say.
    """
    head = file.read(_HEAD)
    size: Size | None = None
    if head.startswith(_JPEG):
        file.seek(len(_JPEG))
        size = _of_jpeg(file)
    elif len(head) == _HEAD:
        if head.startswith(_PNG):
            size = _big(head[16:20]), _big(head[20:24])
        elif head.startswith(_GIF):
            size = _little(head[6:8]), _little(head[8:10])
        elif head.startswith(b"RIFF") and head[8:12] == b"WEBP":
            size = _of_webp(head)
    return size if size is not None and min(size) > 0 else None


def _big(content: bytes) -> int:
    return int.from_bytes(content, "big")


def _little(content: bytes) -> int:
    return int.from_bytes(content, "little")


def _of_webp(head: bytes) -> Size | None:
    match head[12:16]:
        case b"VP8X":
            return _little(head[24:27]) + 1, _little(head[27:30]) + 1
        case b"VP8L":
            # 14 bits for each.
            both = _little(head[21:25])
            return (both & 0x3FFF) + 1, (both >> 14 & 0x3FFF) + 1
        case b"VP8 ":
            # The two bits above say how much to enlarge it, which no browser
            # does.
            return _little(head[26:28]) & 0x3FFF, _little(head[28:30]) & 0x3FFF
        case _:
            return None


def _of_jpeg(file: BinaryIO) -> Size | None:
    turned: bool | None = None
    for _ in range(_MOST_BLOCKS):
        mark, kind = file.read(1), _big(file.read(1))
        # With its own two bytes. A file that has ended gives 0.
        length = _big(file.read(2)) - 2
        if mark != b"\xff" or length < 0:
            return None
        if kind in _FRAMES:
            # After the number of bits of a colour.
            file.seek(1, 1)
            sides = file.read(_SIDES)
            if len(sides) < _SIDES:
                return None
            high, wide = _big(sides[:2]), _big(sides[2:])
            return (high, wide) if turned else (wide, high)
        if kind == _NOTES:
            notes = file.read(length)
            # Only the first ones count.
            if turned is None and notes.startswith(_EXIF):
                turned = _is_turned(notes[len(_EXIF) :])
        else:
            file.seek(length, 1)
    return None


def _is_turned(tiff: bytes) -> bool:
    read = _little if tiff.startswith(b"II") else _big
    first = read(tiff[4:8])
    count = read(tiff[first : first + 2])
    # A damaged file may count more notes than it has.
    end = min(first + 2 + 12 * count, len(tiff))
    for place in range(first + 2, end, 12):
        entry = tiff[place : place + 12]
        if read(entry[:2]) == _TURN:
            return read(entry[8:10]) in _ON_ITS_SIDE
    return False
