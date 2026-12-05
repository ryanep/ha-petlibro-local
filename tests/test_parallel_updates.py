"""Check the concurrency policy for each Home Assistant entity platform."""

from importlib import import_module

import pytest


@pytest.mark.parametrize(
    ("platform", "limit"),
    [
        ("sensor", 0),
        ("binary_sensor", 0),
        ("button", 1),
        ("number", 1),
        ("select", 1),
        ("switch", 1),
        ("time", 1),
    ],
)
def test_parallel_update_limits(platform: str, limit: int) -> None:
    """Define an explicit conservative action concurrency policy."""
    module = import_module(f"custom_components.petlibro_local.{platform}")
    assert module.PARALLEL_UPDATES == limit
