FROM dailyco/pipecat-base:latest

# 1. Install ffmpeg (Required for audio processing, prevents mid-call crashes)
USER root
RUN apt-get update && apt-get install -y ffmpeg && rm -rf /var/lib/apt/lists/*

ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy

RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-dev

COPY bot.py tools.py ./

# Use base image default CMD - it runs app.py which exposes /readyz, /livez, /bot
# and loads our bot() when Pipecat Cloud starts a session. Do not override CMD.
#
# Before push: ensure secret_set (pcc-deploy.toml) has:
#   DEEPGRAM_API_KEY, OPENAI_API_KEY, CARTESIA_API_KEY, SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY