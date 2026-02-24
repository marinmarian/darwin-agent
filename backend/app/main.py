"""Darwin Robot Voice Agent — entry point."""

import logging

from dotenv import find_dotenv, load_dotenv
from livekit.agents import AutoSubscribe, JobContext, WorkerOptions, cli

from app.settings import Settings

load_dotenv(find_dotenv(usecwd=True))
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("darwin-agent")


async def entrypoint(ctx: JobContext):
    from app.darwin_worker import DarwinWorker

    logger.info(f"New room: {ctx.room.name}")
    await ctx.connect(auto_subscribe=AutoSubscribe.SUBSCRIBE_ALL)

    settings = Settings()
    worker = DarwinWorker(ctx, settings)
    await worker.start()


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
