# Printer Drivers

Each driver is a Python module with a class that extends `BasePrinter` in `base.py`.

## Adding a new driver

1. Create `drivers/your_driver.py`.
2. Implement the class with:
   - `driver_id()` — unique string, e.g. `"escpos"`
   - `detect()` — static method returning list of `{name, vid, pid, label_width_mm, label_height_mm}`
   - `print_pdf(pdf_path, label_size_mm)` — returns `(bool, str)`
   - `info()` — returns `{name, status, label_width_mm, label_height_mm}`
3. Register in `drivers/__init__.py`: add `from drivers import your_driver` and append the class to `_DRIVERS`.

See `tspl.py` for a full example.
