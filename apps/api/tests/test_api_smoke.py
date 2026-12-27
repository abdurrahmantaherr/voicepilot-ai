"""Smoke test: the API package is installed and importable."""

import voicepilot_api


def test_api_package_is_importable() -> None:
    assert voicepilot_api.__version__ == "0.1.0"
