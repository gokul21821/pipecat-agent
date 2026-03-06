After following the docs/installation.md.


### 1. Environment Variables (`.env`)

Create a `.env` file in the root directory:
```env
OPENAI_API_KEY=
DEEPGRAM_API_KEY=
ELEVENLABS_API_KEY=

```
### 2. Project Initialization

```bash
mkdir voice-agent && cd voice-agent
uv sync
uv run bot.py
```

1. Go to localhost:7860
2. Click connect in top right.
3. The agent will connect and start talking.



