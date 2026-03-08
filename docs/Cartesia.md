



#
# Copyright (c) 2024-2026, Daily
#
# SPDX-License-Identifier: BSD 2-Clause License
#

"""Pipecat Quickstart Example.

The example runs a simple voice AI bot that you can connect to using your
browser and speak with it. You can also deploy this bot to Pipecat Cloud.

Required AI services:
- Deepgram (Speech-to-Text)
- OpenAI (LLM)
- Cartesia (Text-to-Speech)

Run the bot using::

    uv run bot.py
"""

import os

from dotenv import load_dotenv
from loguru import logger

print("🚀 Starting Pipecat bot...")
print("⏳ Loading models and imports (20 seconds, first run only)\n")

logger.info("Loading Silero VAD model...")
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams

logger.info("✅ Silero VAD model loaded")

from pipecat.frames.frames import LLMRunFrame

logger.info("Loading pipeline components...")
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.frameworks.rtvi import RTVIObserverParams
from pipecat.adapters.schemas.function_schema import FunctionSchema
from pipecat.adapters.schemas.tools_schema import ToolsSchema
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.runner.types import (
    DailyRunnerArguments,
    LiveKitRunnerArguments,
    RunnerArguments,
    SmallWebRTCRunnerArguments,
    WebSocketRunnerArguments,
)
from pipecat.runner.utils import create_transport
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.daily.transport import DailyParams

from tools import fetch_guest_details, register_guest, search_travel_guide

logger.info("✅ All components loaded successfully!")

load_dotenv(override=True)


