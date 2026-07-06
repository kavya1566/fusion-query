# FusionQuery Architecture

This document provides an overview of the internal architecture of **FusionQuery**, a hybrid AI query platform that enables natural language querying across both structured datasets and unstructured documents.

FusionQuery is designed around a modular architecture where data ingestion, query orchestration, execution pipelines, retrieval, and monitoring are separated into independent components. A LangGraph-based workflow coordinates the execution of every query by dynamically selecting the appropriate processing pipeline based on user intent.

---

# System Architecture

FusionQuery is organized into six primary architectural layers:

- **User Interface**
- **Query Orchestration**
- **Execution Pipelines**
- **Data Layer**
- **AI Services**
- **Observability**

Each layer has a clearly defined responsibility and communicates through well-defined interfaces, allowing individual components to evolve independently while keeping the overall workflow modular and maintainable.

> **Insert High-Level Architecture Diagram Here**

---

# High-Level Workflow

Every query follows the same execution lifecycle regardless of its execution strategy.

1. The user submits a natural language query through the Streamlit interface.
2. The Query Engine initializes the workflow.
3. LangGraph orchestrates the query execution.
4. The Query Router determines the appropriate execution strategy.
5. The selected execution pipeline processes the request.
6. The final response is returned to the user interface.
7. Execution metadata is recorded for monitoring.

> **Insert Sequence Diagram Here**

---

# Core Components

## User Interface

The User Interface provides the primary interaction layer for FusionQuery. Built with Streamlit, it enables users to upload datasets and documents, execute natural language queries, and inspect execution results through dedicated monitoring views.

---

## Query Engine

The Query Engine acts as the central entry point for every request. It initializes the workflow state, invokes the LangGraph orchestration layer, and returns standardized responses to the user interface.

---

## LangGraph Orchestration

LangGraph coordinates the complete lifecycle of every query using a stateful workflow. It manages routing, execution, monitoring, and state propagation while keeping the orchestration logic independent of individual execution pipelines.

---

## Query Router

The Query Router analyzes incoming natural language queries and selects one of three execution strategies:

- **Text2SQL** for structured analytical queries.
- **Retrieval-Augmented Generation (RAG)** for document-based questions.
- **Hybrid** for queries requiring information from both structured and unstructured data sources.

---

## Text2SQL Pipeline

Processes analytical queries over structured datasets by converting natural language into SQL, validating the generated query, executing it against DuckDB, and returning structured results.

---

## Retrieval-Augmented Generation (RAG)

Processes document-based questions by retrieving semantically relevant document chunks from Qdrant and providing them as context to the language model for grounded response generation.

---

## Hybrid Pipeline

Processes queries requiring both analytical and contextual information by executing the Text2SQL and RAG pipelines before synthesizing their outputs into a unified response.

---

## Observability

The monitoring subsystem records execution metadata, routing decisions, latency, and workflow activity, providing visibility into the behavior of the overall system.

---

# Execution Pipelines

## Text2SQL Pipeline

The Text2SQL pipeline is responsible for answering analytical questions over structured datasets.

```text
Natural Language Query
          │
          ▼
Schema-Aware Prompt Builder
          │
          ▼
      Ollama LLM
          │
          ▼
    SQL Validation
          │
          ▼
       DuckDB
          │
          ▼
 Structured Result
```

---

## Retrieval-Augmented Generation (RAG)

The RAG pipeline retrieves relevant document context before generating a grounded response.

```text
Natural Language Query
          │
          ▼
   Query Embedding
          │
          ▼
 Qdrant Vector Search
          │
          ▼
Retrieved Chunks
          │
          ▼
      Ollama LLM
          │
          ▼
 Grounded Response
```

---

## Hybrid Pipeline

The Hybrid pipeline combines structured querying and semantic retrieval into a single workflow.

```text
Natural Language Query
          │
          ▼
   Query Decomposer
          │
   ┌──────┴──────┐
   ▼             ▼
Text2SQL       RAG
   │             │
   └──────┬──────┘
          ▼
 Answer Synthesis
          │
          ▼
  Final Response
```

---

# Design Decisions

## Why LangGraph?

LangGraph was selected to orchestrate the complete query lifecycle through a stateful workflow. It provides a clean separation between orchestration logic and execution logic while making the system easier to extend with additional execution strategies.

---

## Why a Hybrid Architecture?

Structured datasets and unstructured documents require fundamentally different retrieval mechanisms. FusionQuery combines both behind a unified natural language interface, allowing users to query heterogeneous data sources without selecting the underlying execution strategy.

---

## Why DuckDB?

DuckDB provides an embedded analytical database capable of executing SQL directly over uploaded datasets without requiring an external database server. This makes it well suited for interactive analytical workloads and local development.

---

## Why Qdrant?

Qdrant was selected as the vector database because it is optimized for semantic similarity search, enabling efficient retrieval of relevant document chunks during the RAG workflow.

---

## Why Ollama?

Running the language model through Ollama enables local inference without relying on external APIs. This keeps the application self-contained while allowing different open-source models to be used with minimal configuration.

---

# Future Improvements

Potential future enhancements include:

- Parallel execution of Hybrid queries to reduce latency.
- Evaluation framework for routing accuracy and response latency.
- Support for additional structured data sources such as PostgreSQL and MySQL.
- Semantic and adaptive document chunking strategies.
- Persistent storage for uploaded datasets and execution history.
- Cloud deployment using managed vector databases and hosted LLM providers.