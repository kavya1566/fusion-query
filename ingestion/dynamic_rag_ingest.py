import os
from langchain_community.document_loaders import TextLoader, PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import FastEmbedEmbeddings
from langchain_qdrant import QdrantVectorStore

def _load_document(file_path: str):
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        loader = PyPDFLoader(file_path)
    else:
        loader = TextLoader(file_path, encoding="utf-8")
    return loader.load()

def create_dynamic_vectorstore(
    file_paths: list[str],
    session_id: str = "default_session"
) -> QdrantVectorStore:
    """
    Loads documents, splits text into chunks, embeds them, and stores in an in-memory QdrantVectorStore.
    """
    all_docs = []
    for path in file_paths:
        if not os.path.exists(path):
            print(f"[Warning] File not found for RAG ingestion: {path}")
            continue
        try:
            docs = _load_document(path)
            all_docs.extend(docs)
            print(f"[Dynamic RAG Ingest] Loaded {len(docs)} document pages from {path}")
        except Exception as exc:
            print(f"[Error] Failed to load document {path}: {exc}")

    if not all_docs:
        print("[Warning] No document content loaded. Creating vectorstore with placeholder context.")
        from langchain_core.documents import Document
        all_docs = [Document(page_content="Placeholder empty document.", metadata={"source": "empty"})]

    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
    chunks = text_splitter.split_documents(all_docs)

    embeddings = FastEmbedEmbeddings()
    collection_name = f"collection_{session_id}".replace("-", "_")

    vectorstore = QdrantVectorStore.from_documents(
        documents=chunks,
        embedding=embeddings,
        location=":memory:",
        collection_name=collection_name
    )

    print(f"[Dynamic RAG Ingest] Indexed {len(chunks)} text chunks into Qdrant collection '{collection_name}'")
    return vectorstore
