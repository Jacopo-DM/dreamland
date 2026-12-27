"""Tests of reading a picture's size, against what Pillow reads."""

from io import BytesIO
from pathlib import Path
from time import process_time as time

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from PIL import Image, ImageOps

from dreamland import Picture
from dreamland.parts import Drawing
from dreamland.shapes import read_size

SIZE = (300, 170)
ORIENTATION = 0x0112
# Pillow's options for each kind of file, and for the kinds of WebP.
KINDS: dict[str, tuple[str, str, dict[str, object]]] = {
    "png": ("PNG", "RGB", {}),
    "gif": ("GIF", "P", {}),
    "jpeg": ("JPEG", "RGB", {}),
    "progressive jpeg": ("JPEG", "RGB", {"progressive": True}),
    "webp": ("WEBP", "RGB", {}),
    "webp without loss": ("WEBP", "RGB", {"lossless": True}),
    "webp with more": ("WEBP", "RGB", {"exif": b"Exif\0\0MM\0*\0\0\0\x08\0\0"}),
}


def save(kind: str, size: tuple[int, int] = SIZE) -> bytes:
    name, mode, options = KINDS[kind]
    file = BytesIO()
    Image.new(mode, size).save(file, name, **options)
    return file.getvalue()


@pytest.mark.parametrize("kind", KINDS)
@given(size=st.tuples(st.integers(1, 400), st.integers(1, 400)))
def test_size(kind: str, size: tuple[int, int]) -> None:
    """The size is the one that Pillow gave the picture."""
    assert read_size(BytesIO(save(kind, size))) == size


@pytest.mark.parametrize("order", ["<", ">"])
@pytest.mark.parametrize("turn", range(1, 9))
def test_turned_photo(turn: int, order: str) -> None:
    """A photo that lies on its side has the size at which it is shown."""
    exif = Image.Exif()
    exif.endian = order
    # Another note, before that one and after it.
    exif[0x010E], exif[0x0131] = "Cats", "Camera"
    exif[ORIENTATION] = turn
    file = BytesIO()
    Image.new("RGB", SIZE).save(file, "JPEG", exif=exif)
    file.seek(0)
    shown = ImageOps.exif_transpose(Image.open(file)).size
    file.seek(0)
    assert read_size(file) == shown


def test_photo_without_turn() -> None:
    """Notes that do not say how the photo lies change nothing."""
    exif = Image.Exif()
    exif[0x010E] = "Cats"
    file = BytesIO()
    Image.new("RGB", SIZE).save(file, "JPEG", exif=exif, xmp=b"<x/>")
    file.seek(0)
    assert read_size(file) == SIZE


@pytest.mark.parametrize("kind", KINDS)
def test_cut_off(kind: str) -> None:
    """A file that ends too early has no size, or the right one."""
    whole = save(kind)
    for end in range(len(whole)):
        assert read_size(BytesIO(whole[:end])) in {None, SIZE}


@given(
    start=st.sampled_from([
        b"",
        b"\x89PNG\r\n\x1a\n",
        b"GIF89a",
        b"\xff\xd8",
        b"\xff\xd8\xff\xe1\xff\xffExif\0\0II*\0",
        b"\xff\xd8\xff\xe1\xff\xffExif\0\0MM\0*",
        b"RIFF\0\0\0\0WEBP",
        b"RIFF\0\0\0\0WEBPVP8X",
    ]),
    rest=st.binary(max_size=200),
)
@example(start=b"", rest=bytes(40))
# A WebP of a kind that does not exist.
@example(start=b"RIFF\0\0\0\0WEBP", rest=b"VP8?" + bytes(20))
def test_damaged(start: bytes, rest: bytes) -> None:
    """No file raises an error, and no size has a side of 0."""
    size = read_size(BytesIO(start + rest))
    assert size is None or min(size) > 0


def test_endless_photo() -> None:
    """A file with very many blocks before its size does not hold up a page."""
    photo = save("jpeg")
    blocks = b"\xff\xfe\0\x02" * 10_000
    file = BytesIO(photo[:2] + blocks + photo[2:])
    assert read_size(file) is None
    assert file.tell() < len(blocks)


def test_many_turns() -> None:
    """Only the first notes of a photo count, up to their end."""
    # They say that there are 65535 of them, but hold none.
    notes = b"\xff\xe1\0\x12Exif\0\0MM\0*\0\0\0\x08\xff\xff"
    exif = Image.Exif()
    exif[ORIENTATION] = 6
    file = BytesIO()
    Image.new("RGB", SIZE).save(file, "JPEG", exif=exif)
    turned = file.getvalue()
    start = time()
    whole = turned[:2] + notes * 150 + turned[2:]
    assert read_size(BytesIO(whole)) == SIZE
    assert time() - start < 1


def test_file(tmp_path: Path) -> None:
    """A file that is missing or not a file has no size."""
    (tmp_path / "a.png").write_bytes(save("png"))
    (tmp_path / "closed.png").write_bytes(save("png"))
    (tmp_path / "closed.png").chmod(0)
    drawing = Drawing(find=lambda name: tmp_path / name)
    assert drawing.size("a.png") == SIZE
    # Longer than a path may be on a Mac and on Linux.
    long = f"https://localhost/{'a' * 5000}.png"
    for name in ("none.png", ".", "closed.png", "a" * 300, long):
        assert drawing.size(name) is None
    # As in an app whose Python runs in the page.
    assert Drawing().size("a.png") is None


def test_small() -> None:
    """A small picture has the size of the others, so none is read."""
    normal, small = (
        picture.model_dump_json(context=Drawing())
        for picture in (
            Picture("Cats", save("png")),
            Picture("Cats", save("png"), kind="small"),
        )
    )
    assert '"place":[300,170]' in normal
    assert '"place":null' in small
