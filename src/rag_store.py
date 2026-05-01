"""
RAG vector store for the Kafka architecture knowledge base.

Loads markdown files from knowledge_base/, chunks them, embeds with a local
sentence-transformer model (no extra API costs, runs offline), and persists
a FAISS index to disk so subsequent runs are instant.
"""

from pathlib import Path
from typing import List

from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter


PROJECT_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_BASE_DIR = PROJECT_ROOT / "knowledge_base"
INDEX_DIR = PROJECT_ROOT / ".faiss_index"

# Small, fast, runs on CPU. Good enough for a corpus this size.
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def _load_markdown_docs() -> List[Document]:
    """Load every .md file under knowledge_base/ and split on headers."""
    header_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[
            ("#", "doc_title"),
            ("##", "section"),
            ("###", "subsection"),
        ]
    )
    # After header splitting, further split anything still oversized.
    char_splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=120,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    all_docs: List[Document] = []
    for md_path in sorted(KNOWLEDGE_BASE_DIR.glob("*.md")):
        text = md_path.read_text(encoding="utf-8")
        header_chunks = header_splitter.split_text(text)
        for chunk in header_chunks:
            chunk.metadata["source"] = md_path.name
        # Now ensure no chunk is too large for the embedder
        sized_chunks = char_splitter.split_documents(header_chunks)
        all_docs.extend(sized_chunks)

    if not all_docs:
        raise RuntimeError(
            f"No markdown documents found in {KNOWLEDGE_BASE_DIR}. "
            "Add .md files to the knowledge_base/ directory."
        )
    return all_docs


def build_or_load_vectorstore(force_rebuild: bool = False) -> FAISS:
    """
    Return a FAISS vector store. Builds and persists on first run,
    loads from disk on subsequent runs unless force_rebuild=True.
    """
    embeddings = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )

    if INDEX_DIR.exists() and not force_rebuild:
        return FAISS.load_local(
            str(INDEX_DIR),
            embeddings,
            allow_dangerous_deserialization=True,  # local file we just wrote
        )

    docs = _load_markdown_docs()
    vectorstore = FAISS.from_documents(docs, embeddings)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    vectorstore.save_local(str(INDEX_DIR))
    return vectorstore


def search(query: str, k: int = 4) -> List[Document]:
    """Convenience helper used by the agent's tool."""
    vs = build_or_load_vectorstore()
    return vs.similarity_search(query, k=k)
