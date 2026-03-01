"""
Base class for printer drivers. Each driver implements detect() and print_pdf().
"""
from abc import ABC, abstractmethod
from pathlib import Path


class BasePrinter(ABC):
    """Abstract base for printer driver plugins."""

    @classmethod
    @abstractmethod
    def driver_id(cls) -> str:
        """Unique driver identifier, e.g. 'tspl', 'escpos'."""
        ...

    @staticmethod
    @abstractmethod
    def detect() -> list[dict]:
        """
        Scan for connected printers supported by this driver.
        Returns list of dicts: name, vid, pid, label_width_mm, label_height_mm, ...
        """
        ...

    @abstractmethod
    def print_pdf(self, pdf_path: Path, label_size_mm: tuple[float, float] | None = None) -> tuple[bool, str]:
        """
        Print all pages of PDF. label_size_mm is (width, height) or None for driver default.
        Returns (success, message).
        """
        ...

    @abstractmethod
    def info(self) -> dict:
        """Return current printer status: name, status, label_width_mm, label_height_mm."""
        ...
