---

# 🛠️ Prerequisites & Architecture

- **Orchestration:** Pipecat   
- **Speech-to-Text (STT):** Deepgram Nova-2   
- **Large Language Model (LLM):** OpenAI GPT-4o mini   
- **Text-to-Speech (TTS):** Cartesia Sonic   
- **Database/RAG:** Supabase with `pgvector`   
- **Transport:** Daily (WebRTC)

---

# Important
**the default bot.py in the repo is the sample agent**
**It uses elevenlabs**
**This has a simple voice agent to get you started.**
**The docs/Cartesia.md has the code for function calls + RAG + Cartesia**
**For ease of use put both Cartesia and elevenlabs API key in .env**


# 🏗️ Step 1: Account Setup & API Keys

You will need to create accounts and gather API keys for the following services:

**For OpenAI, Deepgram, Cartesia, elevenlabs.**

- Login -> Get the API key -> No other things need to be set

**OpenAI:** https://openai.com/ For GPT-4o mini and text embeddings. 
- Hover login, select API platform

**Deepgram:** https://deepgram.com/ 

**Cartesia:** https://cartesia.ai/sonic  

**ElevenLabs**:
- Log in
- Create API and set permissions (TTS, and other permissions if required)
  
## Daily (Optional):

**Pipecat Cloud**

- Go to [https://www.daily.co/](https://www.daily.co/)
- Hover sign up and select pipecat cloud
- Create workspace
- Create API keys

Daily Rooms (Optional for local) 
- Go to [https://www.daily.co/](https://www.daily.co/)
- Hover sign up and select pipecat cloud
- Create Project.
- Create API key

**Docker and docker hub**
- Go to https://www.docker.com/get-started/
- Create account.
- In docker dashboard, in the sidebar select settings, in the dropdown select personal access tokens(PAT).
- Generate PAT, Copy it.


**Supabase:** (optional for local)
- Create account.
- In the sidebar select Extensions -> search vector -> Enable it. 
- Select Project
- Go to Legacy anon, service_role API keys.
- copy the service role key
- In project page click connect at header, and copy the project URL.


---

## 💻 Step 2: Local Environment Setup

Use **WSL (Ubuntu)** on Windows or the **Native Terminal** on macOS.

**Windows:**
- in powershell as admin
- wsl --install 
- mkdir project
- cd project

### 1. Install `uv` (Fast Python Package Manager)

```bash
# macOS/Linux/WSL
curl -LsSf https://astral.sh/uv/install.sh | sh

```

# Go to docs/local_development.md
