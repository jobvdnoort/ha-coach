import logging

from . import config
from .bot import CoachBot
from .storage import Store


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # don't log request URLs (they contain the bot token)
    cfg = config.load()
    store = Store(config.DATA_DIR)
    app = CoachBot(cfg, store).build()
    if not cfg.telegram_chat_id:
        logging.info("No telegram_chat_id set: send the bot a message to get your chat id.")
    app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
