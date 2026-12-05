"""Check passive telemetry validation using synthetic readings."""

import pytest

from custom_components.petlibro_local.telemetry import has_water_reading


@pytest.mark.parametrize(
    ("payload", "valid"),
    [
        ('{"currentWeight": 0}', True),
        (b'{"data": {"currentWeight": 120.5}}', True),
        ('{"data": {"content": [{"weight": 4}, {"weight": 3}, null]}}', True),
        ('{"data": {"content": [null, {}]}}', False),
        ('{"currentWeight": -1}', False),
        ('{"currentWeight": true}', False),
        ('{"currentWeight": "120"}', False),
        ('{"currentWeight": NaN}', False),
        ('{"currentWeight": Infinity}', False),
        ('{"currentWeight": ' + "9" * 400 + "}", False),
        ('{"data": []}', False),
        ("[]", False),
        ("{}", False),
        (b"\xff", False),
        ("not JSON", False),
    ],
)
def test_water_reading(payload: str | bytes, valid: bool) -> None:
    """Only accept a usable numeric water reading."""
    assert has_water_reading(payload) is valid
