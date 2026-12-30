"""Tests of installing an app."""

import http.client
import json
import plistlib
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]
from pathlib import Path

import locked
import pytest
from browsers import FILES
from PIL import Image

from dreamland import install, local, project, start

ROOT = Path(__file__).parents[1]
TODO = ROOT / "examples" / "todo.py"
PROJECT = f"""
[project]
name = "pytest-project"
version = "0"
requires-python = ">=3.13"
dependencies = ["dreamland"]

[tool.uv.sources]
dreamland = {{ path = "{ROOT}" }}
"""
PAID = {"teamID": "PAID", "isFreeProvisioningTeam": False}
FREE = {"teamID": "FREE", "isFreeProvisioningTeam": True}

PACKAGE = """
[project]
name = "pytest-package"
version = "0"

[build-system]
requires = ["uv_build>=0.13.12,<0.14.0"]
build-backend = "uv_build"
"""


def phone(udid: str, *, tunnel: str = "connected") -> object:
    return {
        "connectionProperties": {"tunnelState": tunnel},
        "hardwareProperties": {
            "udid": udid,
            "deviceType": "iPhone",
            "reality": "physical",
        },
    }


class Commands:
    """Stands in for Xcode and the other programs."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.teams = [FREE, PAID]
        self.phones = [phone("away", tunnel="unavailable"), phone("here")]
        self.fails: str | None = None
        self.output = ""

    def run(
        self, words: list[str], **_: object
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append(words)
        if words[0] == self.fails:
            return subprocess.CompletedProcess(words, 1, self.output, "")
        output = ""
        if words[0] == "defaults":
            teams = {"IDEProvisioningTeamByIdentifier": {"me": self.teams}}
            output = plistlib.dumps(teams).decode()
        elif "--json-output" in words:
            listed = {"result": {"devices": self.phones}}
            Path(words[-1]).write_text(json.dumps(listed), encoding="utf-8")
        elif words[0] == "xcodebuild":
            derived = Path(words[words.index("-derivedDataPath") + 1])
            ios = "-allowProvisioningUpdates" in words
            kind = "Release-iphoneos" if ios else "Release"
            app = derived / "Build/Products" / kind / "To do.app"
            (app / "Contents").mkdir(parents=True)
            info = plistlib.dumps({"CFBundleIdentifier": "mine"})
            (app / "Contents/Info.plist").write_bytes(info)
        return subprocess.CompletedProcess(words, 0, output, "")


@pytest.fixture
def commands(monkeypatch: pytest.MonkeyPatch) -> Commands:
    fake = Commands()
    monkeypatch.setattr(subprocess, "run", fake.run)
    return fake


@pytest.fixture
def applications(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "Applications"
    folder.mkdir()
    monkeypatch.setattr(install, "APPLICATIONS", folder)
    # The real data folder holds the user's data, so no test may open it.
    monkeypatch.setattr(install, "SUPPORT", tmp_path / "Support")
    return folder


@pytest.mark.mac
def test_mac(tmp_path: Path, applications: Path) -> None:
    """Xcode builds a Mac app that has an icon and all files of the page."""
    # A name of its own, so that it never shares data with the real app.
    app = tmp_path / "pytest_todo.py"
    shutil.copy(TODO, app)
    app.with_suffix("").mkdir()
    Image.new("RGB", (1024, 1024)).save(app.with_suffix("") / "icon.png")
    done = install.install(app, FILES, "mac")
    built = applications / "To do.app"
    assert str(built) in done
    info = plistlib.loads((built / "Contents/Info.plist").read_bytes())
    assert info["CFBundleIdentifier"] == "area51.dreamland.pytest-todo"
    resources = built / "Contents/Resources"
    assert (resources / "AppIcon.icns").exists()
    files = list((resources / "page").rglob("*"))
    assert resources / "page/pyodide/pyodide.asm.wasm" in files
    assert not any(file.is_symlink() for file in files)
    subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        ["/usr/bin/codesign", "--verify", "--deep", "--strict", built],
        check=True,
    )


@pytest.mark.usefixtures("commands")
def test_replace(tmp_path: Path, applications: Path) -> None:
    """A newer copy replaces the older one, and leaves nothing else behind."""
    for _ in range(2):
        install.install(TODO, tmp_path, "mac")
        assert [each.name for each in applications.iterdir()] == ["To do.app"]


@pytest.mark.usefixtures("commands")
@pytest.mark.parametrize("identifier", [None, "other"])
def test_other_app(
    identifier: str | None, tmp_path: Path, applications: Path
) -> None:
    """An app of the same name that is not from dreamland is left alone."""
    contents = applications / "To do.app" / "Contents"
    contents.mkdir(parents=True)
    if identifier is not None:
        info = plistlib.dumps({"CFBundleIdentifier": identifier})
        (contents / "Info.plist").write_bytes(info)
    before = list(applications.rglob("*"))
    with pytest.raises(install.InstallError, match="another app"):
        install.install(TODO, tmp_path, "mac")
    assert list(applications.rglob("*")) == before


@pytest.mark.usefixtures("commands")
def test_damaged_copy(tmp_path: Path, applications: Path) -> None:
    """A damaged app is never replaced, and the error says why."""
    info = applications / "To do.app/Contents/Info.plist"
    info.parent.mkdir(parents=True)
    info.write_bytes(b"damaged")
    with pytest.raises(
        install.InstallError, match=r"To do\.app may be damaged"
    ):
        install.install(TODO, tmp_path, "mac")
    assert info.read_bytes() == b"damaged"


@pytest.mark.usefixtures("commands")
def test_damaged_app(tmp_path: Path, applications: Path) -> None:
    """An app whose Info.plist cannot be read is named, and left alone."""
    for name in ("Empty", "Good", "Bad"):
        (applications / f"{name}.app" / "Contents").mkdir(parents=True)
    good = plistlib.dumps({"CFBundleIdentifier": "other"})
    (applications / "Good.app/Contents/Info.plist").write_bytes(good)
    bad = applications / "Bad.app/Contents/Info.plist"
    bad.write_bytes(good + b"more")
    # The system refuses to look at such a file.
    locked = applications / "Locked.app/Contents/Info.plist"
    locked.parent.mkdir(parents=True)
    locked.symlink_to("a" * 300)
    pyodide = tmp_path / "pyodide"
    pyodide.mkdir()
    warning = "may be damaged: its Info.plist is unreadable"
    assert install.install(TODO, pyodide, "mac").splitlines() == [
        f"{applications}/To do.app is installed",
        f"{applications}/Bad.app {warning}",
        f"{applications}/Locked.app {warning}",
    ]
    assert bad.read_bytes() == good + b"more"


@pytest.mark.usefixtures("commands")
def test_new_title(tmp_path: Path, applications: Path) -> None:
    """A copy under an older title is never left next to a new one."""
    install.install(TODO, tmp_path, "mac")
    (applications / "To do.app").rename(applications / "Old.app")
    with pytest.raises(install.InstallError, match=r"Old\.app.*Delete"):
        install.install(TODO, tmp_path, "mac")
    assert [each.name for each in applications.iterdir()] == ["Old.app"]


@pytest.mark.usefixtures("commands")
def test_no_permission(tmp_path: Path, applications: Path) -> None:
    """A folder that cannot be changed gives an error."""
    applications.chmod(0o500)
    with pytest.raises(install.InstallError, match="Cannot install"):
        install.install(TODO, tmp_path, "mac")


@pytest.mark.usefixtures("commands")
@pytest.mark.parametrize("copies", [0, 1])
def test_failed_replace(
    copies: int,
    tmp_path: Path,
    applications: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If the newer copy cannot be put in place, the older one stays."""
    for _ in range(copies):
        install.install(TODO, tmp_path, "mac")
    before = list(applications.rglob("*"))
    rename = Path.rename

    def fail(path: Path, target: Path) -> Path:
        if path.name == "new.app":
            message = "no space"
            raise OSError(message)
        return rename(path, target)

    monkeypatch.setattr(Path, "rename", fail)
    with pytest.raises(install.InstallError, match="no space"):
        install.install(TODO, tmp_path, "mac")
    assert list(applications.rglob("*")) == before


