import asyncio
import logging
import signal

from . import config, panel
from .athletes import Hub
from .home import Home


async def run() -> None:
    options = config.load_options()
    hub = Hub(options, config.DATA_DIR, Home.from_env(), config.Supervisor.from_env())
    await hub.start()
    runner = await panel.start(hub)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass
    await stop.wait()
    logging.info("Stopping")
    await runner.cleanup()
    await hub.stop()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # don't log request URLs (they contain the bot token)
    asyncio.run(run())


if __name__ == "__main__":
    main()
