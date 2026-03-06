# Benchmark Metrics: Calculation & Data Flow

How each metric is produced in the frontend, stored in the benchmark JSON, and used by the report aggregator.

---

## Data flow

1. **Frontend** (`voicebot-dashboard` → `useVoiceCall.ts`): During a call, the client receives RTVI app-messages over Daily and records timestamps/state. A 1-second timer updates session duration.
2. **JSON export**: When the user leaves the call, `downloadBenchmarkReport()` runs. It takes current `CallState`, computes P50/P95 where needed, and triggers a browser download of `benchmark_report_<timestamp>.json`.
3. **Aggregator** (`generate_report.py`): Reads all `*.json` in a folder, merges arrays/counters, then computes cross-session percentiles and costs for the final markdown report.

---

## Session & identifiers

| Metric | Source | How it's generated | JSON field | Aggregator use |
|--------|--------|--------------------|------------|----------------|
| **Session ID** | Session-broker | Returned from `POST /api/start` as `sessionId` (or from Pipecat Cloud). Stored in state. | `sessionId` | Not used |
| **Session start/end** | Client | `sessionStartTime`: set when `/api/start` returns. `sessionEndTime`: `Date.now()` when building the report. | `sessionStartTime`, `sessionEndTime` | Not used |
| **Session duration** | Client | Timer runs every 1s while connected; `duration` (seconds) is stored. Written as `sessionDurationSec` in report. | `sessionDurationSec` | Summed → "Total Audio Processed" (minutes); used for STT cost |
| **Turn count** | Client | Number of E2E turn latencies recorded (= number of `bot-started-speaking` events after a `user-stopped-speaking`). | `turnCount`, `turnLatenciesMs.length` | Summed for "Total Conversation Turns" |

---

## Latency (client-side)

| Metric | Source | How it's generated | JSON field | Aggregator use |
|--------|--------|--------------------|------------|----------------|
| **End-to-end (turn) latency** | RTVI | On `user-stopped-speaking`, store `performance.now()`. On next `bot-started-speaking`, compute `now - userStopTs` (ms), append to `turnLatencies`. | `turnLatenciesMs` | All values merged → P50/P95 "End-to-End Latency" |
| **P50 / P95 (E2E)** | Client | Linear interpolation on sorted `turnLatencies` at 50th and 95th percentile. | `p50Ms`, `p95Ms` | Not used (aggregator recomputes from raw array) |
| **Playback latency** | Client | On `bot-started-speaking`, store `performance.now()` in `botStartTsRef`. When the hidden `<audio>` fires `onplaying`, compute `now - botStartTsRef` (ms), append to `playbackLatenciesMs`. | `playbackLatenciesMs`, `playbackLatencyP50Ms`, `playbackLatencyP95Ms` | Not used in current report |

---

## Infrastructure timings (client-side)

| Metric | Source | How it's generated | JSON field | Aggregator use |
|--------|--------|--------------------|------------|----------------|
| **Orchestration time** | Client | `performance.now()` before `fetch("/api/start")`, again after response. Difference (ms) = time to get room URL + token. | `orchestrationTimeMs` | Each session’s value collected; ≥5000 ms → "Cold", <5000 ms → "Warm"; averages and speedup in report |
| **Connection establishment** | Daily | `performance.now()` when `callFrame.join()` is called; clear when `joined-meeting` fires. Difference (ms). | `connectionEstablishmentMs` | Not used |

---

## Usage & server-side metrics (from Pipecat RTVI)

Pipecat sends RTVI app-messages with `label: "rtvi-ai"`, `type: "metrics"`, and a `data` payload. The client parses it with `extractUsageAndTtfb(data)` and accumulates into state.

