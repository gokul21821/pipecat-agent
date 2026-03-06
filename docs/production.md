---
## 🐳 Deployment:
- Download docker in desktop
- login to docker and pipecat using CLI
- for pipecat a link will appear  click the link to authenticate, type the code.
- secrets command will create secrets in the pipecat cloud.
```

docker login -u <username>
uv run pipecat cloud auth login
uv run pipecat cloud secrets set quickstart-secrets --file .env
uv run pipecat cloud secrets image-pull-secret dockerhub-access
uv run pipecat cloud docker build-push
uv run pipecat cloud deploy
```
You can test the cloud agent by going to:
pipecat cloud dashboard -> select agent -> Sandbox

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









---