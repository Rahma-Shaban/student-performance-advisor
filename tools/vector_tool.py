from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

DATA_DIR = ROOT_DIR / "data" / "Data Science Sections"
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
_chroma_env = os.getenv("CHROMA_DB_DIR", "").strip()
CHROMA_DIR = (ROOT_DIR / _chroma_env) if _chroma_env else (ARTIFACTS_DIR / "chroma_db")

COLLECTION_NAME = "study_material"
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150

LANGUAGE = "en" 


def _category_from_filename(name: str) -> str:
    """Derive a simple category label from the PDF filename."""
    stem = name.lower().replace(".pdf", "").replace("_", " ").replace("-", " ")
    return stem.title()


def _is_arabic(text: str) -> bool:
    """Return True if the text contains Arabic characters."""
    return bool(re.search(r"[\u0600-\u06FF]", text))


_embeddings: HuggingFaceEmbeddings | None = None


def _get_embeddings() -> HuggingFaceEmbeddings:
    """Load the multilingual embedding model once (LangChain wrapper)."""
    global _embeddings
    if _embeddings is None:
        _embeddings = HuggingFaceEmbeddings(model_name=EMBED_MODEL)
    return _embeddings



def index_documents(
    data_dir: str | Path = DATA_DIR, chroma_dir: str | Path = CHROMA_DIR
) -> dict:
    """Read PDFs, chunk, embed, and store in ChromaDB via LangChain.

    Recreates the collection each run so re-indexing does not duplicate records.
    """
    data_dir = Path(data_dir)
    chroma_dir = Path(chroma_dir)
    chroma_dir.mkdir(parents=True, exist_ok=True)

    embeddings = _get_embeddings()


    try:
        Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=embeddings,
            persist_directory=str(chroma_dir),
        ).delete_collection()
    except Exception:
        pass

    vectorstore = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(chroma_dir),
    )

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )

    pdfs = sorted(data_dir.glob("*.pdf"))
    docs: list[Document] = []
    total_chunks = 0

    for pdf_path in pdfs:
        source_file = pdf_path.name
        category = _category_from_filename(source_file)

        loader = PyPDFLoader(str(pdf_path))
        pages = loader.load()

        for page_num, page in enumerate(pages, start=1):
            text = page.page_content or ""
            if not text.strip():
                continue

            chunks = text_splitter.split_text(text)
            for chunk in chunks:
                docs.append(
                    Document(
                        page_content=chunk,
                        metadata={
                            "source_file": source_file,
                            "page": page_num,
                            "language": LANGUAGE,
                            "category": category,
                            "course_code": "",
                            "section": "",
                        },
                    )
                )
                total_chunks += 1

    if docs:
        vectorstore.add_documents(docs)

    return {
        "collection": COLLECTION_NAME,
        "chroma_dir": str(chroma_dir),
        "files_indexed": len(pdfs),
        "chunks_indexed": total_chunks,
    }



def search_study_material(
    query: str,
    top_k: int = 6,
    language: str | None = None,
    distance_threshold: float = 20.0,
) -> list[dict]:
    """Return relevant passages with source/page metadata from ChromaDB via LangChain."""
    if not isinstance(query, str) or not query.strip() or top_k <= 0:
        return []

    if _is_arabic(query) or (language and language.strip().lower() == "ar"):
        return []

    embeddings = _get_embeddings()

    try:
        vectorstore = Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=embeddings,
            persist_directory=str(CHROMA_DIR),
        )
    except Exception:
        return []

    filter_dict: dict[str, Any] = {}
    if language:
        filter_dict["language"] = language.strip().lower()

    results = vectorstore.similarity_search_with_score(
        query=query.strip(),
        k=int(top_k),
        filter=filter_dict if filter_dict else None,
    )

    output: list[dict] = []
    for doc, score in results:
        if score > distance_threshold:
            continue
        output.append(
            {
                "content": doc.page_content,
                "source_file": doc.metadata.get("source_file", ""),
                "page": doc.metadata.get("page"),
                "language": doc.metadata.get("language", LANGUAGE),
                "category": doc.metadata.get("category", ""),
                "course_code": doc.metadata.get("course_code", ""),
                "section": doc.metadata.get("section", ""),
                "distance": float(score),
            }
        )
    return output


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    print("1. Index Documents:", json.dumps(index_documents(), indent=2, ensure_ascii=False))

    sample_query = "linear regression"
    results = search_study_material(query=sample_query, top_k=3)
    preview = [
        {
            "source_file": r["source_file"],
            "page": r["page"],
            "distance": round(r["distance"], 4),
            "snippet": r["content"][:250].replace("\n", " ").strip() + "...",
        }
        for r in results
    ]
    print(
        f"2. Search Study Material ('{sample_query}'):",
        json.dumps(preview, indent=2, ensure_ascii=False),
    )
