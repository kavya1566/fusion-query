import React, { useState, useEffect, useRef } from "react";

// Minimalist SVG Icons
const UploadIcon = ({ className = "w-5 h-5 text-zinc-400" }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.5">
    <path strokeLinecap="round" strokeLinejoin="round" d="M12 16.5V3.75m0 0L7.5 8.25m4.5-4.5l4.5 4.5M3.75 18.75h16.5" />
  </svg>
);

const TrashIcon = ({ className = "w-4 h-4 text-zinc-400 hover:text-zinc-700 transition-colors" }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.5">
    <path strokeLinecap="round" strokeLinejoin="round" d="M14.74 9l-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 01-2.244 2.077H8.084a2.25 2.25 0 01-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 00-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 013.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 00-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 00-7.5 0" />
  </svg>
);

const ChevronDownIcon = ({ className = "w-4 h-4 text-zinc-500" }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.5">
    <path strokeLinecap="round" strokeLinejoin="round" d="M19.5 8.25l-7.5 7.5-7.5-7.5" />
  </svg>
);

const ArrowRightIcon = ({ className = "w-4 h-4" }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
    <path strokeLinecap="round" strokeLinejoin="round" d="M13.5 4.5L21 12m0 0l-7.5 7.5M21 12H3" />
  </svg>
);

const CopyIcon = ({ className = "w-3.5 h-3.5 text-zinc-400" }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.5">
    <path strokeLinecap="round" strokeLinejoin="round" d="M15.75 17.25v3.375c0 .621-.504 1.125-1.125 1.125h-9.75a1.125 1.125 0 01-1.125-1.125V7.875c0-.621.504-1.125 1.125-1.125H6.75a9.06 9.06 0 011.5.124m7.5 10.376h3.375c.621 0 1.125-.504 1.125-1.125V11.25c0-4.46-3.243-8.161-7.5-8.876a9.06 9.06 0 00-1.5-.124H9.375c-.621 0-1.125.504-1.125 1.125v3.5m7.5 10.375H9.375a1.125 1.125 0 01-1.125-1.125v-9.25m12 6.625v-1.875a3.375 3.375 0 00-3.375-3.375h-1.5a1.125 1.125 0 01-1.125-1.125v-1.5a3.375 3.375 0 00-3.375-3.375H9.75" />
  </svg>
);

