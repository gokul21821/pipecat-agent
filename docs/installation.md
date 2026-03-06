This guide provides a comprehensive, step-by-step walkthrough for building an AI Voice agent using **Pipecat**, **Supabase (pgvector)**, and **Daily**.

---

# 🛠️ Prerequisites & Architecture

- **Orchestration:** Pipecat   
- **Speech-to-Text (STT):** Deepgram Nova-2   
- **Large Language Model (LLM):** OpenAI GPT-4o mini   
- **Text-to-Speech (TTS):** Cartesia Sonic   
- **Database/RAG:** Supabase with `pgvector`   
- **Transport:** Daily (WebRTC)

---

# 🏗️ Step 1: Account Setup & API Keys

You will need to create accounts and gather API keys for the following services:

For OpenAI, Deepgram, Cartesia, elevenlabs.

- Login -> Get the API key -> No other things need to be set

**OpenAI:** https://openai.com/ For GPT-4o mini and text embeddings. 
- Hover login, select API platform

**Deepgram:** https://deepgram.com/ For high-speed transcription. 

**Cartesia:** https://cartesia.ai/sonic For ultra-low latency voice generation.   

**ElevenLabs**:
- Log in
- Create API and set permissions (TTS, and other permissions if required)
  
## Daily:

**Pipecat Cloud**

- Go to [https://www.daily.co/](https://www.daily.co/)
- Hover sign up and select pipecat cloud
- Create workspace
- Create API keys

Daily Rooms (Optional implementation only set up in local for now since pipecat cloud handles daily WebRTC)

- Go to [https://www.daily.co/](https://www.daily.co/)
- Hover sign up and select pipecat cloud
- Create Project.
- Create API key


**Supabase:** To host your guest records and vector knowledge base.
- Create account.
- In the sidebar select Extensions -> search vector -> Enable it. 
- Select Project
- Go to Legacy anon, service_role API keys.
- copy the service role key
- In project page click connect at header, and copy the project URL.

**Docker and docker hub**
- Go to https://www.docker.com/get-started/
- Create account.
- in docker dashboard, in the sidebar select settings, in the dropdown select personal access tokens(PAT).
- Generate PAT, Copy it.


---

## 💻 Step 2: Local Environment Setup

Use **WSL (Ubuntu)** on Windows or the **Native Terminal** on macOS.

**Windows:**
- in powershell as admin
- wsl --install 
- mkdir project
- cd project
- Then follow from 2. Project Initialization

### 1. Install `uv` (Fast Python Package Manager)

```bash
# macOS/Linux/WSL
curl -LsSf https://astral.sh/uv/install.sh | sh

```

### 2. Project Initialization

```bash
mkdir sarah-voice-agent && cd sarah-voice-agent
uv init
uv add pipecat-ai[daily,openai,deepgram,cartesia,elevenlabs,silero]
uv add supabase openai loguru python-dotenv

```

### 3. Environment Variables (`.env`)

Create a `.env` file in the root directory:

```env
OPENAI_API_KEY=your_key
DEEPGRAM_API_KEY=your_key
CARTESIA_API_KEY=your_key
ELEVENLABS_API_KEY=sk_ba83d1476366cbfd6140f0b27744c0fbdfdd71948aa05757
SUPABASE_URL=your_project_url
SUPABASE_SERVICE_ROLE_KEY=your_service_role_key
DAILY_API_KEY=9192b7c91e7910aaa11a2fcd604addf260912a3365badf785634d17031b3325b


```

---

## 🗄️ Step 3: Supabase & RAG Setup

To enable "Sarah" to answer hotel questions accurately, you must set up the vector database. 

### 1. Enable Vector Extensions

Run this in the Supabase SQL Editor:

```sql
-- Table for Hotel Knowledge
CREATE TABLE knowledge_base (
  id BIGSERIAL PRIMARY KEY,
  content TEXT,
  embedding VECTOR(1536) -- Matches OpenAI text-embedding-3-small
);

-- Table for Guest Bookings
CREATE TABLE guests (
  id BIGSERIAL PRIMARY KEY,
  name TEXT,
  trip_duration_days INT,
  booking_status TEXT DEFAULT 'confirmed'
);

```

### 2. Ingest Data (RAG)

 `ingest.py` to push your hotel details to the database. 
- create a text document.
- write any points and leave one line to start the next point for different row entries.
- then run the command 

```python
uv run ingest_knowledge.py --file new_data.txt

```

---

## 🤖 Step 4: The Voice Agent (`bot.py`) (For local run details, view local_development.md file )

This script handles the real-time pipeline. 

### Key Logic Components:

* 
**Function Calling:** The LLM triggers `register_guest` or `fetch_guest_details` to interact with Supabase. 

* 
**RAG Search:** When asked about amenities, the bot calls `search_travel_guide` to query the vector database. 

- **Pipeline Setup:**

```python
pipeline = Pipeline([
    transport.input(),
    stt,
    user_aggregator,
    llm,
    tts,
    transport.output(),
    assistant_aggregator
])

```
```python
uv run bot.py
```
---

## 🐳 Step 5: Deployment:
- Download docker in desktop
- login to docker and pipecat using CLI
- for pipecat a link will appear  click the link to authenticate, type the code.
- secrets command will create secrets in the pipecat cloud.
```
uv sync
docker login -u <username>
uv run pipecat cloud auth login
uv run pipecat cloud secrets set quickstart-secrets --file .env
uv run pipecat cloud secrets image-pull-secret dockerhub-access
uv run pipecat cloud docker build-push
uv run pipecat cloud deploy
```

---

## 📊 Step 6: Benchmarking & Reporting

Once sessions are complete, the frontend generates a JSON report. Use the `aggregator.py` script to create a final performance document. 

Understanding the Metrics: 

* 
**LLM TTFB (~611ms):** Speed of the "brain" responding. 

* 
**E2E Latency (~1408ms):** Total time from user finishing speech to bot starting. 

* 
**Warm vs. Cold Starts:** Keeping a warm agent is significantly faster for orchestration. 

---

## 🚀 Final Step: Launching

1. **Local Dev:** `uv run bot.py`
2. **Connect:** Open your browser/frontend and start speaking.

**Analyze:** Download the JSON after the call to verify cost and latency. 

**Next Step:** Would you like me to provide the specific **SQL function code** for the `match_knowledge` RPC so your RAG searches work perfectly?