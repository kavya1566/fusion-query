# FusionQuery

### Hybrid AI Query Engine for Structured & Unstructured Data

FusionQuery is a Hybrid AI query platform that enables natural language querying across relational datasets and documents through a unified interface. It combines Text2SQL, Retrieval-Augmented Generation (RAG), and LangGraph-based orchestration to answer structured, unstructured, and hybrid queries within a single workflow.

**Tech Stack:** LangGraph • Ollama • Qdrant • DuckDB • Streamlit • Docker

## Project Overview

Organizations often store information across multiple formats. Structured data resides in relational tables, while reports, manuals, and technical documentation exist as unstructured documents. Querying these sources typically requires separate systems, forcing users to switch between SQL-based analytics and document search.

FusionQuery addresses this by providing a unified natural language interface for both structured and unstructured data. The system automatically determines the most appropriate execution strategy for each query—Text2SQL for relational datasets, Retrieval-Augmented Generation (RAG) for documents, or a hybrid workflow that combines both when information spans multiple sources.

Built around a LangGraph-based orchestration workflow, FusionQuery integrates routing, query execution, answer synthesis, and observability into a single modular pipeline, enabling users to ask analytical, explanatory, and mixed-information questions through one interface.

## Why FusionQuery?

Most AI-powered query systems are designed for a single type of data source. Text2SQL systems excel at retrieving structured information from relational datasets, while Retrieval-Augmented Generation (RAG) systems are optimized for extracting knowledge from unstructured documents. In real-world scenarios, however, relevant information is often distributed across both.

FusionQuery bridges this gap by unifying these capabilities within a single workflow. Instead of requiring users to choose the appropriate system, FusionQuery automatically analyzes each natural language query and routes it to the most suitable execution path. When a question spans both structured and unstructured data, the system combines the outputs of Text2SQL and RAG into a single synthesized response.

This hybrid approach enables users to interact with multiple data sources through one interface, eliminating the need to switch between independent analytical and document retrieval systems.

## Key Features

### Unified Data Ingestion
- Support for **CSV**, **SQL**, and **PDF** data sources through dedicated ingestion pipelines.
- Automated document processing with text extraction, chunking, embedding generation, and vector indexing.
- Schema inference and metadata enrichment for structured datasets.

### Intelligent Query Routing
- Automatic routing of natural language queries to **Text2SQL**, **RAG**, or **Hybrid** execution workflows.
- LangGraph-based orchestration for stateful query processing.
- Hybrid query decomposition for questions spanning multiple data sources.

### Text2SQL Pipeline
- Schema-aware SQL generation from natural language.
- SQL validation with safety checks and fuzzy literal correction.
- Query execution using an in-memory DuckDB engine with structured result rendering.

### Retrieval-Augmented Generation (RAG)
- Semantic retrieval powered by **all-MiniLM-L6-v2** embeddings and **Qdrant** vector search.
- Context-aware response generation using a locally hosted Ollama language model.
- Grounded answers based on retrieved document context.

### Hybrid Query Execution
- Unified execution of structured and unstructured retrieval pipelines.
- Intelligent synthesis of SQL results and retrieved document context into a single response.
- Prioritized use of structured data for quantitative information and document context for qualitative explanations.

### Observability & Monitoring
- Live monitoring of query execution, routing decisions, and workflow latency.
- Execution history, ingestion statistics, and retrieval insights through a dedicated monitoring dashboard.
- End-to-end execution traces for improved transparency and debugging.

### Engineering & Deployment
- Fully containerized with Docker and Docker Compose.
- Modular architecture with clear separation between UI, orchestration, ingestion, retrieval, and execution layers.
- Local-first deployment using Ollama, Qdrant, and DuckDB with no mandatory cloud dependencies.

## System Architecture

FusionQuery follows a modular, pipeline-based architecture that separates data ingestion, query orchestration, execution, retrieval, and monitoring into independent components. User queries are processed through a LangGraph-based orchestration workflow, which dynamically routes each request to the appropriate execution pipeline—Text2SQL, RAG, or Hybrid—before returning a unified response.

This modular design improves maintainability, enables independent evolution of individual components, and allows additional data sources or execution strategies to be integrated with minimal changes to the overall system.

> **High-Level Architecture**
![Architecture Diagram](image.png)

## Technology Stack

| Layer | Technology | Purpose |
|-------|------------|---------|
| Frontend | Streamlit | Interactive web interface |
| Workflow Orchestration | LangGraph | Stateful query routing and execution workflow |
| Large Language Model | Ollama (Qwen2.5:7B) | Natural language understanding, SQL generation, and response synthesis |
| Embedding Model | all-MiniLM-L6-v2 | Semantic embedding generation for document retrieval |
| Vector Database | Qdrant | Storage and semantic retrieval of document embeddings |
| SQL Engine | DuckDB | In-memory SQL query execution |
| Data Processing | Pandas | Data loading and transformation |
| Document Processing | PyMuPDF | PDF text extraction |
| Configuration | Python + Environment Variables | Centralized application configuration |
| Containerization | Docker & Docker Compose | Local development and deployment |

## Project Structure

```text
FusionQuery/
├── app.py                  # Streamlit entry point
├── config/                 # Application configuration
├── database/               # Database integrations
├── services/
│   ├── embeddings/         # Embedding generation
│   ├── ingestion/          # PDF ingestion pipeline
│   ├── llm/                # LLM and synthesis services
│   ├── query/              # Routing and orchestration
│   └── text2sql/           # Text2SQL pipeline
├── ui/                     # Streamlit pages
├── utils/                  # Shared utilities
├── docs/                   # Project documentation
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## Getting Started

### Prerequisites

Before running FusionQuery, ensure the following are installed:

- Python 3.11+
- Docker & Docker Compose
- Git

---

### Clone the Repository

```bash
git clone https://github.com/kavya1566/fusion-query.git
cd fusion-query
```

---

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

### Start the Application

Using Docker:

```bash
docker compose up --build
```

Once the containers are running, open:

```
http://localhost:8501
```

to access the FusionQuery web interface.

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

## Project Highlights

- Hybrid query execution across structured and unstructured data sources.
- LangGraph-based workflow orchestration with dynamic query routing.
- Schema-aware Text2SQL generation with validation and execution.
- Retrieval-Augmented Generation (RAG) powered by semantic vector search.
- Local-first architecture using Ollama, Qdrant, and DuckDB.
- Containerized deployment with Docker and Docker Compose.

## Future Roadmap

The following enhancements are planned to further improve FusionQuery:

- [ ] Evaluation framework for routing accuracy, SQL execution success, and end-to-end latency.
- [ ] Parallel execution of hybrid queries to reduce response latency.
- [ ] Semantic and adaptive document chunking strategies for improved retrieval quality.
- [ ] Support for additional structured data sources (PostgreSQL, MySQL, SQLite).
- [ ] Persistent storage for uploaded datasets and document metadata.
- [ ] Advanced query routing using LLM-assisted classification.
- [ ] Streaming responses for long-running queries.
- [ ] Expanded observability with persistent execution metrics and dashboards.
- [ ] Cloud deployment with managed vector databases and hosted LLM providers.
- [ ] Authentication and multi-user workspace support.

