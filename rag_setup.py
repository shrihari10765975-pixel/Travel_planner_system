"""
RAG Setup - Places Knowledge Base
===================================
Ingests knowledge_base.csv into ChromaDB using MiniLM-L6 embeddings.
Provides search_places() function for the Places Agent (Agent-3).

NOTE: Data source (knowledge_base.csv) is pending final confirmation.
      The pipeline works with any CSV having the same schema.
"""

import os
import pandas as pd
import chromadb
from dotenv import load_dotenv

load_dotenv()

# Disable HuggingFace xet protocol (causes corrupted downloads)
os.environ["HF_HUB_DISABLE_XET"] = "1"

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KB_PATH = os.path.join(BASE_DIR, "knowledge_base_final.csv")
CHROMA_DIR = os.path.join(BASE_DIR, "chroma_db")

# Initialize embedding model lazily (loads on first use)
_embedding_model = None

def get_embedding_model():
    """Load the embedding model only when needed."""
    global _embedding_model
    if _embedding_model is None:
        from sentence_transformers import SentenceTransformer
        _embedding_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    return _embedding_model

# Initialize ChromaDB (file-based persistent storage)
chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)


def get_or_create_collection():
    """Get existing collection or create new one."""
    return chroma_client.get_or_create_collection(
        name="travel_knowledge",
        metadata={"description": "Indian travel destination knowledge base"}
    )


def ingest_knowledge_base():
    """
    Read knowledge_base.csv and ingest into ChromaDB.
    Call this once on first run or when data changes.
    """
    if not os.path.exists(KB_PATH):
        print(f"ERROR: {KB_PATH} not found. Place the CSV file and retry.")
        return False

    # Read CSV
    df = pd.read_csv(KB_PATH)
    print(f"Loaded {len(df)} records from knowledge_base_final.csv")

    # Delete existing collection to avoid duplicates on re-ingestion
    try:
        chroma_client.delete_collection("travel_knowledge")
    except Exception:
        pass

    collection = get_or_create_collection()

    # Prepare documents for ingestion
    documents = []
    metadatas = []
    ids = []

    for _, row in df.iterrows():
        # Combine fields into a rich searchable document
        doc_text = (
            f"Destination: {row['destination']}. "
            f"Category: {row['category']}. "
            f"Title: {row['title']}. "
            f"{row['content']} "
            f"Best time to visit: {row['best_time']}. "
            f"Budget per day: Rs {row['budget_per_day_inr']}."
        )
        documents.append(doc_text)

        metadatas.append({
            "destination": str(row["destination"]),
            "category": str(row["category"]),
            "title": str(row["title"]),
            "best_time": str(row["best_time"]),
            "budget_per_day_inr": int(row["budget_per_day_inr"]),
            "tags": str(row["tags"])
        })

        ids.append(f"kb_{row['id']}")

    # Generate embeddings and add to ChromaDB
    embeddings = get_embedding_model().encode(documents).tolist()

    # ChromaDB has a batch limit, add in chunks of 40
    batch_size = 40
    for i in range(0, len(documents), batch_size):
        end = min(i + batch_size, len(documents))
        collection.add(
            documents=documents[i:end],
            embeddings=embeddings[i:end],
            metadatas=metadatas[i:end],
            ids=ids[i:end]
        )

    print(f"Successfully ingested {len(documents)} records into ChromaDB")
    return True


def search_places(query: str, destination: str = None, n_results: int = 5) -> list:
    """
    Search the knowledge base using semantic similarity.

    Args:
        query: Natural language search query
        destination: Optional filter by destination name
        n_results: Number of results to return (default 5)

    Returns:
        List of dicts with matched content and metadata
    """
    collection = get_or_create_collection()

    # Check if collection has data
    if collection.count() == 0:
        print("Collection empty. Running ingestion...")
        ingest_knowledge_base()
        collection = get_or_create_collection()

    # Generate query embedding
    query_embedding = get_embedding_model().encode([query]).tolist()

    # Build where filter if destination specified
    # Normalize to title case to match ChromaDB stored values (e.g. "varanasi" → "Varanasi")
    where_filter = None
    if destination:
        where_filter = {"destination": {"$eq": destination.strip().title()}}

    # Query ChromaDB
    results = collection.query(
        query_embeddings=query_embedding,
        n_results=n_results,
        where=where_filter,
        include=["documents", "metadatas", "distances"]
    )

    # Format results
    formatted = []
    if results and results["documents"] and results["documents"][0]:
        for i, doc in enumerate(results["documents"][0]):
            formatted.append({
                "content": doc,
                "metadata": results["metadatas"][0][i],
                "relevance_score": round(1 - results["distances"][0][i], 3)
            })

    return formatted


# Run ingestion when this file is executed directly
if __name__ == "__main__":
    print("=" * 50)
    print("RAG Setup - Knowledge Base Ingestion")
    print("=" * 50)
    success = ingest_knowledge_base()
    if success:
        # Test search
        print("\n--- Test Search: 'beaches in Goa' ---")
        results = search_places("beaches in Goa")
        for r in results[:3]:
            print(f"\n[Score: {r['relevance_score']}] {r['metadata']['title']}")
            print(f"  {r['content'][:100]}...")
