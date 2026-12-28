"""Tests of the buttons that copy a text, and save and open a file."""

import platform
from functools import partial
from io import BytesIO
from pathlib import Path

from browsers import blank_page, in_each_browser, serve, shared
from PIL import Image
from playwright.async_api import FilePayload, expect
from playwright.async_api import Page as Tab
from sample import Sample, run

from dreamland import (
    Button,
    CopyButton,
    OpenButton,
    OpenPictureButton,
    Part,
    SaveButton,
    Text,
    TextBox,
    UserError,
)

PHOTO = Path(__file__).parents[1] / "examples" / "photo.py"

TEXT = "One\n  two \u00e9 \U0001f600"


def saved_name(browser: str, name: str) -> str:
    # WebKit on Linux puts _ in place of a space.
    odd = browser == "webkit" and platform.system() == "Linux"
    return name.replace(" ", "_") if odd else name


@in_each_browser
def test_copy(browser: str, tmp_path: Path) -> None:
    """The user can paste what they copied, and hears if it failed."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        box = TextBox("Paste", text="", kind="lines", on_enter=app.hear)
        return [(CopyButton("Copy", TEXT), CopyButton("Nothing", "")), box]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Nothing").click()
        problem = tab.get_by_role("alert")
        await expect(problem).to_contain_text("There is no text to copy.")
        # Another Copy button would be no help right after one that was not.
        await expect(problem.get_by_role("button")).to_have_text(["Dismiss"])
        await problem.get_by_role("button", name="Dismiss").click()
        copy = tab.get_by_role("button", name="Copy")
        await copy.click()
        await expect(tab.get_by_role("button", name="Copied")).to_be_visible()
        box = tab.get_by_role("textbox", name="Paste")
        await expect(tab.get_by_role("textbox")).to_have_count(1)
        await box.click()
        await tab.keyboard.press("ControlOrMeta+v")
        await expect(box).to_have_value(TEXT)
        # The button is as it was after a while.
        await expect(copy).to_have_text("Copy")
        await tab.evaluate("document.execCommand = () => false")
        await copy.click()
        await expect(problem).to_contain_text("The text was not copied.")
        await expect(problem.get_by_role("button")).to_have_text(["Dismiss"])
        await problem.get_by_role("button", name="Dismiss").click()
        await expect(problem).to_have_count(0)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_copy_gone(browser: str, tmp_path: Path) -> None:
    """What a Copy button says does not move to the next one."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        rows = [
            (
                CopyButton("Copy", "one"),
                CopyButton("Nothing", ""),
                CopyButton("Same", ""),
            ),
            (
                CopyButton("Copy", "two"),
                CopyButton("Empty", ""),
                CopyButton("Same", "text"),
            ),
        ]
        hide = Button("Hide", partial(app.hear, "hide"))
        first, second = rows
        buttons = second if app.heard else (*first, *second)
        return [(hide, *buttons)]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Nothing").click()
        await tab.get_by_role("button", name="Same").first.click()
        await expect(tab.get_by_role("alert")).to_have_count(2)
        await tab.get_by_role("button", name="Copy").first.click()
        copied = tab.get_by_role("button", name="Copied")
        await expect(copied).to_have_count(1)
        await tab.get_by_role("button", name="Hide").click()
        await expect(tab.get_by_role("button", name="Nothing")).to_have_count(0)
        # "Copied" goes by itself only after two seconds.
        await expect(copied).to_have_count(0, timeout=1000)
        await expect(tab.get_by_role("alert")).to_have_count(0, timeout=1000)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_save(browser: str, tmp_path: Path) -> None:
    """The saved file holds exactly the text."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [SaveButton("Save", "my note.json", TEXT)]

    async def check(tab: Tab, _: Sample) -> None:
        async with tab.expect_download() as waiting:
            await tab.get_by_role("button", name="Save").click()
        download = await waiting.value
        assert download.suggested_filename == saved_name(
            browser, "my note.json"
        )
        saved = tmp_path / "saved"
        await download.save_as(saved)
        assert saved.read_bytes() == TEXT.encode()

    run(browser, tmp_path, build, check)


@in_each_browser
def test_open(browser: str, tmp_path: Path) -> None:
    """The app gets the text of a file, and the page refuses a picture."""
    file = tmp_path / "in.txt"
    file.write_bytes(TEXT.encode())
    picture = tmp_path / "in.png"
    picture.write_bytes(b"\x89PNG")

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        # Another button comes before it, so its call gets another number.
        more = [TextBox("More", on_enter=app.hear)] if app.heard else []
        return [*more, Text(app.text), OpenButton("Open", app.take)]

    async def check(tab: Tab, app: Sample) -> None:
        # Only the first with the button, as in `pick` below.
        async with tab.expect_file_chooser() as waiting:
            await tab.get_by_role("button", name="Open").click()
        await (await waiting.value).set_files(picture)
        pick = tab.locator("input[type=file]").set_input_files
        problem = tab.get_by_role("alert")
        await expect(problem).to_contain_text("in.png is not a text file")
        await pick(file)
        await expect(problem).to_have_count(0)
        # The same file again.
        await expect(tab.get_by_role("textbox")).to_be_visible()
        file.write_text("new")
        await pick(file)
        await expect(tab.get_by_text("new", exact=True)).to_be_visible()
        assert app.heard == [TEXT, "new"]
        await pick(picture)
        await problem.get_by_role("button", name="Copy").click()
        box = tab.get_by_role("textbox")
        await box.click()
        await tab.keyboard.press("ControlOrMeta+v")
        await expect(box).to_have_value(
            "in.png is not a text file, or cannot be read."
        )
        await problem.get_by_role("button", name="Dismiss").click()
        await expect(problem).to_have_count(0)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_copy_in_message(browser: str, tmp_path: Path) -> None:
    """A message can copy its text and stays on screen after the copy."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def fail() -> None:
            app.show("It broke", CopyButton("Copy error", TEXT), kind="error")

        box = TextBox("Paste", text="", kind="lines", on_enter=app.hear)
        return [Button("Break", fail), box]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Break").click()
        problem = tab.get_by_role("alert")
        await problem.get_by_role("button", name="Copy error").click()
        await expect(
            problem.get_by_role("button", name="Copied")
        ).to_be_visible()
        await expect(problem).to_contain_text("It broke")
        box = tab.get_by_role("textbox", name="Paste")
        await box.click()
        await tab.keyboard.press("ControlOrMeta+v")
        await expect(box).to_have_value(TEXT)

    run(browser, tmp_path, build, check)


