#!/usr/bin/env python3
"""
PrinterHub SD card setup: flash Raspberry Pi OS and write first-boot config.
Run on your Mac/PC: double-click or `python3 setup.py`
- Asks which drive is the SD card (with safety checks)
- Downloads Raspberry Pi OS Lite 64-bit (cached)
- Flashes the image
- Writes firstrun.sh and config template to boot partition
- Ejects safely

Requires: Python 3.9+, no extra packages. Uses subprocess for dd/diskutil.
"""
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Repo root (where setup.py lives)
REPO_ROOT = Path(__file__).resolve().parent
SCRIPT_DIR = REPO_ROOT / "scripts"
FIRSTRUN_SRC = SCRIPT_DIR / "firstrun.sh"
CONFIG_EXAMPLE = REPO_ROOT / "config.example.json"

# Raspberry Pi OS Lite 64-bit (Bookworm) - official image URL
# User can override with PRINTERHUB_IMAGE_URL env
IMAGE_URL = os.environ.get(
    "PRINTERHUB_IMAGE_URL",
    "https://downloads.raspberrypi.com/raspios_lite_arm64/images/raspios_lite_arm64-2024-09-09/2024-09-09-raspios-bookworm-arm64-lite.img.xz",
)
CACHE_DIR = Path.home() / ".cache" / "printerhub"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def log(msg: str) -> None:
    print(msg, flush=True)


def run(cmd: list[str], check: bool = True, capture: bool = False, timeout: int | None = 300) -> subprocess.CompletedProcess:
    if capture:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=check)
    return subprocess.run(cmd, timeout=timeout, check=check)


def get_removable_drives_darwin() -> list[tuple[str, str, int]]:
    """Returns list of (device, name, size_bytes) for removable media."""
    out = run(["diskutil", "list", "external", "physical"], capture=True).stdout
    devices = []
    current = None
    for line in out.splitlines():
        if line.startswith("/dev/disk"):
            parts = line.split()
            if len(parts) >= 1:
                current = parts[0]
        if current and "disk" in line and "external" in line.lower():
            # Get size from next lines or same line
            try:
                r = run(["diskutil", "info", current], capture=True, timeout=5)
                size = 0
                for l in r.stdout.splitlines():
                    if "Disk Size" in l or "Container Total Space" in l:
                        parts = l.split(":")
                        if len(parts) >= 2:
                            s = parts[1].strip().split()[0].replace(",", "")
                            if s.isdigit():
                                size = int(s)
                        break
                name = current
                devices.append((current, name, size))
            except Exception:
                devices.append((current, current, 0))
    return devices


def get_removable_drives_linux() -> list[tuple[str, str, int]]:
    """List block devices that are likely SD cards (by size and removable)."""
    devices = []
    try:
        for p in Path("/sys/block").iterdir():
            if not p.name.startswith("mmcblk") and not p.name.startswith("sd"):
                continue
            removable = (p / "removable").read_text().strip() if (p / "removable").exists() else "0"
            if removable != "1" and "mmcblk" not in p.name:
                continue
            size_path = p / "size"
            size = int(size_path.read_text()) * 512 if size_path.exists() else 0
            dev = f"/dev/{p.name}"
            devices.append((dev, dev, size))
    except Exception:
        pass
    return devices


def get_removable_drives() -> list[tuple[str, str, int]]:
    if platform.system() == "Darwin":
        return get_removable_drives_darwin()
    if platform.system() == "Linux":
        return get_removable_drives_linux()
    log("Unsupported OS for SD detection. Use Raspberry Pi Imager manually.")
    return []


def download_image() -> Path:
    """Download image to cache, return path to .img.xz or .img."""
    name = Path(IMAGE_URL).name
    cached = CACHE_DIR / name
    if cached.exists():
        log(f"Using cached image: {cached}")
        return cached
    log(f"Downloading Raspberry Pi OS... ({IMAGE_URL})")
    run(["curl", "-L", "-o", str(cached), IMAGE_URL], timeout=1800)
    return cached


def decompress_xz(src: Path) -> Path:
    """Decompress .img.xz to .img. Returns path to .img."""
    img = src.with_suffix("") if src.suffix == ".xz" else src.with_name(src.stem + ".img")
    if img.exists() and img.stat().st_mtime >= src.stat().st_mtime:
        return img
    log("Decompressing image...")
    run(["xz", "-dk", str(src)], timeout=600)
    return img


