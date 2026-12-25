
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL
from threading import Lock

from qdrant_client import QdrantClient, models


# ==========================================
# DATABASE CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "qdrant_data"

COLLECTION_NAME = "smartdoc_documents"
VECTOR_DIMENSION = 768

# ==========================================
# SINGLE CLIENT INITIALIZATION
# ==========================================

client = None
client_lock = Lock()


def get_client():
    """Create one shared Qdrant client when needed."""
    global client

    if client is None:
        with client_lock:
            if client is None:
                DB_PATH.mkdir(parents=True, exist_ok=True)
                client = QdrantClient(path=str(DB_PATH))

    return client


# ==========================================
# CREATE COLLECTION
# ==========================================

def create_collection():

    db = get_client()

    if not db.collection_exists(COLLECTION_NAME):
        db.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=models.VectorParams(
                size=VECTOR_DIMENSION,
                distance=models.Distance.COSINE
            )
        )

    return True


# ==========================================
# STORE DOCUMENT CHUNKS
# ==========================================

def store_chunks(document_id, chunks, embeddings):

    if len(chunks) != len(embeddings):
        raise ValueError(
            "Chunks and embeddings count mismatch."
        )

    if not chunks:
        return 0

    db = get_client()
    create_collection()

    points = []

    for index, (chunk, vector) in enumerate(
        zip(chunks, embeddings)
    ):

        points.append(
            models.PointStruct(
                id=str(
                    uuid5(
                        NAMESPACE_URL,
                        f"{document_id}-{index}"
                    )
                ),
                vector=vector,
                payload={
                    "document_id": document_id,
                    "chunk_index": index,
                    "text": chunk
                }
            )
        )

    db.upsert(
        collection_name=COLLECTION_NAME,
        points=points
    )

    return len(points)


# ==========================================
# GET DOCUMENT CHUNKS
# ==========================================

def get_document_chunks(document_id):

    db = get_client()

    if not db.collection_exists(COLLECTION_NAME):
        return []

    query_filter = models.Filter(
        must=[
            models.FieldCondition(
                key="document_id",
                match=models.MatchValue(
                    value=document_id
                )
            )
        ]
    )

    points, _ = db.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=query_filter,
        limit=1000,
        with_payload=True
    )

    points.sort(
        key=lambda point: (
            point.payload or {}
        ).get("chunk_index", 0)
    )

    return [
        point.payload["text"]
        for point in points
        if point.payload
        and point.payload.get("text")
    ]


# ==========================================
# SEARCH DOCUMENT CHUNKS
# ==========================================

def search_chunks(
    query_embedding,
    limit=5,
    document_id=None
):

    db = get_client()

    if not db.collection_exists(COLLECTION_NAME):
        return []

    query_filter = None

    if document_id:

        query_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="document_id",
                    match=models.MatchValue(
                        value=document_id
                    )
                )
            ]
        )

    results = db.query_points(
        collection_name=COLLECTION_NAME,
        query=query_embedding,
        query_filter=query_filter,
        limit=limit,
        with_payload=True
    )

    return results.points


# ==========================================
# CLOSE DATABASE CLIENT
# ==========================================

def close_client():

    global client

    with client_lock:

        if client is not None:
            client.close()
            client = None
