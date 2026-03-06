"""RAG and function-calling tools for the voice bot.

Phase 3: Pipecat function handlers. Registered with the LLM in Phase 4.
"""

import asyncio
import os

import openai
from dotenv import load_dotenv
from pipecat.services.llm_service import FunctionCallParams
from supabase import create_client

load_dotenv(override=True)

_supabase = None
_openai_client = None


def _get_supabase():
    global _supabase
    if _supabase is None:
        _supabase = create_client(
            os.environ["SUPABASE_URL"],
            os.environ["SUPABASE_SERVICE_ROLE_KEY"],
        )
    return _supabase


def _get_openai_client():
    global _openai_client
    if _openai_client is None:
        _openai_client = openai.AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
    return _openai_client


async def register_guest(params: FunctionCallParams) -> None:
    """Register a new guest in the system (function calling)."""
    name = params.arguments.get("name")
    duration = params.arguments.get("trip_duration_days", 0)
    supabase = _get_supabase()

    await asyncio.to_thread(
        lambda: supabase.table("guests").insert({
            "name": name,
            "trip_duration_days": duration,
        }).execute()
    )

    await params.result_callback(
        f"Successfully registered {name} for a {duration}-day stay."
    )


async def search_travel_guide(params: FunctionCallParams) -> None:
    """Search the hotel policy and local travel knowledge base (RAG)."""
    query = params.arguments.get("query")
    openai_client = _get_openai_client()
    supabase = _get_supabase()

    embed_res = await openai_client.embeddings.create(
        input=query,
        model="text-embedding-3-small",
    )
    query_vector = embed_res.data[0].embedding

    response = await asyncio.to_thread(
        lambda: supabase.rpc(
            "match_knowledge",
            {
                "query_embedding": query_vector,
                "match_threshold": 0.5,
                "match_count": 2,
            },
        ).execute()
    )

    retrieved_info = "\n".join(item["content"] for item in response.data)
    if not retrieved_info:
        retrieved_info = "No specific information found in the guide."

    await params.result_callback(f"Knowledge Base Info: {retrieved_info}")


async def fetch_guest_details(params: FunctionCallParams) -> None:
    """Look up if a guest is already registered (function calling)."""
    name = params.arguments.get("name")
    supabase = _get_supabase()

    def db_query():
        return supabase.table("guests").select("*").eq("name", name).limit(1).execute()

    response = await asyncio.to_thread(db_query)
    # limit(1) returns a list; maybe_single() can return None in some Supabase versions
    guest = response.data[0] if response and response.data else None

    if guest:
        days = guest.get("trip_duration_days") or 0
        result = f"I found your booking! You are registered for {days} days."
    else:
        result = "I'm sorry, I don't see a booking under that name yet."

    await params.result_callback(result)
