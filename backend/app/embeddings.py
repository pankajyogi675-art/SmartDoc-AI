
import time
import logging
from collections import deque
from threading import Lock

from google import genai
from google.genai import types

from config import settings


# ==========================================
# CONFIGURATION
# ==========================================

MODEL_NAME = "gemini-embedding-001"
VECTOR_DIMENSION = 768

BATCH_SIZE = 5

# Conservative local throttle, not a Google quota guarantee.
TOKEN_BUDGET_PER_MINUTE = 18000
WINDOW_SECONDS = 60

logger = logging.getLogger("SmartDocAI.Embeddings")

_client = None
_client_lock = Lock()
_rate_lock = Lock()

_token_history = deque()


# ==========================================
# GEMINI CLIENT
# ==========================================

def get_client():

    global _client

    if not settings.GOOGLE_API_KEY:
        raise ValueError(
            "GOOGLE_API_KEY is missing. Check your .env file."
        )

    with _client_lock:

        if _client is None:
            _client = genai.Client(
                api_key=settings.GOOGLE_API_KEY
            )

    return _client


# ==========================================
# TOKEN ESTIMATION
# ==========================================

def estimate_tokens(text):

    # Conservative approximation for rate limiting.
    return max(1, (len(text) + 2) // 3)


# ==========================================
# RATE LIMIT HANDLER
# ==========================================

def wait_for_token_budget(texts):

    required = sum(estimate_tokens(text) for text in texts)

    if required > TOKEN_BUDGET_PER_MINUTE:
        raise ValueError(
            "This batch is too large. Reduce document chunk size."
        )

    with _rate_lock:

        while True:

            now = time.monotonic()

            while (
                _token_history
                and now - _token_history[0][0] >= WINDOW_SECONDS
            ):
                _token_history.popleft()

            used = sum(
                tokens for _, tokens in _token_history
            )

            if used + required <= TOKEN_BUDGET_PER_MINUTE:
                _token_history.append((now, required))
                return

            wait_time = max(
                1,
                WINDOW_SECONDS - (now - _token_history[0][0]) + 1
            )

            logger.info(
                "Embedding rate limit reached. Waiting %.1f seconds.",
                wait_time
            )

            time.sleep(wait_time)


# ==========================================
# QUOTA ERROR DETECTION
# ==========================================

def is_quota_error(error):

    message = str(error).lower()

    return (
        "429" in message
        or "resource_exhausted" in message
        or "quota exceeded" in message
        or "rate limit" in message
    )


# ==========================================
# EMBEDDING REQUEST WITH RETRY
# ==========================================

def generate_embeddings(texts, task_type):

    client = get_client()

    delays = [15, 30, 60, 60]

    for attempt in range(len(delays) + 1):

        wait_for_token_budget(texts)

        try:

            response = client.models.embed_content(
                model=MODEL_NAME,
                contents=texts,
                config=types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=VECTOR_DIMENSION
                )
            )

            if not response.embeddings:
                raise ValueError(
                    "Gemini returned empty embeddings."
                )

            if len(response.embeddings) != len(texts):
                raise ValueError(
                    "Embedding count does not match input count."
                )

            vectors = [
                item.values
                for item in response.embeddings
            ]

            for vector in vectors:
                if len(vector) != VECTOR_DIMENSION:
                    raise ValueError(
                        "Unexpected embedding dimension."
                    )

            return vectors

        except Exception as error:

            if not is_quota_error(error):
                raise

            if attempt == len(delays):
                raise RuntimeError(
                    "Gemini Free API quota is exhausted. "
                    "Please wait for quota reset or check "
                    "Google AI Studio rate limits."
                ) from error

            delay = delays[attempt]

            logger.warning(
                "Gemini quota limit reached. "
                "Retrying in %s seconds. Attempt %s.",
                delay,
                attempt + 1
            )

            time.sleep(delay)

    raise RuntimeError("Embedding generation failed.")


# ==========================================
# DOCUMENT EMBEDDINGS
# ==========================================

def embed_documents(texts: list[str]) -> list[list[float]]:

    if not texts:
        return []

    all_embeddings = []

    cleaned_texts = [
        text.strip()
        for text in texts
        if text and text.strip()
    ]

    if not cleaned_texts:
        return []

    logger.info(
        "Generating embeddings for %s chunks.",
        len(cleaned_texts)
    )

    for start in range(0, len(cleaned_texts), BATCH_SIZE):

        batch = cleaned_texts[
            start:start + BATCH_SIZE
        ]

        logger.info(
            "Processing embedding batch %s.",
            start // BATCH_SIZE + 1
        )

        vectors = generate_embeddings(
            texts=batch,
            task_type="RETRIEVAL_DOCUMENT"
        )

        all_embeddings.extend(vectors)

    logger.info(
        "Successfully generated %s embeddings.",
        len(all_embeddings)
    )

    return all_embeddings


# ==========================================
# QUESTION EMBEDDING
# ==========================================

def embed_query(query: str) -> list[float]:

    if not query or not query.strip():
        raise ValueError("Query cannot be empty.")

    vectors = generate_embeddings(
        texts=[query.strip()],
        task_type="RETRIEVAL_QUERY"
    )

    return vectors[0]
