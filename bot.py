"""
Telegram bot entry point. Runs services.telegram_bot.
"""
from services.telegram_bot import main

if __name__ == "__main__":
    import logging
    logging.basicConfig(
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        level=logging.INFO,
    )
    main()
