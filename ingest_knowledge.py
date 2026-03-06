#!/usr/bin/env python3
"""Phase 2: RAG Data Ingestion (Dynamic).
Run with: uv run ingest_knowledge.py --file new_data.txt
Requires: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, OPENAI_API_KEY in .env
"""

import os
import sys
import argparse
from dotenv import load_dotenv

load_dotenv(override=True)

# Validate env before heavy imports
required = ["SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "OPENAI_API_KEY"]
missing = [k for k in required if not os.getenv(k)]
if missing:
    print(f"Error: Missing env vars: {', '.join(missing)}", file=sys.stderr)
    sys.exit(1)

import openai
from loguru import logger
from supabase import create_client

def main() -> None:
    # Set up command line argument parsing
    parser = argparse.ArgumentParser(description="Ingest text data into Supabase pgvector.")
    parser.add_argument("--file", type=str, required=True, help="Path to the .txt file containing your knowledge base updates.")
    args = parser.parse_args()

    if not os.path.exists(args.file):
        logger.error(f"File not found: {args.file}")
        sys.exit(1)

    # Read and clean the documents from the file
    with open(args.file, "r", encoding="utf-8") as f:
        # Split by empty lines to create distinct chunks, and strip whitespace
        raw_chunks = f.read().split("\n\n")
        documents = [chunk.strip() for chunk in raw_chunks if chunk.strip()]

    if not documents:
        logger.warning("No valid text found in the file.")
        sys.exit(0)

    supabase = create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SERVICE_ROLE_KEY"],
    )
    openai_client = openai.Client(api_key=os.environ["OPENAI_API_KEY"])

    logger.info(f"Starting knowledge base ingestion ({len(documents)} documents found in {args.file})")
    
    added_count = 0
    skipped_count = 0

    for i, doc in enumerate(documents):
        # Check if this exact text already exists in Supabase to prevent duplicates
        existing = supabase.table("knowledge_base").select("id").eq("content", doc).execute()
        if len(existing.data) > 0:
            logger.debug(f"Skipping duplicate document {i + 1}/{len(documents)}")
            skipped_count += 1
            continue

        logger.debug(f"Embedding document {i + 1}/{len(documents)}")
        response = openai_client.embeddings.create(
            input=doc,
            model="text-embedding-3-small",
        )
        embedding = response.data[0].embedding
        
        supabase.table("knowledge_base").insert({
            "content": doc,
            "embedding": embedding,
        }).execute()
        
        logger.info(f"Ingested: {doc[:50]}..." if len(doc) > 50 else f"Ingested: {doc}")
        added_count += 1

    logger.info(f"Ingestion complete. Added: {added_count} | Skipped (Duplicates): {skipped_count}")

if __name__ == "__main__":
    main()