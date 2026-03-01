"""
Main orchestrator: start Telegram bot (and optionally web portal).
WiFi is applied by printer-hub-wifi.service from config or wifi.txt.
This service runs the bots. AP mode / captive portal can be added later as separate units.
"""
import logging
import sys
import threading

logging.basicConfig(format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)


def run_telegram_bot() -> None:
    from services.telegram_bot import main
    main()


def main() -> None:
    logger.info("PrinterHub orchestrator starting.")
    # For now we only run the Telegram bot. Web portal runs separately when in AP mode.
    run_telegram_bot()
    sys.exit(0)


if __name__ == "__main__":
    main()
