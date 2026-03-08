#!/usr/bin/env python3
"""
Pipecat Benchmark Aggregator - Intelligence & Orchestration Focus

Key fixes applied:
- REMOVED the 0.4 STT multiplier: STT streaming providers (like Deepgram) bill for the entire 
  duration the websocket/connection is open, not just the active speech time.
- Default STT estimation is now 100% of the session duration if explicitly missing from JSON.
"""

import os
import json
import math
import glob
import argparse

# --- Configuration & Pricing (2026) ---
COST_PROMPT_1M = 0.15          # GPT-4o-mini Input
COST_COMPLETION_1M = 0.60      # GPT-4o-mini Output
COST_PER_10K_CHARS = 0.38      # Cartesia Sonic
COST_PER_STT_MIN = 0.0059      # Deepgram Nova-2

# --- Pipecat Cloud Hosting ---
COST_PIPECAT_ACTIVE_MIN = 0.01     # Active session cost (agent-1x)
COST_PIPECAT_RESERVED_MIN = 0.0005 # Warm standby cost (agent-1x)
RESERVED_MINUTES = 720            # Your manual standby duration input

# Thresholds
WARM_COLD_THRESHOLD_MS = 5000  # <4000ms considered warm start; >=4000 considered cold

def calculate_percentile(data, percentile):
    """Calculates the exact percentile. Filters out None and negative numbers."""
    if not data:
        return 0
    clean_data = sorted([x for x in data if x is not None and x >= 0])
    if not clean_data:
        return 0

    n = len(clean_data)
    if n == 1:
        return int(round(clean_data[0]))

    k = (n - 1) * (percentile / 100.0)
    f = int(math.floor(k))
    c = int(math.ceil(k))

    if f == c:
        return int(round(clean_data[int(k)]))

    d0 = clean_data[f] * (c - k)
    d1 = clean_data[c] * (k - f)
    return int(round(d0 + d1))

def derive_confidence(total_sessions):
    """Simple heuristic for dataset confidence based on number of sessions."""
    if total_sessions < 10:
        return "Low (Insufficient Data)"
    if total_sessions < 30:
        return "Medium"
    return "High"

