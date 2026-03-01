#!/usr/bin/env python3
"""Пробная печать тестового PDF (запускать из /home/admin/printer-hub)."""
import sys
from pathlib import Path

# добавляем родительскую папку в path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from print_pdf import print_pdf

def main():
    pdf = Path("/home/admin/printer-hub/test_print.pdf")
    ok, msg = print_pdf(pdf, "test")
    print("OK:", ok, "MSG:", msg)
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