def picture(kind: str, width: int = 40, height: int = 30) -> bytes:
    file = BytesIO()
    Image.new("RGB", (width, height), "purple").save(file, kind)
    return file.getvalue()


async def pick(tab: Tab, name: str, content: bytes) -> None:
    # Not with the button, because Playwright's Firefox opens no picker for
    # some clicks when a test picks several files in a row.
    file = FilePayload(name=name, mimeType="", buffer=content)
    await tab.locator("input[type=file]").set_input_files(file)


def box(name: str, content: bytes = b"") -> bytes:
    """Make one of the boxes that a HEIC file consists of.

    Returns
    -------
    bytes
        The box.
    """
    return (len(content) + 8).to_bytes(4) + name.encode() + content


KIND = box("ftyp", b"heic\0\0\0\0mif1heic")
# Box by box a whole HEIC file, but without a picture in it.
HEIC = KIND + box("meta", b"what is where") + box("mdat", b"pixels")
# The size of a box may also be 0, for the rest of the file, or stand after its
# name. Some phones add bytes at the end.
HEICS = [
    KIND + box("meta") + b"\0\0\0\0mdatpixels",
    KIND + b"\0\0\0\x01mdat" + (18).to_bytes(8) + b"px" + box("meta"),
    HEIC + b"more",
]
AVIF = box("ftyp", b"mif1\0\0\0\0mif1avif") + box("meta") + box("mdat")


