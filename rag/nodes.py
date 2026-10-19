import os
from pydantic import BaseModel, Field
try:
    from langchain_ollama import ChatOllama
except ImportError:
    from langchain_community.chat_models import ChatOllama

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from rag.state import RAGState

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

llm_text = ChatOllama(model=OLLAMA_MODEL, temperature=0)
llm_json = ChatOllama(model=OLLAMA_MODEL, temperature=0, format="json")

class GradeDocuments(BaseModel):
    is_relevant: bool = Field(
        description="True if the retrieved document contains information relevant to the user query, False otherwise."
    )

grader_parser = JsonOutputParser(pydantic_object=GradeDocuments)

def make_document_retriever_node(vectorstore):
    """Higher-order function binding a vectorstore instance to the document retriever node."""
    def document_retriever_node(state: RAGState) -> dict:
        query = state.get("user_query", "")
        print(f"[Document Retriever] Searching vectorstore for: '{query}'")
        docs = vectorstore.similarity_search(query, k=3)
        print(f"[Document Retriever] Retrieved {len(docs)} document chunks.")
        return {"retrieved_docs": docs}
    return document_retriever_node

def document_grader_node(state: RAGState) -> dict:
    """Evaluates retrieved document relevance using ChatOllama and Pydantic GradeDocuments."""
    docs = state.get("retrieved_docs", [])
    query = state.get("user_query", "")
    
    if not docs:
        print("[Document Grader] No documents retrieved.")
        return {"is_relevant": False}
        
    doc_text = "\n\n".join([doc.page_content for doc in docs])
    
    prompt = ChatPromptTemplate.from_template(
        "You are a document relevance grader. Evaluate whether the retrieved document context contains information relevant to answering the user query.\n\n"
        "Retrieved Document Context:\n{document}\n\n"
        "User Query: {user_query}\n\n"
        "{format_instructions}"
    )
    chain = prompt | llm_json | grader_parser
    try:
        res = chain.invoke({
            "user_query": query,
            "document": doc_text,
            "format_instructions": grader_parser.get_format_instructions()
        })
        is_relevant = res.get("is_relevant", False)
    except Exception as exc:
        print(f"[Warning] Document Grader Error: {exc}")
        is_relevant = False
        
    print(f"[Document Grader] Relevance evaluation: {is_relevant}")
    return {"is_relevant": is_relevant}

def query_rewriter_node(state: RAGState) -> dict:
    """Rewrites the user_query to optimize vector similarity search when documents are irrelevant."""
    current_retry = state.get("retry_count", 0) + 1
    query = state.get("user_query", "")
    
    prompt = ChatPromptTemplate.from_template(
       "You are a search query optimizer. The current query failed to retrieve relevant documents "
    "for vector similarity search.\n\n"
    "Original Query: '{query}'\n\n"
    "Rewrite the query to make it clearer, more specific, and better suited "
    "for vector similarity search.\n\n"
    "Return ONLY the rewritten search query text without markdown quotes or explanation."
    )
    chain = prompt | llm_text
    res = chain.invoke({"query": query})
    rewritten = res.content.strip()
    print(f"\n[Query Rewriter] Rewrote query (Attempt #{current_retry}): '{query}' -> '{rewritten}'")
    
    return {
        "user_query": rewritten,
        "retry_count": current_retry
    }

def rag_generator_node(state: RAGState) -> dict:
    """Generates a grounded natural language answer from retrieved document context."""
    docs = state.get("retrieved_docs", [])
    query = state.get("original_query") or state.get("user_query", "")
    
    doc_context = "\n\n".join([f"Passage [{i+1}]:\n{doc.page_content}" for i, doc in enumerate(docs)]) if docs else "No document context available."
    
    prompt = ChatPromptTemplate.from_template(
        "You are a precise document assistant. Answer the user question using ONLY the provided document passages.\n"
        "If the passages do not contain enough information to answer, state that clearly.\n\n"
        "Passages:\n{context}\n\n"
        "Question: {query}\n\n"
        "Answer:"
    )
    chain = prompt | llm_text
    res = chain.invoke({
        "context": doc_context,
        "query": query
    })
    return {"final_response": res.content}
