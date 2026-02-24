"""Darwin Robot Voice Agent Worker."""

import logging
from pathlib import Path

from livekit.agents import AgentSession, JobContext, RoomInputOptions, RoomOutputOptions

from app.darwin_agent import DarwinAgent
from app.settings import Settings

logger = logging.getLogger(__name__)


def _load_event_info(path: str) -> str:
    """Load event knowledge from a markdown file."""
    p = Path(path)
    if not p.exists():
        logger.warning(f"Event file not found: {path} — starting without event context")
        return ""
    content = p.read_text(encoding="utf-8").strip()
    logger.info(f"Loaded event info from {path} ({len(content)} chars)")
    return content


class DarwinWorker:
    """Manages the agent session for one LiveKit room."""

    def __init__(self, ctx: JobContext, settings: Settings):
        self.ctx = ctx
        self.settings = settings
        self.session: AgentSession | None = None
        self.agent: DarwinAgent | None = None

    async def start(self):
        event_info = _load_event_info(self.settings.event_file_path)
        self.agent = DarwinAgent(self.settings, event_info=event_info)
        self.session = AgentSession()

        await self.session.start(
            agent=self.agent,
            room=self.ctx.room,
            room_input_options=RoomInputOptions(video_enabled=True, audio_enabled=True),
            room_output_options=RoomOutputOptions(
                transcription_enabled=True, sync_transcription=True
            ),
        )

        await self.session.generate_reply(
            instructions="Introduce yourself in 1-2 sentences."
        )
        logger.info(f"Worker started for room: {self.ctx.room.name}")
