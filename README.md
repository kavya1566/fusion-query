# FusionQuery

### Hybrid AI Query Engine for Structured & Unstructured Data



**Tech Stack:** 

## Project Overview


## Why FusionQuery?



## Key Features



## System Architecture



## Technology Stack


## Project Structure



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


