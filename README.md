# AstraRAG Enterprise

**The Ultimate Multi-Tenant Agentic Hybrid Graph RAG Platform**

AstraRAG is a premium, state-of-the-art enterprise-grade Retrieval-Augmented Generation (RAG) platform. It features complete **multi-tenant logical isolation**, **multi-agent orchestration**, **hybrid vector + graph retrieval**, **active semantic memory caching**, and an **automated evaluation engine**. 

To guarantee continuous service availability and combat API quota limitations, AstraRAG operates on a **Dual-Engine LLM Strategy** using both **Google Gemini** (via `google-genai`) and **Groq Cloud** (via a custom-built, async high-performance HTTPX client).

---

## 🌌 Platform Architecture

AstraRAG integrates multiple state-of-the-art database engines, routing agents, and caching systems to deliver highly relevant, fast, and personalized answers within secure tenant boundaries.

```mermaid
graph TD
    Client[Next.js 15 Client UI] <-->|Server-Sent Events / JSON| API[FastAPI Gateway]
    
    subgraph Security & Middleware
        API --> JWT[JWT Auth & Tenant Isolation]
    end
    
    subgraph Multi-Agent Orchestrator
        JWT --> Orchestrator[Agent Orchestrator]
        Orchestrator --> Router[Router Agent]
        Orchestrator --> ShortMemory[(Redis Chat Cache)]
        Orchestrator --> LongMemory[(Postgres User Profile DB)]
    end
    
    subgraph Specialized RAG Agents
        Router -->|Semantic Vector| VectorAgent[Retrieval Agent]
        Router -->|1-Hop Entity maps| GraphAgent[Graph Agent]
        Router -->|Analytical Metadata| SQLAgent[Postgres SQL Agent]
    end
    
    subgraph Databases & Indexes
        VectorAgent --> Qdrant[(Qdrant Vector DB)]
        VectorAgent --> PG_FT[Postgres Full-Text]
        GraphAgent --> Neo4j[(Neo4j Cypher)]
        SQLAgent --> PG_Rel[(Postgres Relational DB)]
    end
    
    subgraph Dual-LLM Resiliency Engine
        Orchestrator --> LLM[LLM Client Wrapper]
        LLM -->|Primary LLM| Gemini[Google Gemini 2.5/3]
        LLM -->|Auto-Fallback on 429/Quota| Groq[Groq Cloud Llama 3.3/3.1]
    end
```

---

## 🔥 Key Platform Features

| Feature | Description | Tech Stack |
| :--- | :--- | :--- |
| **Multi-Tenant Isolation** | Strict logical database partitioning, schema isolation, and tenant-scoped Cypher & Vector filters. | PostgreSQL, Qdrant, Neo4j, JWT |
| **Dual LLM Engine** | Transparent routing and streaming between Gemini and Groq, with zero-latency automated fallback on rate limits or API outages. | `google-genai`, custom async HTTPX wrapper |
| **Multi-Agent Orchestration** | Dynamically routes queries to vector, graph, or SQL agents using LLM structured JSON output. | Router, Retrieval, Graph, and SQL Agents |
| **Hybrid Search** | Combines Qdrant dense vector search (3072 dims) with PostgreSQL Full-Text keyword queries. | Qdrant Client, PostgreSQL AsyncPG |
| **Graph RAG** | Extracts entity nodes and relationships on document ingest to build semantic networks and map out contextual networks. | Neo4j, Cypher, Graph Extractor |
| **Personalized Memory** | Short-term dialogue caching and background extraction of long-term preferences stored as system directives. | Redis Caching, Postgres Memories |
| **Automated Evaluation** | Measures RAG execution speed, context recall (Recall@K), MRR, faithfulness, and relevance using automated LLM-as-a-judge grading. | Evaluation Runner Service |

---

## 🛠️ Infrastructure Overview

The entire server environment runs locally via a highly-optimized Docker Compose orchestration setup:

- **PostgreSQL (v16)**: Relational tables for tenant data, documents, users, chat messages, long-term user memories, and evaluation logs. Includes Full-Text indexing.
- **Qdrant (v1.12)**: Cloud-native vector search engine hosting 3072-dimensional document embeddings.
- **Neo4j (v5)**: Graph Database mapping nodes (Entities) and edges (Relationships) mapped across ingested files.
- **Redis (v7)**: In-memory memory caching layer providing microsecond access to short-term conversation logs.

---

## 🚀 Quick Start Guide

To launch the full system locally, follow these standard steps:

### 1. Launch Infrastructure via Docker
Ensure Docker Desktop is running on your machine, then execute:
```bash
docker-compose up -d
```
Verify all databases are healthy:
- **Neo4j Console**: [http://localhost:7474](http://localhost:7474) (Default user: `neo4j`, pass: `astrarag_secret`)
- **Qdrant Dashboard**: [http://localhost:6333/dashboard](http://localhost:6333/dashboard)
- **Redis CLI**: `docker exec -it astrarag_redis redis-cli`

### 2. Configure Environment Variables
Copy `.env.example` to `.env` in the `backend/` directory:
```bash
cp backend/.env.example backend/.env
```
Open `backend/.env` and configure:
- `GEMINI_API_KEY`: Your Google Gemini API Key.
- `GROQ_API_KEY`: Your Groq Cloud API Key (used for LLM queries and fallback).
- `LLM_PROVIDER`: Set to `gemini` or `groq` to establish the primary engine.

### 3. Initialize & Run the Backend
Set up your Python virtual environment and run the FastAPI server:
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
- **Interactive Swagger Documentation**: [http://localhost:8000/docs](http://localhost:8000/docs)

### 4. Setup & Start the Frontend
Install Node packages and run the Next.js development server:
```bash
cd ../frontend
npm install
npm run dev
```
- **Frontend Dashboard**: [http://localhost:3000](http://localhost:3000)

---

## 📂 Repository Structure

- [**`backend/`**](file:///Users/nallellasiddartha/enterpriserag/backend/README.md): High-performance FastAPI server managing JWT auth, file ingestion, hybrid/vector/graph retrieval agents, memory extraction, evaluation runs, and dual-LLM streaming.
- [**`frontend/`**](file:///Users/nallellasiddartha/enterpriserag/frontend/README.md): Premium Next.js 15 dashboard built using TailwindCSS, TypeScript, and Zustand, supporting interactive workspace creation, real-time agent tracing, streaming chats, and evaluation reports.
- [**`docker-compose.yml`**](file:///Users/nallellasiddartha/enterpriserag/docker-compose.yml): Complete container orchestrator configuring isolated PostgreSQL, Qdrant, Neo4j, and Redis services.

---

## 🎓 Dual-LLM Resiliency Strategy

Gemini models occasionally return quota limit errors (`429 Rate Limit Exceeded`) or latency spikes in heavy-traffic environments. AstraRAG handles this elegantly:

1. **Settings configuration**: Configure `LLM_PROVIDER` inside `backend/.env` to default to `gemini` or `groq`.
2. **Transparent Interceptor**: The central `LLMClient` intercepts all requests. If the primary API returns an error or blocks, the client automatically executes the query on the fallback engine.
3. **Structured outputs alignment**: Our schema-injection engine transforms Pydantic schemas into JSON descriptions, forcing Groq's Llama models to return structured JSON perfectly aligned with Gemini's native structured outputs.
