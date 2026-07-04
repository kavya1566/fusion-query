from dotenv import load_dotenv
import os

load_dotenv()

OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "2"))

QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "documents")
QDRANT_VECTOR_SIZE = int(os.getenv("QDRANT_VECTOR_SIZE", "384"))

QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333")) 

RAG_RETRIEVAL_LIMIT = int(os.getenv("RAG_RETRIEVAL_LIMIT", "15"))
RAG_RETURN_LIMIT = int(os.getenv("RAG_RETURN_LIMIT", "5"))