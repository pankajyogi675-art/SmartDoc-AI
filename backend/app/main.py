import json
import logging
import traceback

from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from document_processor import (
    extract_text_from_pdf,
    extract_text_from_docx,
    chunk_text
)

from embeddings import embed_documents
from vector_store import store_chunks

from rag_pipeline import (
    answer_question,
    summarize_document,
    translate_text
)


# ==========================================
# 1. APPLICATION CONFIGURATION
# ==========================================

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("SmartDocAI")

app = FastAPI(
    title="SmartDoc AI",
    description="Intelligent AI Document Assistant",
    version="1.0.0"
)

BASE_DIR = Path(__file__).resolve().parent
HISTORY_FILE = BASE_DIR / "chat_history.json"


# ==========================================
# 2. CORS CONFIGURATION
# ==========================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# ==========================================
# 3. REQUEST MODELS
# ==========================================

class QuestionRequest(BaseModel):
    question: str
    document_id: str | None = None


class SummaryRequest(BaseModel):
    document_id: str


class TranslationRequest(BaseModel):
    text: str
    target_language: str


# ==========================================
# 4. CHAT HISTORY
# ==========================================

def save_history(document_id, question, answer):

    history = {}

    if HISTORY_FILE.exists():
        try:
            history = json.loads(
                HISTORY_FILE.read_text(encoding="utf-8")
            )
        except (json.JSONDecodeError, OSError):
            history = {}

    key = document_id or "general"

    history.setdefault(key, [])

    history[key].append({
        "question": question,
        "answer": answer
    })

    HISTORY_FILE.write_text(
        json.dumps(
            history,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


# ==========================================
# 5. HOME ROUTE
# ==========================================

@app.get("/")
def home():

    return {
        "message": "Welcome to SmartDoc AI",
        "status": "Backend is running",
        "version": "1.0.0"
    }


# ==========================================
# 6. HEALTH CHECK
# ==========================================

@app.get("/health")
def health():

    return {
        "status": "healthy",
        "project": "SmartDoc AI"
    }


# ==========================================
# 7. DOCUMENT UPLOAD
# ==========================================

@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):

    filename = (file.filename or "").lower()

    if not filename.endswith((".pdf", ".docx")):

        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are supported."
        )

    try:

        logger.info("Uploading document: %s", filename)

        file_bytes = await file.read()

        if not file_bytes:
            raise ValueError("Uploaded file is empty.")

        # Extract document text

        if filename.endswith(".pdf"):

            text = extract_text_from_pdf(file_bytes)
            file_type = "PDF"

        else:

            text = extract_text_from_docx(file_bytes)
            file_type = "DOCX"

        if not text or not text.strip():
            raise ValueError("No readable text found in document.")

        # Split text into chunks

        chunks = chunk_text(text)

        if not chunks:
            raise ValueError("Document could not be divided into chunks.")

        # Generate embeddings

        embeddings = embed_documents(chunks)

        if embeddings is None or len(embeddings) != len(chunks):
            raise ValueError("Embedding generation failed.")

        # Generate document ID

        document_id = str(uuid4())

        # Save chunks in vector database

        stored_count = store_chunks(
            document_id=document_id,
            chunks=chunks,
            embeddings=embeddings
        )

        if stored_count is None:
            stored_count = len(chunks)

        logger.info("Document uploaded successfully: %s", document_id)

        return {
            "message": "Document uploaded successfully",
            "document_id": document_id,
            "filename": file.filename,
            "file_type": file_type,
            "total_chunks": stored_count
        }

    except ValueError as error:

        logger.exception("Document validation failed")

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:

        logger.exception("Document processing failed")

        raise HTTPException(
            status_code=500,
            detail=f"Document processing failed: {str(error)}"
        )

    finally:

        await file.close()


# ==========================================
# 8. ASK AI QUESTION
# ==========================================

@app.post("/ask")
def ask_question(request: QuestionRequest):

    if not request.question.strip():

        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    try:

        logger.info("Processing user question")

        result = answer_question(
            question=request.question,
            document_id=request.document_id
        )

        if not isinstance(result, dict):
            result = {"answer": str(result)}

        answer = result.get("answer", "No answer received.")

        save_history(
            request.document_id,
            request.question,
            answer
        )

        return result

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:

        logger.exception("AI answer failed")

        raise HTTPException(
            status_code=500,
            detail=f"AI answer failed: {str(error)}"
        )


# ==========================================
# 9. DOCUMENT SUMMARY
# ==========================================

@app.post("/summary")
def create_summary(request: SummaryRequest):

    try:

        logger.info("Generating document summary")

        summary = summarize_document(
            request.document_id
        )

        return {
            "document_id": request.document_id,
            "summary": summary
        }

    except Exception as error:

        logger.exception("Summary generation failed")

        raise HTTPException(
            status_code=500,
            detail=f"Summary Error: {str(error)}"
        )


# ==========================================
# 10. TEXT TRANSLATION
# ==========================================

@app.post("/translate")
def translate(request: TranslationRequest):

    if not request.text.strip():

        raise HTTPException(
            status_code=400,
            detail="Text cannot be empty."
        )

    try:

        translated = translate_text(
            request.text,
            request.target_language
        )

        return {
            "target_language": request.target_language,
            "translation": translated
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:

        logger.exception("Translation failed")

        raise HTTPException(
            status_code=500,
            detail=f"Translation failed: {str(error)}"
        )


# ==========================================
# 11. GET CHAT HISTORY
# ==========================================

@app.get("/history/{document_id}")
def get_history(document_id: str):

    if not HISTORY_FILE.exists():

        return {
            "document_id": document_id,
            "history": []
        }

    try:

        history = json.loads(
            HISTORY_FILE.read_text(encoding="utf-8")
        )

    except (json.JSONDecodeError, OSError):

        history = {}

    return {
        "document_id": document_id,
        "history": history.get(document_id, [])
    }


# ==========================================
# 12. CLEAR CHAT HISTORY
# ==========================================

@app.delete("/history/{document_id}")
def clear_history(document_id: str):

    if HISTORY_FILE.exists():

        try:

            history = json.loads(
                HISTORY_FILE.read_text(encoding="utf-8")
            )

        except (json.JSONDecodeError, OSError):

            history = {}

        history.pop(document_id, None)

        HISTORY_FILE.write_text(
            json.dumps(
                history,
                ensure_ascii=False,
                indent=2
            ),
            encoding="utf-8"
        )

    return {
        "message": "Chat history cleared",
        "document_id": document_id
    }


# ==========================================
# 13. RUN INFORMATION
# ==========================================

@app.get("/api")
def api_info():

    return {
        "project": "SmartDoc AI",
        "status": "Running",
        "available_endpoints": [
            "/",
            "/health",
            "/upload",
            "/ask",
            "/summary",
            "/translate",
            "/history/{document_id}"
        ]
    }
