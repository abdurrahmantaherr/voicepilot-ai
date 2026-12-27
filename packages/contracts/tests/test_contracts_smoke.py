"""Smoke test: the contracts package is installed and importable."""

import voicepilot_contracts


def test_contracts_package_is_importable() -> None:
    assert voicepilot_contracts.__version__ == "0.1.0"
