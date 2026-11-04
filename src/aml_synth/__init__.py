"""Synthetic AML data with planted typologies and ground truth."""
__version__ = "0.1.0"

from .generate import GenConfig, generate, write_dataset  # noqa: E402

__all__ = ["GenConfig", "generate", "write_dataset"]