def analyze_benchmarks(folder_path):
    print(f"🔍 Scanning '{folder_path}' for JSON benchmark reports...\n")

    # Master arrays
    all_e2e_latencies = []
    all_llm_ttfb = []
    all_tts_ttfb = []
    all_llm_processing = []
    all_tts_processing = []
    all_orchestration_times = []

    # Master counters
    total_sessions = 0
    total_turns = 0
    total_duration_sec = 0
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_chars = 0
    total_stt_minutes = 0.0
    sessions_with_estimated_stt = 0

    # Read all JSON files
    json_files = glob.glob(os.path.join(folder_path, "*.json"))
    if not json_files:
        print("❌ No JSON files found in the specified directory.")
        return

    for file in json_files:
        with open(file, 'r') as f:
            try:
                data = json.load(f)
                total_sessions += 1

                # Counters
                session_duration_sec = data.get("sessionDurationSec", 0)
                total_duration_sec += session_duration_sec
                total_turns += data.get("turnCount", 0)

                usage = data.get("usage", {})
                total_prompt_tokens += usage.get("promptTokens", 0)
                total_completion_tokens += usage.get("completionTokens", 0)
                total_chars += usage.get("ttsChars", 0)
                reported_stt_minutes = usage.get("sttMinutes", 0)
                
                if reported_stt_minutes and reported_stt_minutes > 0:
                    total_stt_minutes += reported_stt_minutes
                else:
                    # Fixed Logic: Assuming 100% stream connection time for STT billing
                    total_stt_minutes += (session_duration_sec / 60.0)
                    sessions_with_estimated_stt += 1

                # Arrays
                all_e2e_latencies.extend([x for x in data.get("turnLatenciesMs", []) if x is not None and x >= 0])
                orch = data.get("orchestrationTimeMs")
                if orch is not None and orch >= 0:
                    all_orchestration_times.append(orch)

                ttfb = data.get("ttfbMetrics", {})
                all_llm_ttfb.extend([x for x in ttfb.get("llm", []) if x is not None and x >= 0])
                all_tts_ttfb.extend([x for x in ttfb.get("tts", []) if x is not None and x >= 0])

                processing = data.get("processingMetrics", {})
                all_llm_processing.extend([x for x in processing.get("llm", []) if x is not None and x >= 0])
                
                # TTS processing: explicitly keeping ALL valid frames (no 50ms filter)
                tts_proc_raw = [x for x in processing.get("tts", []) if x is not None and x >= 0]
                all_tts_processing.extend(tts_proc_raw)

            except Exception as e:
                print(f"⚠️ Error reading {file}: {e}")

    # --- Data Processing ---
    valid_orch = [x for x in all_orchestration_times if x is not None and x >= 0]
    warm_starts = [x for x in valid_orch if x < WARM_COLD_THRESHOLD_MS]
    cold_starts = [x for x in valid_orch if x >= WARM_COLD_THRESHOLD_MS]

    avg_warm = int(round(sum(warm_starts) / len(warm_starts))) if warm_starts else 0
    avg_cold = int(round(sum(cold_starts) / len(cold_starts))) if cold_starts else 0
    speedup = round((avg_cold / avg_warm), 1) if (avg_warm > 0 and avg_cold > 0) else 0

    # Usage & Cost Math
    stt_minutes = total_stt_minutes
    stt_minutes_was_estimated = sessions_with_estimated_stt > 0
    
    # 1. AI Provider Costs
    prompt_cost = (total_prompt_tokens / 1_000_000) * COST_PROMPT_1M
    completion_cost = (total_completion_tokens / 1_000_000) * COST_COMPLETION_1M
    total_llm_cost = prompt_cost + completion_cost
    tts_cost = (total_chars / 10000) * COST_PER_10K_CHARS
    stt_cost = stt_minutes * COST_PER_STT_MIN
    
    # 2. Pipecat Cloud Orchestration Costs
    pipecat_active_mins = total_duration_sec / 60.0
    pipecat_active_cost = pipecat_active_mins * COST_PIPECAT_ACTIVE_MIN
    pipecat_reserved_cost = RESERVED_MINUTES * COST_PIPECAT_RESERVED_MIN
    
    # 3. Final Aggregation
    total_cost = (total_llm_cost + tts_cost + stt_cost + 
                  pipecat_active_cost + pipecat_reserved_cost)

    # Derived business metrics
    avg_turn_latency = int(round(sum(all_e2e_latencies) / len(all_e2e_latencies))) if all_e2e_latencies else 0
    avg_turn_duration = round((total_duration_sec / total_turns), 2) if total_turns else 0
    tokens_per_turn = ((total_prompt_tokens + total_completion_tokens) / total_turns) if total_turns else 0
    
    # Accurate Cost Distribution
    cost_per_min = (total_cost / pipecat_active_mins) if pipecat_active_mins > 0 else 0
    cost_per_session = (total_cost / total_sessions) if total_sessions else 0
    confidence = derive_confidence(total_sessions)

    # Percentiles
    p50_e2e = calculate_percentile(all_e2e_latencies, 50)
    p95_e2e = calculate_percentile(all_e2e_latencies, 95)
    p50_llm_ttfb = calculate_percentile(all_llm_ttfb, 50)
    p95_llm_ttfb = calculate_percentile(all_llm_ttfb, 95)
    p50_tts_ttfb = calculate_percentile(all_tts_ttfb, 50)
    p95_tts_ttfb = calculate_percentile(all_tts_ttfb, 95)
    p50_llm_processing = calculate_percentile(all_llm_processing, 50)
    p95_llm_processing = calculate_percentile(all_llm_processing, 95)
    p50_tts_processing = calculate_percentile(all_tts_processing, 50)
    p95_tts_processing = calculate_percentile(all_tts_processing, 95)

    # --- Markdown Generation ---
    notes = [
        "TTFB metrics aggregate *all* LLM invocations (main response, tool calls, RAG calls).",
        "TTS Processing (1ms values) represent successful, near-instantaneous WebRTC stream buffering.",
        f"Pipecat Cloud Reserved Minutes were manually set to '{RESERVED_MINUTES}' based on external dashboard data."
    ]
    if stt_minutes_was_estimated:
        notes.append(
            f"STT minutes were **estimated** for {sessions_with_estimated_stt} session(s) as "
            f"`sessionDurationSec / 60` because explicit `usage.sttMinutes` values were missing or zero."
        )

    # Construct the final report string
    report_lines = [
        "# 🚀 Pipecat Orchestration Benchmark: Final Report\n",
        "## 0. Dataset Confidence",
        f"* **Sessions analyzed:** {total_sessions}",
        f"* **Confidence:** **{confidence}**\n",
        "## 1. Executive Summary",
        f"* **Total Sessions Analyzed:** {total_sessions}",
        f"* **Total Conversation Turns:** {total_turns}",
        f"* **Total Audio Stream Processed:** {round(stt_minutes, 2)} minutes {'(estimated)' if stt_minutes_was_estimated else ''}",
        f"* **Overall System P50 Latency:** **{p50_e2e}ms**",
        f"* **Average Turn Latency:** **{avg_turn_latency}ms**",
        f"* **Average Turn Duration:** **{avg_turn_duration}s**",
        f"* **Tokens per Turn (avg):** **{round(tokens_per_turn, 1)}**\n",
        "## 2. Latency & Performance Breakdown",
        "| Metric | P50 (Median) | P95 (Worst-Case) |",
        "| :--- | :---: | :---: |",
        f"| **End-to-End Latency** | {p50_e2e}ms | {p95_e2e}ms |",
        f"| **LLM TTFB (Time to First Byte)** | {p50_llm_ttfb}ms | {p95_llm_ttfb}ms |",
        f"| **TTS TTFB (Time to First Byte)** | {p50_tts_ttfb}ms | {p95_tts_ttfb}ms |",
        f"| **LLM Total Generation Time** | {p50_llm_processing}ms | {p95_llm_processing}ms |",
        f"| **TTS Total Audio Prep Time** | {p50_tts_processing}ms | {p95_tts_processing}ms |\n",
        "## 3. Infrastructure & Orchestration (Pipecat Cloud)",
        "| Start Type | Average Provisioning Time | Samples |",
        "| :--- | :---: | :---: |",
        f"| **Warm Start** (`min_agents=1`) | **{avg_warm}ms** | {len(warm_starts)} |",
        f"| **Cold Start** (`min_agents=0`) | **{avg_cold}ms** | {len(cold_starts)} |\n",
        f"*Insight: Keeping a warm agent standby is **{speedup}x faster** than spinning up from cold.*\n",
        "## 4. Usage & Estimated Cost",
        "| Service | Usage Amount | Estimated Cost |",
        "| :--- | :---: | :---: |",
        f"| **LLM Input (GPT-4o mini)** | {total_prompt_tokens:,} tokens | ${prompt_cost:.4f} |",
        f"| **LLM Output (GPT-4o mini)** | {total_completion_tokens:,} tokens | ${completion_cost:.4f} |",
        f"| **TTS (Cartesia Sonic)** | {total_chars:,} chars | ${tts_cost:.4f} |",
        f"| **STT (Deepgram Nova-2)** | {round(stt_minutes, 2)} mins | ${stt_cost:.4f} |",
        f"| **Pipecat Cloud (Active)** | {round(pipecat_active_mins, 2)} mins | ${pipecat_active_cost:.4f} |",
        f"| **Pipecat Cloud (Reserved)** | {RESERVED_MINUTES} mins | ${pipecat_reserved_cost:.4f} |",
        f"| **TOTAL ESTIMATE** | - | **${total_cost:.4f}** |\n",
        "**Derived business metrics:**",
        f"* **Cost per active minute:** ${cost_per_min:.4f} per minute.",
        f"* **Cost per session:** ${cost_per_session:.4f} per session.\n",
        "## 5. Notes & Methodology"
    ]
    
    for note in notes:
        report_lines.append(f"- {note}")
        
    report = "\n".join(report_lines)

    # Output to Console and File
    print(report)

    output_filename = "Final_Benchmark_Report.md"
    with open(output_filename, "w") as f:
        f.write(report)
    print(f"\n✅ Report successfully saved to {output_filename}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Aggregate Pipecat Benchmark JSONs')
    parser.add_argument('folder', type=str, nargs='?', default='.', help='Folder containing JSON files')
    args = parser.parse_args()

    analyze_benchmarks(args.folder)