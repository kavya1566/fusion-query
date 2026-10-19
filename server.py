import os
import shutil
from typing import List, Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

from hybrid_fusion.graph import build_master_fusion_graph
from ingestion.registry import session_store_registry

app = FastAPI(title="Hybrid Fusion AI Backend", version="1.0.0")

# Enable CORS for frontend Vite dev server (localhost:5173, etc.)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)

# In-memory session store mapping session_id to file paths
session_store = {}

def get_session_files(session_id: str) -> dict:
    """Retrieve session files from memory or inspect the session directory on disk."""
    saved = session_store.get(session_id, {"sql_files": [], "rag_files": []})
    session_dir = os.path.join(UPLOAD_DIR, session_id)
    
    if os.path.exists(session_dir):
        disk_files = [os.path.join(session_dir, f) for f in os.listdir(session_dir)]
        disk_sql = [f for f in disk_files if f.lower().endswith((".csv", ".sqlite", ".db"))]
        disk_rag = [f for f in disk_files if f.lower().endswith((".pdf", ".txt", ".docx"))]
        
        # Merge disk files with memory
        merged_sql = list(dict.fromkeys(saved.get("sql_files", []) + disk_sql))
        merged_rag = list(dict.fromkeys(saved.get("rag_files", []) + disk_rag))
        session_store[session_id] = {"sql_files": merged_sql, "rag_files": merged_rag}
        return session_store[session_id]

    return saved

class QueryRequest(BaseModel):
    user_query: str
    session_id: Optional[str] = "default_session"

@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "Hybrid Fusion AI FastAPI Backend"}

@app.get("/api/session/{session_id}")
def get_session_info(session_id: str):
    files = get_session_files(session_id)
    sql_meta = [
        {"name": os.path.basename(p), "size": os.path.getsize(p) if os.path.exists(p) else 0, "path": p}
        for p in files["sql_files"]
    ]
    rag_meta = [
        {"name": os.path.basename(p), "size": os.path.getsize(p) if os.path.exists(p) else 0, "path": p}
        for p in files["rag_files"]
    ]
    return {
        "session_id": session_id,
        "sql_files": sql_meta,
        "rag_files": rag_meta,
        "sql_count": len(sql_meta),
        "rag_count": len(rag_meta),
    }

@app.post("/api/reset")
async def reset_session(session_id: Optional[str] = None, payload: Optional[dict] = None):
    """Removes temporary files and memory state for an ended session."""
    target_id = session_id or (payload.get("session_id") if isinstance(payload, dict) else None) or "default_session"
    session_dir = os.path.join(UPLOAD_DIR, target_id)
    if os.path.exists(session_dir):
        shutil.rmtree(session_dir, ignore_errors=True)
    if target_id in session_store:
        del session_store[target_id]
    session_store_registry.invalidate(target_id)
    print(f"[Reset] Cleared session '{target_id}' files and cache.")
    return {"status": "cleared", "session_id": target_id}

@app.delete("/api/session/{session_id}/file")
async def delete_session_file(session_id: str, filename: str):
    """Removes a specific file from disk and memory for a session."""
    session_dir = os.path.join(UPLOAD_DIR, session_id)
    file_path = os.path.join(session_dir, filename)
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception as e:
            print(f"[Delete File Error] {e}")
    if session_id in session_store:
        session_store[session_id]["sql_files"] = [
            f for f in session_store[session_id].get("sql_files", []) if os.path.basename(f) != filename
        ]
        session_store[session_id]["rag_files"] = [
            f for f in session_store[session_id].get("rag_files", []) if os.path.basename(f) != filename
        ]
    session_store_registry.invalidate(session_id)
    print(f"[Delete] Removed '{filename}' from session '{session_id}'.")
    return {"status": "deleted", "filename": filename}

@app.post("/api/upload")
async def upload_files(
    session_id: str = Form("default_session"),
    sql_files: Optional[List[UploadFile]] = File(None),
    rag_files: Optional[List[UploadFile]] = File(None),
):
    session_dir = os.path.join(UPLOAD_DIR, session_id)
    os.makedirs(session_dir, exist_ok=True)

    saved_sql = []
    if sql_files:
        for f in sql_files:
            if f and f.filename:
                dest = os.path.join(session_dir, f.filename)
                with open(dest, "wb") as buffer:
                    shutil.copyfileobj(f.file, buffer)
                saved_sql.append(dest)

    saved_rag = []
    if rag_files:
        for f in rag_files:
            if f and f.filename:
                dest = os.path.join(session_dir, f.filename)
                with open(dest, "wb") as buffer:
                    shutil.copyfileobj(f.file, buffer)
                saved_rag.append(dest)

    # Refresh session files
    files = get_session_files(session_id)
    if saved_sql:
        files["sql_files"] = list(dict.fromkeys(files["sql_files"] + saved_sql))
    if saved_rag:
        files["rag_files"] = list(dict.fromkeys(files["rag_files"] + saved_rag))
    session_store[session_id] = files

    print(f"[Upload] Session '{session_id}' now has {len(files['sql_files'])} SQL files and {len(files['rag_files'])} RAG files.")

    return {
        "message": "Sources uploaded successfully",
        "session_id": session_id,
        "sql_files_processed": len(files["sql_files"]),
        "rag_files_processed": len(files["rag_files"]),
        "sql_files": [os.path.basename(p) for p in files["sql_files"]],
        "rag_files": [os.path.basename(p) for p in files["rag_files"]],
    }

@app.post("/api/query")
async def execute_query(req: QueryRequest):
    if not req.user_query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    session_files = get_session_files(req.session_id)
    print(f"[Query] Invoking with query: '{req.user_query}' for session '{req.session_id}'")
    print(f"[Query] Files: SQL={session_files.get('sql_files')} | RAG={session_files.get('rag_files')}")

    app_graph = build_master_fusion_graph()
    
    try:
        result = app_graph.invoke({
            "user_query": req.user_query,
            "session_id": req.session_id,
            "sql_files": session_files.get("sql_files", []),
            "rag_files": session_files.get("rag_files", []),
        })

        return {
            "status": "success",
            "route_intent": result.get("route_intent", "CHAT"),
            "final_response": result.get("final_response", "No answer generated."),
            "generated_sql": result.get("generated_sql"),
            "sql_raw_result": result.get("sql_raw_result"),
            "retrieved_chunks": result.get("retrieved_chunks") or [],
            "sql_output": result.get("sql_output"),
            "rag_output": result.get("rag_output"),
        }
    except Exception as e:
        print(f"[Query Error] {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