def test_iphone(tmp_path: Path, commands: Commands) -> None:
    """The app goes to the one iPhone that is there, under the paid account."""
    assert "iPhone" in install.install(TODO, tmp_path, "iphone")
    (build,) = (each for each in commands.calls if each[0] == "xcodebuild")
    assert "id=here" in build
    assert "DEVELOPMENT_TEAM=PAID" in build
    last = commands.calls[-1]
    assert last[:4] == ["xcrun", "devicectl", "device", "install"]
    assert "here" in last
    assert last[-1].endswith("To do.app")


def test_no_iphone(tmp_path: Path, commands: Commands) -> None:
    """Without an iPhone, the error says to connect it."""
    commands.phones = []
    with pytest.raises(install.InstallError, match="cable"):
        install.install(TODO, tmp_path, "iphone")


def test_no_account(tmp_path: Path, commands: Commands) -> None:
    """Without a paid account, the error says to sign in."""
    commands.teams = [FREE]
    with pytest.raises(install.InstallError, match="Sign in"):
        install.install(TODO, tmp_path, "iphone")


@pytest.mark.parametrize(
    ("output", "shown"),
    [("noise\nx: error: bad\nnoise", "x: error: bad"), ("bad", "bad")],
)
def test_failed_build(
    output: str,
    shown: str,
    tmp_path: Path,
    applications: Path,
    commands: Commands,
) -> None:
    """A build that fails says why, and installs nothing."""
    commands.fails = "xcodebuild"
    commands.output = output
    with pytest.raises(install.InstallError) as caught:
        install.install(TODO, tmp_path, "mac")
    assert str(caught.value) == f"xcodebuild failed:\n{shown}"
    assert list(applications.iterdir()) == []