| Metric | Source | How it's generated | JSON field | Aggregator use |
|--------|--------|--------------------|------------|----------------|
| **LLM prompt tokens** | Pipecat metrics | From `data.prompt_tokens` or `data.tokens[].prompt_tokens` (or nested `value`/`usage`). Summed per message. | `usage.promptTokens` | Summed → prompt cost |
| **LLM completion tokens** | Pipecat metrics | From `data.completion_tokens` or `data.tokens[].completion_tokens`. Summed. | `usage.completionTokens` | Summed → completion cost |
| **LLM total tokens** | Pipecat metrics | Sum of prompt + completion, or `data.tokens[].total_tokens`. | `usage.llmTokens` | Not used for cost (prompt/completion used instead) |
| **TTS characters** | Pipecat metrics | From `data.tts_characters` or `data.characters[]` (numeric or `value`/`characters`). Summed. | `usage.ttsChars` | Summed → TTS cost |
| **STT minutes** | Not from Pipecat | Frontend keeps `usage.sttMinutes` at 0 (Pipecat does not expose STT usage). | `usage.sttMinutes` | Ignored; STT minutes = sum(sessionDurationSec)/60, STT cost from that |

---

## TTFB & processing (from Pipecat RTVI metrics)

Same RTVI `type: "metrics"` payload. Values can be in seconds (if &lt; 20, multiplied by 1000). Provider is inferred from `processor` / `model` (e.g. "elevenlabs" → TTS).

| Metric | Source | How it's generated | JSON field | Aggregator use |
|--------|--------|--------------------|------------|----------------|
| **LLM TTFB** | Pipecat `data.ttfb` / top-level | Items whose provider string does not include "tts", "cartesia", "elevenlabs" → LLM. `value` (s or ms) converted to ms, appended. | `ttfbMetrics.llm` | All merged → P50/P95 "LLM TTFB" |
| **TTS TTFB** | Pipecat `data.ttfb` | Provider includes "tts"/"cartesia"/"elevenlabs" → TTS. Same conversion. | `ttfbMetrics.tts` | All merged → P50/P95 "TTS TTFB" |
| **LLM processing** | Pipecat `data.processing` | Provider not TTS → LLM. `value` (s or ms) → ms, appended. | `processingMetrics.llm` | All merged → P50/P95 "LLM Total Generation Time" |
| **TTS processing** | Pipecat `data.processing` | Provider is TTS → TTS. Same. | `processingMetrics.tts` | All merged → P50/P95 "TTS Total Audio Prep Time" |

Per-session P50/P95 for these are computed in the frontend and stored (e.g. `llmTtfbP50Ms`); the aggregator recomputes from the raw arrays across all sessions.

---

## Percentile calculation

- **Frontend** (`useVoiceCall.ts`): Sort array, index `(p/100)*(length-1)`, linear interpolation between adjacent values.
- **Aggregator** (`generate_report.py`): `calculate_percentile(data, p)` — filter out 0/None, sort, same linear interpolation. Used for E2E, LLM TTFB, TTS TTFB, LLM processing, TTS processing.

---

## Cost (aggregator only)

All costs are computed in `generate_report.py` from summed usage:

- **LLM**: `(promptTokens/1e6)*COST_PROMPT_1M + (completionTokens/1e6)*COST_COMPLETION_1M`
- **TTS**: `(ttsChars/10000)*COST_PER_10K_CHARS`
- **STT**: `(sum(sessionDurationSec)/60)*COST_PER_STT_MIN` (STT minutes are estimated from session duration; Pipecat does not report STT usage.)

---

## Network stats

| Metric | Source | How it's generated | JSON field | Aggregator use |
|--------|--------|--------------------|------------|----------------|
| **Network stats** | Daily | On leave (or before), `callFrame.getNetworkStats()` or `getStats()` if available. Stored for the report. | `networkStats` | Not used |

---

## File reference

- Frontend: `voicebot-dashboard/app/hooks/useVoiceCall.ts` (state, RTVI handlers, `downloadBenchmarkReport`, `extractUsageAndTtfb`, `percentile`).
- Aggregator: `pipecat-quickstart/generate_report.py` (reads JSONs, merges arrays/counters, `calculate_percentile`, cost and markdown output).