def half(content: bytes) -> bytes:
    return content[: len(content) // 2]


def noise(kind: str) -> bytes:
    file = BytesIO()
    Image.effect_noise((200, 200), 90).save(file, kind)
    return file.getvalue()


BAD = [
    ("none.png", b"", "none.png is empty."),
    ("notes.png", b"Not a picture", "notes.png is not a PNG, JPEG or HEIC"),
    ("a.gif", b"GIF89a\x01\x00", "a.gif is not a PNG, JPEG or HEIC"),
    ("cut.png", b"\x89PNG\r\n\x1a\nno", "cut.png is not a PNG, JPEG or HEIC"),
    ("notes.heic", b"Not a picture", "notes.heic is not a PNG, JPEG or HEIC"),
    (
        "film.heic",
        b"\0\0\0\x18ftypisom",
        "film.heic is not a PNG, JPEG or HEIC",
    ),
    ("half.png", half(noise("PNG")), "half.png is not a PNG, JPEG or HEIC"),
    ("half.jpg", half(noise("JPEG")), "half.jpg is not a PNG, JPEG or HEIC"),
    ("start.jpg", noise("JPEG")[:30], "start.jpg is not a PNG, JPEG or HEIC"),
    ("half.heic", HEIC[:-1], "half.heic is not a PNG, JPEG or HEIC"),
    ("start.heic", KIND, "start.heic is not a PNG, JPEG or HEIC"),
    ("avif.heic", AVIF, "avif.heic is not a PNG, JPEG or HEIC"),
]


@in_each_browser
def test_open_picture(browser: str, tmp_path: Path) -> None:
    """The app gets a picture's bytes, and the page refuses all else."""
    png, jpeg = picture("PNG"), picture("JPEG")
    got: list[tuple[str, bytes]] = []

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def take(name: str, content: bytes) -> None:
            got.append((name, content))
            app.text = name
            if name == "no.png":
                message = "Not this one."
                raise UserError(message)

        return [
            Text(app.text),
            OpenPictureButton("Open a picture", take),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        problem = tab.get_by_role("alert")
        for name, content, said in BAD:
            await pick(tab, name, content)
            await expect(problem).to_contain_text(said)
        await problem.get_by_role("button", name="Dismiss").click()
        await expect(problem).to_have_count(0)
        assert got == []
        picked = [
            ("a b.png", png),
            ("x.HEIF", HEIC),
            *((f"{at}.heic", content) for at, content in enumerate(HEICS)),
            ("noise.jpg", noise("JPEG") + b"added by a camera"),
            ("\u00e9.jpg", jpeg),
        ]
        for name, content in picked:
            await pick(tab, name, content)
            await expect(tab.get_by_text(name, exact=True)).to_be_visible()
        # A cancelled pick, with the button, which still works by now.
        async with tab.expect_file_chooser() as waiting:
            await tab.get_by_role("button", name="Open a picture").click()
        await (await waiting.value).set_files([])
        await expect(problem).to_have_count(0)
        # The same file again.
        await pick(tab, "\u00e9.jpg", jpeg)
        await pick(tab, "no.png", png)
        await expect(problem).to_contain_text("Not this one.")
        assert got == [
            *picked,
            ("\u00e9.jpg", jpeg),
            ("no.png", png),
        ]

    run(browser, tmp_path, build, check)


# The page gets the content of a file called slow 0.3 seconds after that of the
# next file that it reads, which it has checked by then.
SLOW = """() => {
    const read = Blob.prototype.arrayBuffer;
    let go;
    Blob.prototype.arrayBuffer = async function () {
        const slow = this.name.startsWith("slow");
        const wait = slow && new Promise((next) => { go = next; });
        const content = await read.call(this);
        if (!slow) setTimeout(go, 300);
        await wait;
        return content;
    };
}"""


@in_each_browser
def test_picked_order(browser: str, tmp_path: Path) -> None:
    """The app gets two files in the order in which the user picked them."""
    png = picture("PNG")
    got: list[str] = []

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        def take(name: str, _: bytes) -> None:
            got.append(name)

        return [Text(f"got {got}"), OpenPictureButton("Open a picture", take)]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.evaluate(SLOW)
        await pick(tab, "slow.png", png)
        await pick(tab, "quick.png", png)
        await expect(tab.get_by_text("quick.png")).to_be_visible()
        await expect(tab.get_by_text("slow.png")).to_be_visible()
        assert got == ["slow.png", "quick.png"]
        # One that the page refuses does not hold up the next.
        await pick(tab, "slow.txt", b"Not a picture")
        await pick(tab, "next.png", png)
        await expect(tab.get_by_text("next.png")).to_be_visible()
        problem = tab.get_by_role("alert")
        await expect(problem).to_contain_text("slow.txt is not a PNG")
        assert got == ["slow.png", "quick.png", "next.png"]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_save_bytes(browser: str, tmp_path: Path) -> None:
    """The saved file holds exactly the bytes."""
    content = bytes(range(256)) * 100

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [SaveButton("Save", "out.png", content)]

    async def check(tab: Tab, _: Sample) -> None:
        async with tab.expect_download() as waiting:
            await tab.get_by_role("button", name="Save").click()
        download = await waiting.value
        assert download.suggested_filename == "out.png"
        saved = tmp_path / "saved"
        await download.save_as(saved)
        assert saved.read_bytes() == content
        # If the app no longer has the bytes, the page says so.
        await tab.route("**/held/*", lambda route: route.fulfill(status=404))
        await tab.get_by_role("button", name="Save").click()
        problem = tab.get_by_role("alert")
        await expect(problem).to_contain_text("out.png was not saved.")
        await problem.get_by_role("button", name="Dismiss").click()
        await expect(problem).to_have_count(0)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_photo_example(browser: str, tmp_path: Path) -> None:
    """With Python in the page, a picture opens, shows and is saved."""
    content = picture("JPEG", 60, 40)

    async def check(url: str) -> None:
        async with blank_page(browser) as tab:
            await tab.goto(url)
            await pick(tab, "none.jpg", b"")
            await expect(tab.get_by_role("alert")).to_contain_text("empty")
            await pick(tab, "dog.heic", HEIC)
            refused = tab.get_by_text("This app cannot show a HEIC picture.")
            await expect(refused).to_be_visible()
            await tab.get_by_role("button", name="Dismiss").click()
            await pick(tab, "cat.jpg", content)
            shown = tab.get_by_role("img", name="cat.jpg")
            await expect(shown).to_have_js_property("naturalWidth", 60)
            await expect(tab.get_by_role("alert")).to_have_count(0)
            async with tab.expect_download() as waiting:
                await tab.get_by_role("button", name="Save a copy").click()
            download = await waiting.value
            assert download.suggested_filename == saved_name(
                browser, "copy of cat.jpg"
            )
            saved = tmp_path / "saved"
            await download.save_as(saved)
            assert saved.read_bytes() == content
            # The app keeps it only until the page is loaded again.
            data = await tab.evaluate("JSON.stringify(localStorage)")
            assert "cat.jpg" not in data

    with serve(PHOTO) as port:
        shared.run(check(f"http://localhost:{port}"))