def test_missing_program(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A program that is missing is named."""
    # A copy, because the original has an icon, which needs another program.
    app = tmp_path / "no_icon.py"
    shutil.copy(TODO, app)
    monkeypatch.setenv("PATH", "")
    with pytest.raises(install.InstallError, match="xcodegen is not installed"):
        install.install(app, tmp_path, "mac")


@pytest.mark.usefixtures("commands")
def test_bad_title(tmp_path: Path) -> None:
    """A title that cannot be a file name is refused."""
    app = tmp_path / "bad_title.py"
    app.write_text(TODO.read_text().replace('"To do"', '"../x"'))
    with pytest.raises(install.InstallError, match="title"):
        install.install(app, tmp_path, "mac")


@pytest.mark.usefixtures("commands")
def test_no_app(tmp_path: Path) -> None:
    """A file without an app is refused."""
    app = tmp_path / "no_app.py"
    app.touch()
    with pytest.raises(install.InstallError, match="must define one App"):
        install.install(app, tmp_path, "mac")


@pytest.fixture
def local_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Make a uv project with a copy of the downloads example.

    Returns
    -------
    Path
        The app's file.
    """
    # A test downloads nothing.
    monkeypatch.setenv("UV_OFFLINE", "1")
    project = tmp_path / "project"
    (project / "more").mkdir(parents=True)
    (project / "pyproject.toml").write_text(PROJECT + locked.settings())
    subprocess.run(["uv", "lock", "--quiet"], cwd=project, check=True)  # ruff: ignore[start-process-with-partial-path]
    tool = "import shutil\n\nTOOL = shutil.which('xcodegen')\n"
    (project / "more/pytest_tool.py").write_text(tool)
    (project / "data.txt").touch()
    # A name of its own, so that it never shares data with the real app.
    app = project / "pytest_downloads.py"
    example = (ROOT / "examples/downloads.py").read_text()
    example = example.replace('"Name of a video"', "str(TOOL)")
    app.write_text(f"from more.pytest_tool import TOOL\n{example}")
    app.with_suffix("").mkdir()
    (app.with_suffix("") / "own.txt").write_text("my own file")
    return app


def ask(port: int, method: str, path: str, body: str | None = None) -> str:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    connection.request(method, path, body)
    answer = connection.getresponse().read().decode()
    connection.close()
    return answer


@pytest.mark.mac
def test_local_app(local_app: Path, tmp_path: Path, applications: Path) -> None:
    """A Mac app holds the Python of a LocalApp, with all that it needs."""
    install.install(local_app, None, "mac")
    built = applications / "Downloads.app"
    info = plistlib.loads((built / "Contents/Info.plist").read_bytes())
    identifier = info["CFBundleIdentifier"]
    assert identifier == "area51.dreamland.pytest-downloads"
    folder = built / "Contents/Resources/python"
    assert not (folder / "app/data.txt").exists()
    shutil.rmtree(local_app.parent)
    data = tmp_path / identifier / "data.json"
    # As Shell.swift does, with the PATH that macOS gives to an app.
    with subprocess.Popen(  # ruff: ignore[subprocess-without-shell-equals-true]
        [
            folder / "env/bin/python",
            "-I",
            "-X",
            f"pycache_prefix={tmp_path / 'cache'}",
            "-c",
            "from dreamland.window import main; main()",
            folder / "app" / info["DreamlandFile"],
            data,
        ],
        env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        cwd="/",
        stdout=subprocess.PIPE,
    ) as python:
        try:
            assert python.stdout is not None
            # It ends only if Python closes it.
            port = int(python.stdout.read())
            assert ask(port, "GET", "/files/own.txt") == "my own file"
            reply = ask(port, "POST", "/reply")
            assert str(shutil.which("xcodegen")) in reply
            shown = local.LocalEvent.model_validate({
                "call": 0,
                "text": "cats",
                **{key: json.loads(reply)[key] for key in ("run", "number")},
            })
            assert "cats" in ask(port, "POST", "/send", shown.model_dump_json())
            assert "cats" in data.read_text()
        finally:
            python.kill()
    subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        ["/usr/bin/codesign", "--verify", "--deep", "--strict", built],
        check=True,
    )