export default function App() {
  const [activeTab, setActiveTab] = useState("workspace"); // 'sources' | 'workspace'
  const [sessionId, setSessionId] = useState(() => {
    const saved = localStorage.getItem("hybrid_ai_session_id");
    if (saved) return saved;
    const newId = `session_${Math.random().toString(36).substring(2, 9)}`;
    localStorage.setItem("hybrid_ai_session_id", newId);
    return newId;
  });

  const [uploadedSqlFiles, setUploadedSqlFiles] = useState([]);
  const [uploadedRagFiles, setUploadedRagFiles] = useState([]);
  const [isProcessing, setIsProcessing] = useState(false);

  const [queryText, setQueryText] = useState("");
  const [isExecuting, setIsExecuting] = useState(false);
  const [result, setResult] = useState(null);
  const [showTrace, setShowTrace] = useState(false);
  const [copied, setCopied] = useState(false);

  const [isDraggingSql, setIsDraggingSql] = useState(false);
  const [isDraggingRag, setIsDraggingRag] = useState(false);

  const sqlFileInputRef = useRef(null);
  const ragFileInputRef = useRef(null);

  const handleResetSession = async () => {
    try {
      await fetch(`http://localhost:8000/api/reset?session_id=${sessionId}`, {
        method: "POST",
      });
    } catch (err) {
      console.error("Failed to reset session on server:", err);
    }
    const newId = `session_${Math.random().toString(36).substring(2, 9)}`;
    localStorage.setItem("hybrid_ai_session_id", newId);
    setSessionId(newId);
    setUploadedSqlFiles([]);
    setUploadedRagFiles([]);
    setResult(null);
    setQueryText("");
  };

  const handleRemoveSqlFile = async (idx, fileName) => {
    setUploadedSqlFiles((prev) => prev.filter((_, i) => i !== idx));
    try {
      await fetch(`http://localhost:8000/api/session/${sessionId}/file?filename=${encodeURIComponent(fileName)}`, {
        method: "DELETE",
      });
    } catch (err) {
      console.error("Failed to delete SQL file:", err);
    }
  };

  const handleRemoveRagFile = async (idx, fileName) => {
    setUploadedRagFiles((prev) => prev.filter((_, i) => i !== idx));
    try {
      await fetch(`http://localhost:8000/api/session/${sessionId}/file?filename=${encodeURIComponent(fileName)}`, {
        method: "DELETE",
      });
    } catch (err) {
      console.error("Failed to delete RAG file:", err);
    }
  };

  // Sync existing session files on mount
  useEffect(() => {
    fetch(`http://localhost:8000/api/session/${sessionId}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data) {
          if (data.sql_files) {
            setUploadedSqlFiles(
              data.sql_files.map((f) => ({
                name: f.name,
                size: f.size,
                raw: null,
              }))
            );
          }
          if (data.rag_files) {
            setUploadedRagFiles(
              data.rag_files.map((f) => ({
                name: f.name,
                size: f.size,
                raw: null,
              }))
            );
          }
        }
      })
      .catch(() => {});
  }, [sessionId]);

  const formatFileSize = (bytes) => {
    if (!bytes || bytes === 0) return "0 KB";
    const kb = bytes / 1024;
    if (kb < 1024) return `${Math.round(kb)} KB`;
    return `${(kb / 1024).toFixed(1)} MB`;
  };

  // Upload Handlers
  const handleSqlSelect = (e) => {
    const files = Array.from(e.target.files || []).map((f) => ({
      name: f.name,
      size: f.size,
      raw: f,
    }));
    setUploadedSqlFiles((prev) => [...prev, ...files]);
  };

  const handleRagSelect = (e) => {
    const files = Array.from(e.target.files || []).map((f) => ({
      name: f.name,
      size: f.size,
      raw: f,
    }));
    setUploadedRagFiles((prev) => [...prev, ...files]);
  };

  const handleProcessSources = async () => {
    setIsProcessing(true);
    const formData = new FormData();
    formData.append("session_id", sessionId);

    let hasNewFiles = false;
    uploadedSqlFiles.forEach((file) => {
      if (file.raw) {
        formData.append("sql_files", file.raw);
        hasNewFiles = true;
      }
    });
    uploadedRagFiles.forEach((file) => {
      if (file.raw) {
        formData.append("rag_files", file.raw);
        hasNewFiles = true;
      }
    });

    try {
      if (hasNewFiles) {
        await fetch("http://localhost:8000/api/upload", {
          method: "POST",
          body: formData,
        });
      }
      setIsProcessing(false);
      setActiveTab("workspace");
    } catch {
      setIsProcessing(false);
      setActiveTab("workspace");
    }
  };

  const handleExecuteQuery = async (override) => {
    const q = override || queryText;
    if (!q.trim()) return;

    setIsExecuting(true);
    setResult(null);

    try {
      const res = await fetch("http://localhost:8000/api/query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_query: q,
          session_id: sessionId,
        }),
      });

      if (!res.ok) throw new Error("Query execution failed");

      const data = await res.json();
      setResult({
        intent: data.route_intent || "Hybrid",
        answer: data.final_response || "No response generated.",
        generated_sql: data.generated_sql,
        sql_raw_result: data.sql_raw_result,
        retrieved_chunks: data.retrieved_chunks || [],
        sql: data.generated_sql || data.sql_output,
        ragDocs: data.retrieved_chunks?.length ? data.retrieved_chunks : data.rag_output,
      });
    } catch (err) {
      setResult({
        intent: "Error",
        answer: "Could not connect to the backend engine. Please check that the server is running on port 8000.",
        generated_sql: null,
        sql_raw_result: null,
        retrieved_chunks: [],
        sql: null,
        ragDocs: null,
      });
    } finally {
      setIsExecuting(false);
    }
  };

  const copyAnswer = () => {
    if (!result?.answer) return;
    navigator.clipboard.writeText(result.answer);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  // Dynamic Prompt Suggestions
  const suggestions = uploadedSqlFiles.some((f) => f.name.toLowerCase().includes("mission"))
    ? [
        "How many space mission launches are recorded in the dataset?",
        "Which country had the highest number of space launches?",
        "What are the main scientific instruments of Chandrayaan-3?",
      ]
    : [
        "Give me an overview of the uploaded data.",
        "What are the key metrics and insights across these files?",
      ];

  return (
    <div className="min-h-screen bg-white text-zinc-900 font-sans antialiased flex flex-col selection:bg-zinc-100">
      
      {/* ── TOP BAR (Ultra-Minimalist Enterprise) ── */}
      <header className="sticky top-0 z-40 bg-white/80 backdrop-blur-md border-b border-zinc-200">
        <div className="max-w-5xl mx-auto px-6 h-16 flex items-center justify-between">
          
          {/* Brand */}
          <div className="flex items-center space-x-2">
            <span className="text-lg font-bold tracking-tight text-zinc-900">FusionQuery</span>
          </div>

          {/* Navigation Links with Active Underline */}
          <nav className="flex items-center space-x-8">
            <button
              onClick={() => setActiveTab("sources")}
              className={`text-sm font-medium transition-colors relative py-5 ${
                activeTab === "sources"
                  ? "text-zinc-900 font-semibold"
                  : "text-zinc-500 hover:text-zinc-800"
              }`}
            >
              Data Sources
              {activeTab === "sources" && (
                <span className="absolute bottom-0 left-0 w-full h-[2px] bg-zinc-900" />
              )}
            </button>

            <button
              onClick={() => setActiveTab("workspace")}
              className={`text-sm font-medium transition-colors relative py-5 ${
                activeTab === "workspace"
                  ? "text-zinc-900 font-semibold"
                  : "text-zinc-500 hover:text-zinc-800"
              }`}
            >
              Query Workspace
              {activeTab === "workspace" && (
                <span className="absolute bottom-0 left-0 w-full h-[2px] bg-zinc-900" />
              )}
            </button>
          </nav>

          {/* Session Isolation & Reset Action */}
          <div className="flex items-center space-x-3">
            <span className="text-[11px] font-mono text-zinc-500 bg-zinc-100 border border-zinc-200/60 px-2.5 py-1 rounded-md">
              {sessionId}
            </span>
            <button
              onClick={handleResetSession}
              title="Reset session and delete temporary uploaded files"
              className="text-xs font-medium text-zinc-600 hover:text-red-600 border border-zinc-200 hover:border-red-200 rounded-md px-3 py-1.5 transition-all flex items-center space-x-1.5 bg-white shadow-xs"
            >
              <TrashIcon className="w-3.5 h-3.5 text-zinc-400 group-hover:text-red-500" />
              <span>Reset Session</span>
            </button>
          </div>

        </div>
      </header>

      {/* ── MAIN CONTENT ── */}
      <main className="flex-1 max-w-5xl w-full mx-auto px-6 py-10">

        {/* ============================================================ */}
        {/* SECTION 1: DATA SOURCES VIEW                                 */}
        {/* ============================================================ */}
        {activeTab === "sources" && (
          <div className="space-y-8 animate-fadeIn">
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-zinc-900">Data Sources</h1>
              <p className="text-sm text-zinc-500 mt-1">
                Upload structured tables and unstructured documents for analytical querying and semantic search.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
              
              {/* COLUMN 1: Structured Tables (DuckDB) */}
              <div className="space-y-4">
                <div>
                  <h2 className="text-sm font-semibold text-zinc-900">Structured Tables (DuckDB)</h2>
                  <p className="text-xs text-zinc-500">CSV, SQLite</p>
                </div>

                {/* Upload Box */}
                <div
                  onDragOver={(e) => { e.preventDefault(); setIsDraggingSql(true); }}
                  onDragLeave={() => setIsDraggingSql(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setIsDraggingSql(false);
                    if (e.dataTransfer.files) {
                      const files = Array.from(e.dataTransfer.files).map((f) => ({
                        name: f.name,
                        size: f.size,
                        raw: f,
                      }));
                      setUploadedSqlFiles((prev) => [...prev, ...files]);
                    }
                  }}
                  onClick={() => sqlFileInputRef.current?.click()}
                  className={`border border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
                    isDraggingSql
                      ? "border-zinc-900 bg-zinc-50"
                      : "border-zinc-300 hover:border-zinc-400 bg-white"
                  }`}
                >
                  <input
                    type="file"
                    ref={sqlFileInputRef}
                    onChange={handleSqlSelect}
                    multiple
                    accept=".csv,.sqlite,.db"
                    className="hidden"
                  />
                  <UploadIcon className="w-6 h-6 mx-auto text-zinc-400 mb-2" />
                  <p className="text-xs font-medium text-zinc-800">Upload CSV files</p>
                  <p className="text-[11px] text-zinc-400 mt-0.5">or drag and drop here</p>
                </div>

                {/* File List */}
                <div className="divide-y divide-zinc-100 border-t border-zinc-100">
                  {uploadedSqlFiles.map((file, idx) => (
                    <div key={idx} className="flex items-center justify-between py-2.5 text-xs">
                      <div className="truncate pr-4">
                        <span className="font-medium text-zinc-800 block truncate">{file.name}</span>
                        <span className="text-[11px] text-zinc-400">{formatFileSize(file.size)}</span>
                      </div>
                      <button
                        onClick={() => handleRemoveSqlFile(idx, file.name)}
                        className="p-1 text-zinc-400 hover:text-zinc-800 transition-colors"
                      >
                        <TrashIcon className="w-4 h-4" />
                      </button>
                    </div>
                  ))}
                  {uploadedSqlFiles.length === 0 && (
                    <p className="text-xs text-zinc-400 py-3 italic">No structured tables added.</p>
                  )}
                </div>
              </div>

              {/* COLUMN 2: Documents (Qdrant Vector) */}
              <div className="space-y-4">
                <div>
                  <h2 className="text-sm font-semibold text-zinc-900">Documents (Qdrant Vector)</h2>
                  <p className="text-xs text-zinc-500">PDF, TXT</p>
                </div>

                {/* Upload Box */}
                <div
                  onDragOver={(e) => { e.preventDefault(); setIsDraggingRag(true); }}
                  onDragLeave={() => setIsDraggingRag(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setIsDraggingRag(false);
                    if (e.dataTransfer.files) {
                      const files = Array.from(e.dataTransfer.files).map((f) => ({
                        name: f.name,
                        size: f.size,
                        raw: f,
                      }));
                      setUploadedRagFiles((prev) => [...prev, ...files]);
                    }
                  }}
                  onClick={() => ragFileInputRef.current?.click()}
                  className={`border border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
                    isDraggingRag
                      ? "border-zinc-900 bg-zinc-50"
                      : "border-zinc-300 hover:border-zinc-400 bg-white"
                  }`}
                >
                  <input
                    type="file"
                    ref={ragFileInputRef}
                    onChange={handleRagSelect}
                    multiple
                    accept=".pdf,.txt,.docx"
                    className="hidden"
                  />
                  <UploadIcon className="w-6 h-6 mx-auto text-zinc-400 mb-2" />
                  <p className="text-xs font-medium text-zinc-800">Upload documents</p>
                  <p className="text-[11px] text-zinc-400 mt-0.5">or drag and drop here</p>
                </div>

                {/* File List */}
                <div className="divide-y divide-zinc-100 border-t border-zinc-100">
                  {uploadedRagFiles.map((file, idx) => (
                    <div key={idx} className="flex items-center justify-between py-2.5 text-xs">
                      <div className="truncate pr-4">
                        <span className="font-medium text-zinc-800 block truncate">{file.name}</span>
                        <span className="text-[11px] text-zinc-400">{formatFileSize(file.size)}</span>
                      </div>
                      <button
                        onClick={() => handleRemoveRagFile(idx, file.name)}
                        className="p-1 text-zinc-400 hover:text-zinc-800 transition-colors"
                      >
                        <TrashIcon className="w-4 h-4" />
                      </button>
                    </div>
                  ))}
                  {uploadedRagFiles.length === 0 && (
                    <p className="text-xs text-zinc-400 py-3 italic">No documents added.</p>
                  )}
                </div>
              </div>

            </div>

            {/* Primary Action Button */}
            <div className="pt-6 border-t border-zinc-200 flex justify-end">
              <button
                onClick={handleProcessSources}
                disabled={isProcessing || (uploadedSqlFiles.length === 0 && uploadedRagFiles.length === 0)}
                className="bg-zinc-900 hover:bg-black disabled:bg-zinc-300 text-white text-xs font-medium px-5 py-2.5 rounded-md transition-colors shadow-xs"
              >
                {isProcessing ? "Processing..." : "Process Data Sources"}
              </button>
            </div>

          </div>
        )}

        {/* ============================================================ */}
        {/* SECTION 2: QUERY WORKSPACE VIEW                              */}
        {/* ============================================================ */}
        {activeTab === "workspace" && (
          <div className="space-y-8 animate-fadeIn">
            
            {/* Status Line */}
            <div className="text-xs text-zinc-500 font-medium">
              Active Sources:{" "}
              <span className="text-zinc-800 font-semibold">
                {uploadedSqlFiles.length} {uploadedSqlFiles.length === 1 ? "CSV Table" : "CSV Tables"}
              </span>
              ,{" "}
              <span className="text-zinc-800 font-semibold">
                {uploadedRagFiles.length} {uploadedRagFiles.length === 1 ? "PDF Document" : "PDF Documents"}
              </span>
            </div>

            {/* Query Box */}
            <div className="border border-zinc-200 rounded-lg p-4 bg-white shadow-xs focus-within:border-zinc-400 transition-colors">
              <textarea
                value={queryText}
                onChange={(e) => setQueryText(e.target.value)}
                onKeyDown={(e) => {
                  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
                    e.preventDefault();
                    handleExecuteQuery();
                  }
                }}
                placeholder="Ask a question across your structured tables and documents..."
                rows={3}
                className="w-full resize-none text-sm text-zinc-900 placeholder-zinc-400 focus:outline-none bg-transparent leading-relaxed"
              />

              <div className="flex items-center justify-between pt-3 border-t border-zinc-100 mt-2">
                <span className="text-[11px] text-zinc-400">
                  Ctrl + Enter to run
                </span>

                <button
                  onClick={() => handleExecuteQuery()}
                  disabled={isExecuting || !queryText.trim()}
                  className="bg-zinc-900 hover:bg-black disabled:bg-zinc-200 disabled:text-zinc-400 text-white text-xs font-medium px-4 py-2 rounded-md transition-colors flex items-center space-x-1.5"
                >
                  <span>{isExecuting ? "Executing..." : "Execute"}</span>
                  {!isExecuting && <ArrowRightIcon className="w-3.5 h-3.5" />}
                </button>
              </div>
            </div>

            {/* Suggestions */}
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-zinc-400 mr-1">Suggestions:</span>
              {suggestions.map((s, idx) => (
                <button
                  key={idx}
                  onClick={() => {
                    setQueryText(s);
                    handleExecuteQuery(s);
                  }}
                  className="text-xs text-zinc-600 hover:text-zinc-900 border border-zinc-200 hover:border-zinc-300 rounded-full px-3 py-1 bg-white transition-colors"
                >
                  {s}
                </button>
              ))}
            </div>

            {/* Loading Indicator */}
            {isExecuting && (
              <div className="py-12 text-center text-xs text-zinc-500 animate-pulse">
                Analyzing request and synthesizing response across engines...
              </div>
            )}

            {/* Results Section */}
            {result && !isExecuting && (
              <div className="border border-zinc-200 rounded-lg p-6 bg-white shadow-xs space-y-6 animate-fadeIn">
                
                {/* Result Header */}
                <div className="flex items-center justify-between border-b border-zinc-100 pb-4">
                  <div className="flex items-center space-x-2">
                    <span className="text-xs font-medium text-zinc-500">Query Intent:</span>
                    <span className="text-xs font-semibold px-2 py-0.5 rounded bg-zinc-100 text-zinc-800">
                      {result.intent}
                    </span>
                  </div>

                  <button
                    onClick={copyAnswer}
                    className="flex items-center space-x-1 text-xs text-zinc-500 hover:text-zinc-800 transition-colors"
                  >
                    <CopyIcon className="w-3.5 h-3.5" />
                    <span>{copied ? "Copied" : "Copy"}</span>
                  </button>
                </div>

                {/* Answer Area */}
                <div className="text-base text-zinc-900 leading-relaxed whitespace-pre-line font-normal">
                  {result.answer}
                </div>

                {/* Collapsible Execution Trace Drawer */}
                <div className="pt-4 border-t border-zinc-100">
                  <button
                    onClick={() => setShowTrace(!showTrace)}
                    className="flex items-center justify-between w-full text-xs font-medium text-zinc-500 hover:text-zinc-800 py-1 transition-colors"
                  >
                    <div className="flex items-center space-x-2">
                      <span className="font-semibold text-zinc-700">Execution Details & Trace</span>
                      {result.generated_sql && (
                        <span className="bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px] px-1.5 py-0.5 rounded font-mono">
                          DuckDB SQL
                        </span>
                      )}
                      {result.retrieved_chunks && result.retrieved_chunks.length > 0 && (
                        <span className="bg-indigo-50 text-indigo-700 border border-indigo-200 text-[10px] px-1.5 py-0.5 rounded font-mono">
                          {result.retrieved_chunks.length} Qdrant {result.retrieved_chunks.length === 1 ? "Chunk" : "Chunks"}
                        </span>
                      )}
                    </div>
                    <ChevronDownIcon className={`w-4 h-4 transition-transform ${showTrace ? "rotate-180" : ""}`} />
                  </button>

                  {showTrace && (
                    <div className="mt-4 pt-4 border-t border-zinc-100 space-y-5 text-xs">
                      {/* DuckDB Panel */}
                      {result.generated_sql && (
                        <div className="space-y-2">
                          <div className="flex items-center justify-between">
                            <span className="text-[11px] font-semibold text-zinc-500 uppercase tracking-wider font-mono">
                              DuckDB Generated SQL Query
                            </span>
                            {result.sql_raw_result && (
                              <span className="text-[10px] text-zinc-400 font-mono">
                                Raw Result: {result.sql_raw_result.length > 60 ? result.sql_raw_result.substring(0, 60) + "..." : result.sql_raw_result}
                              </span>
                            )}
                          </div>
                          <div className="bg-zinc-950 border border-zinc-800 rounded-lg p-3.5 overflow-x-auto shadow-xs">
                            <pre className="text-emerald-400 font-mono text-xs leading-relaxed">
                              {result.generated_sql}
                            </pre>
                          </div>
                          {result.sql_raw_result && (
                            <div className="bg-zinc-900/60 border border-zinc-800/80 rounded-md p-2.5">
                              <span className="text-[10px] uppercase tracking-wider text-zinc-400 font-semibold block mb-1">
                                Raw DuckDB Output
                              </span>
                              <pre className="text-zinc-300 font-mono text-[11px] overflow-x-auto whitespace-pre-wrap">
                                {result.sql_raw_result}
                              </pre>
                            </div>
                          )}
                        </div>
                      )}

                      {/* Qdrant Panel */}
                      {result.retrieved_chunks && result.retrieved_chunks.length > 0 && (
                        <div className="space-y-2.5">
                          <div className="flex items-center justify-between">
                            <span className="text-[11px] font-semibold text-zinc-500 uppercase tracking-wider font-mono">
                              Qdrant Retrieved Document Chunks ({result.retrieved_chunks.length})
                            </span>
                          </div>
                          <div className="space-y-2.5">
                            {result.retrieved_chunks.map((chunk, idx) => (
                              <div
                                key={idx}
                                className="bg-zinc-900 border border-zinc-800 rounded-lg p-3.5 text-zinc-300 shadow-xs"
                              >
                                <div className="flex items-center justify-between mb-1.5 pb-1 border-b border-zinc-800/70">
                                  <span className="text-[10px] font-semibold text-emerald-400 uppercase tracking-wider font-mono">
                                    Chunk #{idx + 1}
                                  </span>
                                  <span className="text-[10px] text-zinc-500 font-mono">
                                    {chunk.length} chars
                                  </span>
                                </div>
                                <p className="font-mono text-xs whitespace-pre-wrap leading-relaxed text-zinc-300">
                                  {chunk}
                                </p>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Fallback if neither SQL nor chunks exist */}
                      {!result.generated_sql && (!result.retrieved_chunks || result.retrieved_chunks.length === 0) && (
                        <div className="bg-zinc-50 border border-zinc-200 rounded-md p-3 text-zinc-500 text-xs italic">
                          No raw SQL queries or retrieved vector chunks generated for this route intent ({result.intent}).
                        </div>
                      )}
                    </div>
                  )}
                </div>

              </div>
            )}

          </div>
        )}

      </main>

    </div>
  );
}
