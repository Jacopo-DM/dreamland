"""Shared pytest setup: the Hypothesis profile and the browsers."""

import os
from collections.abc import Iterator

import pytest
from browsers import shared
from hypothesis import settings

settings.register_profile("default", deadline=None)
settings.register_profile("ci", deadline=None, derandomize=True)
settings.load_profile("ci" if os.environ.get("CI") else "default")


@pytest.fixture(scope="session")
def close_browsers() -> Iterator[None]:
    """Close the browsers after the last test. pytest.ini uses this."""
    yield
    shared.close()
