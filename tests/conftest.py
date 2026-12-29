"""Shared pytest setup: Hypothesis, the browsers and a warning."""

import os
from collections.abc import Generator, Iterator

import pytest
from browsers import shared
from hypothesis import settings
from stray_tests import stray_tests

settings.register_profile("default", deadline=None)
settings.register_profile("ci", deadline=None, derandomize=True)
settings.load_profile("ci" if os.environ.get("CI") else "default")


@pytest.fixture(scope="session")
def close_browsers() -> Iterator[None]:
    """Close the browsers after the last test. pytest.ini uses this."""
    yield
    shared.close()


# This wraps pytest's own summary, so that the warning stands above the
# failures: a program that shows only the start of the output keeps it.
@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_terminal_summary(
    terminalreporter: pytest.TerminalReporter, config: pytest.Config
) -> Generator[None]:
    """Warn about the test files that are not in git."""
    terminalreporter.write(stray_tests(config.rootpath), yellow=True)
    yield
