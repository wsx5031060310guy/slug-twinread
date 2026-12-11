"""Shared test helpers."""

import os

import pytest


def on_ci():
    """SPEC: the CI variable being *set* (to any value, even empty) turns skips into failures."""
    return "CI" in os.environ


def skip_or_fail(reason):
    if on_ci():
        pytest.fail(f"unavailable on CI: {reason}")
    pytest.skip(reason)