def flash_darwin(device: str, image_path: Path) -> None:
    """Flash image to device on macOS. Unmount first."""
    disk = device.replace("/dev/", "")
    log(f"Unmounting {device}...")
    run(["diskutil", "unmountDisk", device], check=False, timeout=10)
    time.sleep(1)
    log("Flashing (this may take several minutes)...")
    run(["sudo", "dd", f"if={image_path}", f"of={device}", "bs=4M", "status=progress"], timeout=1200)
    run(["diskutil", "eject", device], check=False, timeout=5)


def flash_linux(device: str, image_path: Path) -> None:
    """Flash image to device on Linux."""
    log("Unmounting partitions...")
    run(["sudo", "umount", f"{device}*"], check=False, timeout=10)
    log("Flashing...")
    run(["sudo", "dd", f"if={image_path}", f"of={device}", "bs=4M", "status=progress"], timeout=1200)
    run(["sudo", "sync"], timeout=30)


def mount_boot_partition_darwin(device: str) -> Path | None:
    """After flash, first partition is boot (FAT32). Return mount point."""
    time.sleep(2)
    disk_name = device.replace("/dev/", "")  # e.g. disk2
    first_part = f"/dev/{disk_name}s1"
    if not Path(first_part).exists():
        return None
    run(["diskutil", "mount", first_part], timeout=10)
    out2 = run(["diskutil", "info", first_part], capture=True).stdout
    for l in out2.splitlines():
        if "Mount Point" in l:
            return Path(l.split(":")[1].strip())
    return None


def write_boot_files(mount_point: Path) -> None:
    """Copy firstrun.sh and config template to boot partition; add firstrun to cmdline.txt."""
    if not FIRSTRUN_SRC.exists():
        log(f"Warning: {FIRSTRUN_SRC} not found. Create scripts/firstrun.sh")
        return
    dest_script = mount_point / "firstrun.sh"
    shutil.copy(FIRSTRUN_SRC, dest_script)
    dest_script.chmod(0o755)
    log(f"Wrote {dest_script}")
    if CONFIG_EXAMPLE.exists():
        dest_cfg = mount_point / "printer-hub.json"
        shutil.copy(CONFIG_EXAMPLE, dest_cfg)
        log(f"Wrote {dest_cfg}")
    # Run firstrun.sh on first boot (RPi OS: boot partition is at /boot/firmware/)
    cmdline = mount_point / "cmdline.txt"
    if cmdline.exists():
        raw = cmdline.read_text()
        if "firstrun.sh" not in raw:
            run_cmd = " systemd.run=/bin/bash /boot/firmware/firstrun.sh systemd.run_success_action=reboot systemd.run_failure_action=reboot"
            cmdline.write_text(raw.rstrip() + run_cmd + "\n")
            log("Updated cmdline.txt for first-run script.")


def main() -> int:
    log("PrinterHub SD Card Setup")
    log("")
    drives = get_removable_drives()
    if not drives:
        log("No removable/SD drives found. Insert SD card and run again.")
        return 1
    log("Select the SD card (all data will be erased):")
    for i, (dev, name, size) in enumerate(drives, 1):
        size_gb = size / (1024**3) if size else 0
        log(f"  {i}) {dev}  ({size_gb:.1f} GB)")
    try:
        choice = input("Number [1]: ").strip() or "1"
        idx = int(choice)
        device, _, _ = drives[idx - 1]
    except (ValueError, IndexError):
        log("Invalid choice.")
        return 1
    confirm = input(f"Flash to {device}? Type 'yes' to continue: ").strip()
    if confirm.lower() != "yes":
        log("Aborted.")
        return 0
    try:
        img_xz = download_image()
        img = decompress_xz(img_xz) if str(img_xz).endswith(".xz") else img_xz
        if platform.system() == "Darwin":
            flash_darwin(device, img)
            mount_point = mount_boot_partition_darwin(device)
            if mount_point:
                write_boot_files(mount_point)
                run(["diskutil", "eject", device], check=False)
        elif platform.system() == "Linux":
            flash_linux(device, img)
            # Linux: mount first partition (e.g. /dev/sdc1) - user may need to run write_boot_files manually
            log("Flash done. Mount the boot partition and copy scripts/firstrun.sh and config.example.json to it.")
        else:
            log("Flash not implemented for this OS. Use Raspberry Pi Imager, then copy firstrun.sh to boot.")
        log("")
        log("Done. Insert the SD card into the Raspberry Pi and power it on.")
    except subprocess.CalledProcessError as e:
        log(f"Error: {e}")
        return 1
    except KeyboardInterrupt:
        log("Interrupted.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
