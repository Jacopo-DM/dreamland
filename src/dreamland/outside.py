"""What `install.py` reads that other programs wrote.

If a function cannot read what it is given, it raises a ValueError.
"""

import plistlib
import tomllib
from collections.abc import Mapping
from xml.parsers.expat import ExpatError

from pydantic import ConfigDict, Field

from dreamland.model import Model


class _Outside(Model):
    """Part of what another program tells."""

    model_config = ConfigDict(extra="ignore")


class _Page(_Outside):
    title: str


class _Reply(_Outside):
    page: _Page


class _Info(_Outside):
    identifier: str = Field(alias="CFBundleIdentifier")


class _Source(_Outside):
    editable: str | None = None
    directory: str | None = None


class _Package(_Outside):
    name: str
    source: _Source


class _Lock(_Outside):
    packages: tuple[_Package, ...] = Field(alias="package")


class _Team(_Outside):
    id: str = Field(alias="teamID")
    free: bool = Field(alias="isFreeProvisioningTeam")


class _Teams(_Outside):
    # Xcode has no such entry before the first sign-in.
    accounts: Mapping[str, tuple[_Team, ...]] = Field(
        alias="IDEProvisioningTeamByIdentifier", default_factory=dict
    )


class _Connection(_Outside):
    tunnel: str = Field(alias="tunnelState")


class _Hardware(_Outside):
    udid: str
    kind: str = Field(alias="deviceType")
    reality: str


class _Phone(_Outside):
    connection: _Connection = Field(alias="connectionProperties")
    hardware: _Hardware = Field(alias="hardwareProperties")


class _Devices(_Outside):
    devices: tuple[_Phone, ...]


class _DeviceList(_Outside):
    result: _Devices


def title(reply: str) -> str:
    """Find the title of the first page of an app.

    Parameters
    ----------
    reply : str
        The app's first Reply as JSON.

    Returns
    -------
    str
        The title.
    """
    return _Reply.model_validate_json(reply).page.title


def identifier(info: bytes) -> str:
    """Find what macOS tells an app apart by.

    Parameters
    ----------
    info : bytes
        The app's Info.plist.

    Returns
    -------
    str
        The identifier.
    """
    return _Info.model_validate(_read_plist(info)).identifier


def packages(lock: bytes) -> tuple[str, ...]:
    """Find the packages of a project that are folders on this computer.

    Parameters
    ----------
    lock : bytes
        The project's uv.lock.

    Returns
    -------
    tuple[str, ...]
        Their names.
    """
    return tuple(
        package.name
        for package in _Lock.model_validate(
            tomllib.loads(lock.decode())
        ).packages
        if package.source.editable or package.source.directory
    )


def paid_teams(settings: bytes) -> frozenset[str]:
    """Find the paid Apple developer teams of the user.

    Parameters
    ----------
    settings : bytes
        Xcode's settings, as `defaults export` writes them.

    Returns
    -------
    frozenset[str]
        The teams' identifiers.
    """
    return frozenset(
        team.id
        for account in _Teams.model_validate(
            _read_plist(settings)
        ).accounts.values()
        for team in account
        if not team.free
    )


def iphones(devices: bytes) -> tuple[str, ...]:
    """Find the iPhones that an app can be installed on now.

    Parameters
    ----------
    devices : bytes
        The devices, as `devicectl list devices` writes them.

    Returns
    -------
    tuple[str, ...]
        The iPhones' identifiers.
    """
    listed = _DeviceList.model_validate_json(devices).result.devices
    return tuple(
        phone.hardware.udid
        for phone in listed
        if phone.hardware.kind == "iPhone"
        and phone.hardware.reality == "physical"
        and phone.connection.tunnel != "unavailable"
    )


def _read_plist(content: bytes) -> object:
    try:
        read: object = plistlib.loads(content)
    # plistlib lets through the errors that a damaged file causes in its code.
    except (
        ExpatError,
        AttributeError,
        LookupError,
        RecursionError,
    ) as error:
        message = f"The property list is damaged: {error}"
        raise ValueError(message) from error
    return read