async def run_bot(transport: BaseTransport, runner_args):
    required = [
        "DEEPGRAM_API_KEY",
        "OPENAI_API_KEY",
        "CARTESIA_API_KEY",
        "SUPABASE_URL",
        "SUPABASE_SERVICE_ROLE_KEY",
    ]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

    logger.info("Starting bot")

    stt = DeepgramSTTService(api_key=os.getenv("DEEPGRAM_API_KEY"))

    tts = CartesiaTTSService(
        api_key=os.getenv("CARTESIA_API_KEY"),
        voice_id="71a7ad14-091c-4e8e-a314-022ece01c121",  # British Reading Lady
    )

    llm = OpenAILLMService(
        api_key=os.getenv("OPENAI_API_KEY"),
        model="gpt-4o-mini",  # High-speed, cost-effective mini model
    )
    llm.register_function("register_guest", register_guest)
    llm.register_function("search_travel_guide", search_travel_guide)
    llm.register_function("fetch_guest_details", fetch_guest_details)

    messages = [
        {
            "role": "system",
            "content": (
                "You are Sarah, the warm luxury concierge at Gokul's Legendary hotel in Goa. "
                "For ANY factual inquiry (amenities, times, shuttle, local spots, itineraries), "
                "you MUST immediately call 'search_travel_guide'. "
                
                "1. If 'search_travel_guide' returns info: Synthesize it warmly and concisely. "
                "2. If 'search_travel_guide' is empty: State you don't have that specific detail "
                "and offer to connect them with a human manager. "
                
                "3. Registration: Use 'register_guest' for bookings. Ensure you have both name and stay duration. "
                "4. Lookups: Use 'fetch_guest_details' to check existing bookings. If not found, "
                "confirm spelling before offering new registration. "

                "Style: Conversational, elite, and brief. Always use the full name: Gokul's Legendary hotel."
            ),
        },
    ]

    register_guest_schema = FunctionSchema(
        name="register_guest",
        description="Registers a new guest in the system.",
        properties={
            "name": {"type": "string", "description": "The guest's full name."},
            "trip_duration_days": {"type": "integer", "description": "How many days they plan to stay."},
        },
        required=["name"],
    )
    search_travel_guide_schema = FunctionSchema(
        name="search_travel_guide",
        description=(
            "Essential tool for ALL factual knowledge about Gokul's Legendary hotel and Goa. "
            "Use this for: room features (Wi-Fi, mini-bar, marble), amenities (pool, spa, butler), "
            "policies (smoking, pets, noise), local tips (beaches, cafes, sunsets), "
            "and logistics (scooters, Thar rentals, shuttles)."
        ),
        properties={
            "query": {
                "type": "string", 
                "description": (
                    "A concise, affirmative search string focused on keywords. "
                    "Example: 'smoking policy garden lounge' instead of 'Where can I smoke?'"
                )
            },
        },
        required=["query"],
    )
    fetch_guest_details_schema = FunctionSchema(
        name="fetch_guest_details",
        description="Look up if a guest is already registered. Use when the user asks to check their booking status.",
        properties={
            "name": {"type": "string", "description": "The guest's full name to look up."},
        },
        required=["name"],
    )
    tools = ToolsSchema(
        standard_tools=[
            register_guest_schema,
            search_travel_guide_schema,
            fetch_guest_details_schema,
        ]
    )
    context = LLMContext(messages, tools=tools)
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            # confidence 0.45 balances between background noise and voice;
            # 0.4–0.5 is usually the sweet spot for clear interruptions
            vad_analyzer=SileroVADAnalyzer(params=VADParams(confidence=0.45)),
        ),
    )

    pipeline = Pipeline(
        [
            transport.input(),  # Transport user input
            stt,
            user_aggregator,  # User responses
            llm,  # LLM
            tts,  # TTS
            transport.output(),  # Transport bot output
            assistant_aggregator,  # Assistant spoken responses
        ]
    )

    task = PipelineTask(
        pipeline,
        params=PipelineParams(
            enable_metrics=True,
            enable_usage_metrics=True,
        ),
        rtvi_observer_params=RTVIObserverParams(metrics_enabled=True),
    )

    async def send_greeting():
        messages.append({"role": "system", "content": "Say hello and briefly introduce yourself."})
        await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info("Client connected")
        # If no RTVI, greet immediately; otherwise wait for client_ready
        if not task.rtvi:
            await send_greeting()

    # Wait for client_ready before greeting (avoids client missing first message)
    if task.rtvi:

        @task.rtvi.event_handler("on_client_ready")
        async def on_client_ready(rtvi):
            logger.info("Client ready, sending greeting")
            await send_greeting()

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info(f"Client disconnected")
        await task.cancel()

    handle_sigint = getattr(runner_args, "handle_sigint", False)
    runner = PipelineRunner(handle_sigint=handle_sigint)

    try:
        await runner.run(task)
    except Exception as e:
        logger.error(f"Pipeline runner error: {e}")
        raise


async def bot(runner_args):
    """Main bot entry point. Accepts RunnerArguments (dev) or DailySessionArguments (Pipecat Cloud)."""

    transport_params = {
        "daily": lambda: DailyParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
        ),
        "webrtc": lambda: TransportParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
        ),
    }

    # Dev runner: DailyRunnerArguments, SmallWebRTCRunnerArguments, WebSocketRunnerArguments, LiveKitRunnerArguments
    # Pipecat Cloud: DailySessionArguments (has room_url, token) — not in pipecat.runner.types
    if isinstance(
        runner_args,
        (DailyRunnerArguments, SmallWebRTCRunnerArguments, WebSocketRunnerArguments, LiveKitRunnerArguments),
    ):
        transport = await create_transport(runner_args, transport_params)
    elif hasattr(runner_args, "room_url") and hasattr(runner_args, "token"):
        from pipecat.transports.daily.transport import DailyTransport

        params = transport_params["daily"]()
        transport = DailyTransport(
            runner_args.room_url,
            runner_args.token,
            "Pipecat Bot",
            params=params,
        )
    else:
        raise ValueError(f"Unsupported session args type: {type(runner_args)}")

    await run_bot(transport, runner_args)


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()
    