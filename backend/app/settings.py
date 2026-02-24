"""Settings for the Darwin Robot Voice Agent."""

from typing import Literal, Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # LiveKit
    livekit_url: str = Field(default="wss://localhost:7880")
    livekit_api_key: str = Field(default="dummy_key")
    livekit_api_secret: str = Field(default="dummy_secret")

    # OpenAI
    openai_api_key: str = Field(default="")

    # LLM provider: "openai" or "google"
    llm_provider: Literal["openai", "google"] = Field(default="openai")

    # TTS for OpenAI realtime: "native" or "cartesia"
    realtime_tts_provider: Literal["native", "cartesia"] = Field(default="native")
    cartesia_api_key: str = Field(default="")

    # Google (optional, only needed if llm_provider=google)
    google_cloud_project: Optional[str] = Field(default=None)
    google_cloud_location: Optional[str] = Field(default=None)

    # Robot
    robot_participant_identity: str = Field(default="robot123987")

    # Event knowledge file (relative to cwd when starting the agent)
    event_file_path: str = Field(default="event.md")

    model_config = {"extra": "ignore", "env_file_encoding": "utf-8", "case_sensitive": False}
