"""Smoke test: the core package is installed and importable."""

import voicepilot_core


def test_core_package_is_importable() -> None:
    assert voicepilot_core.__version__ == "0.1.0"
