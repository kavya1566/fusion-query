# FusionQuery

### Hybrid Generative AI Query Engine for Structured & Unstructured Data

## Project Overview

FusionQuery is a hybrid Generative AI query engine that bridges structured datasets and unstructured document knowledge bases.

Built with LangGraph, DuckDB, Qdrant, and Ollama, it supports natural-language querying across CSV, SQLite, PDF, and TXT data sources. Queries are classified and routed to specialized SQL, RAG, hybrid, or conversational workflows.

## Key Features

- Natural-language querying over CSV, SQLite, PDF, and TXT files
- Intent-based routing across SQL, RAG, HYBRID, and CHAT workflows
- Schema-aware Text-to-SQL generation
- SQL validation using SQLGlot before DuckDB execution
- Self-correction and retry handling for SQL generation
- Corrective RAG with relevance grading and query rewriting
- Parallel SQL and RAG execution for hybrid queries
- Local LLM inference using Ollama
- Inspection of generated SQL, raw SQL results, retrieved chunks, and execution traces
- Session-based handling of uploaded data sources

## System Architecture

FusionQuery follows a hierarchical orchestration architecture:

1. The user submits a natural-language query.
2. FastAPI receives the request and loads the active session data.
3. A master LangGraph classifier identifies the query intent.
4. The query is routed to one of the following workflows:
   - **SQL:** Text-to-SQL generation, validation, retry, and DuckDB execution
   - **RAG:** Vector retrieval, relevance grading, query rewriting, and answer generation
   - **HYBRID:** SQL and RAG branches execute independently and their outputs are synthesized
   - **CHAT:** Direct conversational response
5. A synthesis node combines the relevant outputs.
6. The frontend displays the final answer and execution details.

<p align="center">
  <img src="assets/architecture.png" alt="FusionQuery System Architecture" width="900">
</p>

## Technology Stack

| Category | Technologies |
|---|---|
| Language | Python |
| Backend | FastAPI, Uvicorn |
| Orchestration | LangGraph, LangChain |
| LLM | Ollama |
| Structured Data | DuckDB |
| SQL Validation | SQLGlot |
| Vector Database | Qdrant |
| Embeddings | FastEmbed |
| Frontend | React, Vite, Tailwind CSS |
| Containerization | Docker, Docker Compose |

## Project Structure

```text
fusion-query/
├── hybrid_fusion/       # Master orchestration graph
├── text2sql/            # Text-to-SQL workflow
├── rag/                 # Corrective RAG workflow
├── ingestion/           # SQL and document ingestion
├── src/                 # React frontend
├── tests/               # Tests
├── server.py            # FastAPI application
├── main.py              # CLI entry point
├── Dockerfile
├── docker-compose.yml
└── requirements.txt




## Setup section

Your existing setup is good, but make it more readable:

```markdown
## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 18+
- npm
- Ollama
- Docker and Docker Compose (optional)

### Clone the Repository

```bash
git clone https://github.com/kavya1566/fusion-query.git
cd fusion-query
### Configure Environment Variables

Create a `.env` file in the project root.

```env
OLLAMA_MODEL=qwen2.5:7b

QDRANT_HOST=qdrant
QDRANT_PORT=6333

CHUNK_SIZE=500
CHUNK_OVERLAP=100

TOP_K=5
```

> A sample configuration is provided in `.env.example`.

---

### Running the Application

#### Option A: Local Development Mode

**1. Start the Backend**

Open PowerShell in the project directory:

```powershell
# Activate the Python virtual environment
.\venv\Scripts\Activate.ps1

# Install Python dependencies
pip install -r requirements.txt
pip install pypdf

# Start the FastAPI server
python server.py
```

Backend URL:

```text
http://localhost:8000
```

**2. Start the Frontend**

Open a second terminal in the project directory:

```bash
npm install
npm run dev
```

Frontend URL:

```text
http://localhost:5173
```

#### Option B: Containerized Deployment

Ensure Docker Desktop is running, then execute:

```bash
docker compose up --build
```

Access the application at:

```text
http://localhost:8501
```

> The exposed port may vary depending on the configuration in `docker-compose.yml`.

## Usage

FusionQuery follows a simple three-step workflow:

1. **Upload Data Sources**
   - CSV or SQL files for structured querying
   - PDF documents for semantic retrieval

2. **Ask Natural Language Questions**
   - Analytical queries
   - Document-based questions
   - Hybrid queries spanning both data sources

3. **Review Results**
   - Generated SQL (when applicable)
   - Retrieved document context
   - Final synthesized answer
   - Execution trace and routing information


## Usage

> Documentation and sample datasets will be added in a future update.

## Limitations

- Results depend on the quality of the local LLM
- Complex SQL queries may require retries or manual refinement
- Retrieval quality depends on document chunking and embedding quality
- The current implementation is intended primarily for local or controlled usage

## Future Improvements

- Persistent user authentication and workspace management
- Support for additional database systems
- Improved evaluation metrics for SQL accuracy and retrieval quality
- Streaming responses and execution status updates
- More robust query and document evaluation pipelines

## License

This project is licensed under the MIT License.


