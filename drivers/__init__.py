"""
Printer driver plugin system. Auto-discovers drivers and detects connected printers.
"""
from pathlib import Path

from drivers.base import BasePrinter

# Import all driver modules for registration
from drivers import tspl  # noqa: F401

_DRIVERS: list[type[BasePrinter]] = [tspl.TSPLDriver]


def get_drivers() -> list[type[BasePrinter]]:
    """Return all registered driver classes."""
    return list(_DRIVERS)


def detect_printers() -> list[dict]:
    """
    Run detect() on all drivers and return combined list of detected printers.
    Each dict: driver_id, name, vid, pid, label_width_mm, label_height_mm, ...
    """
    result = []
    for cls in get_drivers():
        try:
            for info in cls.detect():
                info["driver_id"] = cls.driver_id()
                result.append(info)
        except Exception:
            pass
    return result


def get_driver(driver_id: str):
    """Return driver class by id, or None."""
    for cls in get_drivers():
        if cls.driver_id() == driver_id:
            return cls
    return None


def create_printer(driver_id: str, **kwargs) -> BasePrinter | None:
    """Instantiate a printer by driver_id and optional vid/pid."""
    cls = get_driver(driver_id)
    if cls is None:
        return None
    return cls(**kwargs)
