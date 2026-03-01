"""
Print API: delegates to services.print_manager (driver plugin + config).
Kept for backward compatibility; prefer using services.print_manager directly.
"""
from pathlib import Path

from services.print_manager import print_pdf as _print_pdf, save_incoming_pdf as _save


def print_pdf(pdf_path: Path, job_name: str = "telegram") -> tuple[bool, str]:
    return _print_pdf(pdf_path, job_name=job_name)


def save_incoming_pdf(data: bytes, prefix: str = "tg") -> Path | None:
    return _save(data, prefix=prefix)
