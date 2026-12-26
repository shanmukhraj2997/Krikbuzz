"""Standalone async commentary worker entrypoint (used by Docker Compose 'worker' service)."""

import asyncio
import logging
import signal

from app.ai.commentary_service import commentary_service
from app.core.redis_client import redis_manager
from app.database.session import AsyncSessionLocal

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


async def main() -> None:
    await redis_manager.connect()
    commentary_service.start(AsyncSessionLocal)
    logger.info("Standalone Krikbuzz commentary worker started.")

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    try:
        await stop_event.wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        await commentary_service.stop()
        await redis_manager.close()
        logger.info("Commentary worker stopped.")


if __name__ == "__main__":
    asyncio.run(main())