def test_local_app_iphone(local_app: Path) -> None:
    """The iPhone cannot run a LocalApp."""
    with pytest.raises(install.InstallError, match="iPhone cannot run"):
        install.install(local_app, None, "iphone")


def test_local_app_no_project(local_app: Path) -> None:
    """Without a uv project, nobody knows which packages the app needs."""
    (local_app.parent / "uv.lock").unlink()
    with pytest.raises(install.InstallError, match="not in a uv project"):
        install.install(local_app, None, "mac")


def test_local_app_missing_package(local_app: Path) -> None:
    """A package that the project does not name is missed right away."""
    # Only the tests' own environment has it.
    example = local_app.read_text(encoding="utf-8")
    local_app.write_text(f"import PIL\n{example}", encoding="utf-8")
    with pytest.raises(install.InstallError, match="No module named 'PIL'"):
        install.install(local_app, None, "mac")


@pytest.mark.mac
def test_local_app_changed_package(local_app: Path, tmp_path: Path) -> None:
    """A change in a package of the user's own reaches the next copy."""
    # Most apps have no files of their own.
    shutil.rmtree(local_app.with_suffix(""))
    package = tmp_path / "project/package"
    code = package / "src/pytest_package/__init__.py"
    code.parent.mkdir(parents=True)
    (package / "pyproject.toml").write_text(PACKAGE, encoding="utf-8")
    subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        ["uv", "add", "--quiet", "--no-sync", package],  # ruff: ignore[start-process-with-partial-path]
        cwd=local_app.parent,
        check=True,
    )
    for text in ("OLD = 1\n", "NEW = 1\n"):
        code.write_text(text, encoding="utf-8")
        folder = tmp_path / text[:3]
        folder.mkdir()
        install.prepare(local_app, None, folder)
        (copy,) = (folder / "python/env").rglob("pytest_package/__init__.py")
        assert copy.read_text(encoding="utf-8") == text


@pytest.mark.usefixtures("commands")
def test_running(tmp_path: Path, applications: Path) -> None:
    """An app that runs is not replaced, because it would lose its files."""
    data = tmp_path / "Support" / project.identifier(TODO.stem) / "data.json"
    with start.hold(data), pytest.raises(install.InstallError, match="Quit"):
        install.install(TODO, tmp_path, "mac")
    assert not list(applications.iterdir())


def test_given_icon(tmp_path: Path, commands: Commands) -> None:
    """An app can take its icon from a picture of its own, such as a logo."""
    logo = tmp_path / "logo.png"
    logo.write_bytes(b"")
    (tmp_path / "pyodide").mkdir()
    work = tmp_path / "work"
    work.mkdir()
    install.prepare(TODO, tmp_path / "pyodide", work, icon=logo)
    sizes = [each for each in commands.calls if each[0] == "sips"]
    assert sizes
    assert all(str(logo) in map(str, each) for each in sizes)
    with pytest.raises(install.InstallError, match="no icon"):
        install.prepare(TODO, None, tmp_path, icon=tmp_path / "missing.png")
