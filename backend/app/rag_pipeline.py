
from google import genai
from google.genai import types

from config import settings
from embeddings import embed_query
from vector_store import search_chunks, get_document_chunks


def get_gemini_client():
    if not settings.GOOGLE_API_KEY:
        raise ValueError("Google API Key is missing.")

    return genai.Client(api_key=settings.GOOGLE_API_KEY)


def answer_question(question, document_id=None):
    if not question.strip():
        raise ValueError("Question cannot be empty.")

    query_vector = embed_query(question)

    results = search_chunks(
        query_embedding=query_vector,
        limit=5,
        document_id=document_id
    )

    contexts = []

    for result in results:
        payload = result.payload or {}
        if payload.get("text"):
            contexts.append({
                "text": payload["text"],
                "chunk_index": payload.get("chunk_index"),
                "score": result.score
            })

    if not contexts:
        return {
            "answer": "No relevant information found in the document.",
            "sources": []
        }

    context_text = "\n\n".join(
        item["text"] for item in contexts
    )

    prompt = f"""
You are SmartDoc AI.

Answer using ONLY the document context.
Do not invent information.
If the answer is missing, say so clearly.
Reply in the same language as the question.
Explain simply.

DOCUMENT:
{context_text}

QUESTION:
{question}
"""

    client = get_gemini_client()

    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.2)
    )

    return {
        "answer": response.text or "No answer generated.",
        "sources": [
            {
                "chunk_index": item["chunk_index"],
                "score": item["score"]
            }
            for item in contexts
        ]
    }


def summarize_document(document_id):
    chunks = get_document_chunks(document_id)

    if not chunks:
        raise ValueError("Document not found. Upload it first.")

    document_text = "\n\n".join(chunks)

    client = get_gemini_client()

    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=f"""
You are SmartDoc AI.
Create a clear and useful summary of this document.

Include:
1. Main topic
2. Important points
3. Key facts
4. Conclusion

Write in simple language.

DOCUMENT:
{document_text[:50000]}
""",
        config=types.GenerateContentConfig(temperature=0.2)
    )

    return response.text or "Summary could not be generated."


def translate_text(text, target_language):
    if not text.strip():
        raise ValueError("Text cannot be empty.")

    if not target_language.strip():
        raise ValueError("Target language cannot be empty.")

    client = get_gemini_client()

    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=f"""
Translate the following text into {target_language}.
Preserve the original meaning and formatting.

TEXT:
{text}
""",
        config=types.GenerateContentConfig(temperature=0.2)
    )

    return response.text or "Translation could not be generated."
