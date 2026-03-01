#!/bin/bash
# PrinterHub first-boot script. Runs once after Raspberry Pi OS first boot.
# Copy this to the boot partition (e.g. /boot/firmware/firstrun.sh) before first boot.
# It installs dependencies, clones the repo to /opt/printer-hub, and configures systemd.

set -e
LOG=/var/log/printerhub-firstrun.log
exec > >(tee -a "$LOG") 2>&1
echo "=== PrinterHub firstrun $(date) ==="

# Prevent running again
SENTINEL=/etc/printerhub-firstrun-done
if [ -f "$SENTINEL" ]; then
  echo "Already ran. Remove $SENTINEL to re-run."
  exit 0
fi

# Set hostname
echo "printerhub" | sudo tee /etc/hostname
sudo hostnamectl set-hostname printerhub

# Install packages
export DEBIAN_FRONTEND=noninteractive
sudo apt-get update -qq
sudo apt-get install -y -qq git python3-venv python3-pip poppler-utils libusb-1.0-0-dev usbutils

# Clone repo (use default branch; user can set PRINTERHUB_REPO / PRINTERHUB_BRANCH via boot partition env)
REPO="${PRINTERHUB_REPO:-https://github.com/your-org/printer-hub.git}"
BRANCH="${PRINTERHUB_BRANCH:-main}"
sudo mkdir -p /opt
if [ -d /opt/printer-hub/.git ]; then
  (cd /opt/printer-hub && sudo git fetch && sudo git checkout "$BRANCH" && sudo git pull)
else
  sudo git clone -b "$BRANCH" "$REPO" /opt/printer-hub
fi

# Python venv
sudo python3 -m venv /opt/printer-hub/venv
sudo /opt/printer-hub/venv/bin/pip install --upgrade pip -q
sudo /opt/printer-hub/venv/bin/pip install -r /opt/printer-hub/requirements.txt -q

# Copy config from boot if present
if [ -f /boot/firmware/printer-hub.json ]; then
  sudo cp /boot/firmware/printer-hub.json /opt/printer-hub/
fi
if [ -f /boot/printer-hub.json ]; then
  sudo cp /boot/printer-hub.json /opt/printer-hub/
fi

# udev for USB printer
echo 'SUBSYSTEM=="usb", ATTR{idVendor}=="20d1", ATTR{idProduct}=="7009", MODE="0666"
SUBSYSTEM=="usb", ATTR{idVendor}=="2d37", ATTR{idProduct}=="81f7", MODE="0666"' | sudo tee /etc/udev/rules.d/99-printerhub.rules
sudo udevadm control --reload-rules

# systemd services
sudo cp /opt/printer-hub/systemd/printer-hub.service /etc/systemd/system/
sudo cp /opt/printer-hub/systemd/printer-hub-wifi.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable printer-hub.service printer-hub-wifi.service

# Disable wait-online to avoid boot hang
sudo systemctl disable systemd-networkd-wait-online.service 2>/dev/null || true
sudo systemctl mask systemd-networkd-wait-online.service 2>/dev/null || true

touch "$SENTINEL"
echo "=== Firstrun done. Reboot to start services. ==="
sudo reboot
