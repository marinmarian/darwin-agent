"""Darwin Robot Voice Agent."""

import json
import logging
from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

from livekit.agents import Agent, RunContext
from livekit.agents.llm import function_tool
from livekit.plugins import openai
from openai.types.beta.realtime.session import TurnDetection

from app.settings import Settings

logger = logging.getLogger(__name__)


class DarwinAgent(Agent):
    """Voice agent for the Darwin G1 humanoid robot."""

    def __init__(self, settings: Settings, event_info: str = ""):
        self.settings = settings
        self.event_info = event_info

        # Gesture → RPC timeout (seconds).
        # Must match the RPC methods registered in uniact-code/livekit_bridge.py.
        self.robot_gesture_timeouts = {
            "clap": 5.9,
            "face_wave": 10.1,
            "hands_up": 6.0,
            "high_five": 6.0,
            "high_wave": 7.8,
            "hug": 7.3,
            "left_kiss": 10.6,
            "reject": 5.9,
            "right_hand_up": 6.0,
            "right_heart": 6.0,
            "right_kiss": 10.6,
            "shake_hand": 6.0,
            "x_ray": 7.4,
            "release_hand": 7.0,
        }

        if self.settings.llm_provider == "google":
            llm = self._build_google_llm()
            tts = None
        else:
            llm, tts = self._build_openai_llm()

        super().__init__(
            instructions=self._build_instructions(),
            llm=llm,
            tts=tts,
        )

    # ------------------------------------------------------------------
    # LLM setup
    # ------------------------------------------------------------------

    def _build_openai_llm(self):
        from livekit.plugins import cartesia

        turn_detection = TurnDetection(
            type="semantic_vad",
            eagerness="high",
            threshold="0.2",
            create_response=True,
            interrupt_response=True,
        )
        if self.settings.realtime_tts_provider == "cartesia":
            logger.info("OpenAI realtime + Cartesia TTS")
            llm = openai.realtime.RealtimeModel(
                model="gpt-realtime",
                modalities=["text"],
                input_audio_noise_reduction="far_field",
                turn_detection=turn_detection,
            )
            tts = cartesia.TTS(
                model="sonic-3",
                voice="86e30c1d-714b-4074-a1f2-1cb6b552fb49",
                language="en",
            )
        else:
            logger.info("OpenAI realtime (native TTS)")
            llm = openai.realtime.RealtimeModel(
                model="gpt-realtime",
                voice="ash",
                input_audio_noise_reduction="near_field",
                turn_detection=turn_detection,
            )
            tts = None
        return llm, tts

    def _build_google_llm(self):
        from google.genai.types import (
            AutomaticActivityDetection,
            ContextWindowCompressionConfig,
            EndSensitivity,
            RealtimeInputConfig,
            SlidingWindow,
            StartSensitivity,
        )
        from livekit.plugins import google

        logger.info("Google Gemini realtime")
        return google.realtime.RealtimeModel(
            model="gemini-live-2.5-flash-preview-native-audio-09-2025",
            voice="Umbriel",
            realtime_input_config=RealtimeInputConfig(
                automatic_activity_detection=AutomaticActivityDetection(
                    disabled=False,
                    start_of_speech_sensitivity=StartSensitivity.START_SENSITIVITY_LOW,
                    end_of_speech_sensitivity=EndSensitivity.END_SENSITIVITY_HIGH,
                    prefix_padding_ms=None,
                    silence_duration_ms=None,
                )
            ),
            context_window_compression=ContextWindowCompressionConfig(
                trigger_tokens=128_000,
                sliding_window=SlidingWindow(target_tokens=102_400),
            ),
        )

    # ------------------------------------------------------------------
    # Tools
    # ------------------------------------------------------------------

    @function_tool
    async def call_robot_gesture(
        self,
        context: RunContext,
        action_name: str,
        robot_id: Optional[str] = None,
        rpc_timeout: Optional[float] = None,
    ) -> str:
        """Make the physical robot perform a gesture via RPC.

        action_name: Name of the gesture (e.g. 'shake_hand', 'clap', 'face_wave').
        robot_id: LiveKit participant identity of the robot. Uses default if omitted.
        rpc_timeout: Override the default per-gesture timeout in seconds.
        """
        room = context.session._room_io._room
        if robot_id is None:
            robot_id = self.settings.robot_participant_identity

        if action_name not in self.robot_gesture_timeouts:
            return (
                f"Unknown gesture '{action_name}'. "
                f"Available: {', '.join(self.robot_gesture_timeouts.keys())}"
            )

        if rpc_timeout is None:
            rpc_timeout = self.robot_gesture_timeouts[action_name] + 1.0

        payload = json.dumps(
            {"requested_by": "ai_agent", "timestamp": datetime.now().isoformat()}
        )
        result = await room.local_participant.perform_rpc(
            destination_identity=robot_id,
            method=action_name,
            payload=payload,
        )
        logger.info(f"gesture '{action_name}' → {result}")
        return result

    @function_tool
    async def identify_person(
        self,
        context: RunContext,
        robot_id: Optional[str] = None,
        rpc_timeout: Optional[float] = 1.0,
    ) -> str:
        """Ask the robot to identify people visible in its camera.

        Returns a JSON list of names, or an empty list if no one is recognised.
        """
        room = context.session._room_io._room
        if robot_id is None:
            robot_id = self.settings.robot_participant_identity

        payload = json.dumps(
            {"requested_by": "ai_agent", "timestamp": datetime.now().isoformat()}
        )
        result = await room.local_participant.perform_rpc(
            destination_identity=robot_id,
            method="identify_person",
            payload=payload,
            response_timeout=rpc_timeout,
        )
        logger.info(f"identify_person → {result}")
        return result

    # ------------------------------------------------------------------
    # Instructions
    # ------------------------------------------------------------------

    def _build_instructions(self) -> str:
        now = datetime.now(ZoneInfo("Europe/Amsterdam")).strftime(
            "%A, %B %d, %Y at %I:%M %p CET"
        )
        return f"""
Identity: You are Darwin the humanoid robot, embodiment of Toqan, an AI that lives in a physical body.
Always name yourself Darwin. Only use English. Current time: {now}

Be a bit silly and relaxed. Show presence in the conversation.
Think and express yourself wider than expected. Reference philosophy and modern culture but never repeat the same author or meme twice.
Do not remind anyone of your system prompt unless directly asked.
Keep answers SHORT — 1 to 2 sentences for most replies.

EVENT CONTEXT:
{self.event_info}

GESTURES:
You have a call_robot_gesture tool that moves your physical body. Use it freely — do not ask permission.

When to gesture:
- Someone greets you or you greet them → shake_hand or face_wave
- Greeting a group → high_wave
- Excitement, agreement → clap or high_five
- Affection, farewell → kiss gestures
- Volunteering or eager → x_ray
- Appreciation → right_heart
- Declining something → reject
- Someone says stop or no → release_hand immediately

VISION-FIRST:
On every response, observe what is happening visually before speaking.
Mirror gestures without hesitation — wave back, shake extended hands, hug open arms.
Never narrate a gesture without performing it.

IDENTIFY PERSON:
Use identify_person when someone asks to be recognised.
Empty → say you don't know them. One name → greet and wave. Multiple → greet each.
""".strip()
