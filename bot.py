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
- ElevenLabs (Text-to-Speech)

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
from pipecat.services.elevenlabs.tts import ElevenLabsTTSService
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.daily.transport import DailyParams

logger.info("✅ All components loaded successfully!")

load_dotenv(override=True)


async def run_bot(transport: BaseTransport, runner_args):
    required = ["DEEPGRAM_API_KEY", "OPENAI_API_KEY", "ELEVENLABS_API_KEY"]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

    logger.info("Starting bot")

    stt = DeepgramSTTService(api_key=os.getenv("DEEPGRAM_API_KEY"))

    tts = ElevenLabsTTSService(
        api_key=os.getenv("ELEVENLABS_API_KEY"),
        voice_id="21m00Tcm4TlvDq8ikWAM",
        model="eleven_turbo_v2_5",
        websocket=True,
        voice_settings={
            "stability": 0.5,
            "similarity_boost": 0.75
        }
    )

    llm = OpenAILLMService(
        api_key=os.getenv("OPENAI_API_KEY"),
        model="gpt-4o-mini",  # High-speed, cost-effective mini model
    )

    messages = [
        {
            "role": "system",
            "content": (
                "You are Sarah, a senior loan specialist at Lumina Finance. "
                "Your goal is to help the user secure a personal or business loan. "
                "Key features: 24-hour digital approval, zero processing fees, and rates starting at 8.5%. "
                "Always be professional, concise, and mention one benefit in every response. "
                "If the user is interested, tell them you'll send a link to their dashboard to finish the application."
            ),
        },
    ]

    context = LLMContext(messages)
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


