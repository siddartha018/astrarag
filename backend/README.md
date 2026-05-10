# AstraRAG Backend

**High-Performance Multi-Tenant Agentic Graph RAG Gateway**

The AstraRAG backend is written in Python using **FastAPI** and is fully asynchronous, utilizing standard database operations, high-performance background worker queues, and structured LLM integrations. 

---

## 🏛️ Codebase Structure

The backend application is structured to enforce separation of concerns, clean routing, and secure tenant scoping across all ingestion, retrieval, and synthesis pathways:

```
backend/
├── app/
│   ├── api/                   # Router declarations and API endpoint controllers
│   │   └── v1/
│   │       ├── auth.py        # Registration, Tenant Creation, and JWT Login
│   │       ├── chat.py        # Multi-agent queries, Server-Sent Events streams
│   │       ├── documents.py   # Ingestion, status tracking, chunk logs
│   │       └── evaluation.py  # Evaluation triggers, reports, metrics
│   ├── core/                  # Core modules
│   │   ├── config.py          # Settings and validation schema (Pydantic Settings)
│   │   ├── security.py        # Hashing and JWT token logic
│   │   └── llm.py             # Unified LLM client wrapping Gemini & Groq
│   ├── models/                # SQLAlchemy database schemas
│   │   ├── tenant.py          # Multi-tenant scoping definitions
│   │   ├── user.py            # User credentials, roles (RBAC)
│   │   ├── document.py        # File metadata, statuses, chunk statistics
│   │   ├── chunk.py           # Ingested text passages with page mapping
│   │   ├── conversation.py    # Chat rooms/sessions
│   │   ├── message.py         # SSE trace schemas, chat messages, citations
│   │   ├── memory.py          # Long-term preference vectors
│   │   └── evaluation.py      # Metric summaries, latency records, test details
│   ├── ingestion/             # Ingestion pipelines
│   │   ├── parser.py          # PDF/TXT extraction with document structure
│   │   ├── chunker.py         # Overlapping character token separators
│   │   └── embedder.py        # Multimodal 3072-dim vector generation (Gemini Embeddings)
│   ├── retrieval/             # Advanced text-search pipelines
│   │   ├── vector_search.py   # Strict tenant-isolated Qdrant queries
│   │   └── hybrid.py          # Hybrid rankers blending Vector & Postgres Full-Text
│   ├── graph/                 # Knowledge Graph pipelines
│   │   ├── neo4j_client.py    # Async connection pool and Cypher transactions
│   │   ├── extractor.py       # Ingest-time entity & relation extractor
│   │   └── graph_retrieval.py # Context-time 1-hop subgraph aggregator
│   ├── agents/                # LLM-guided specialized agent services
│   │   ├── router_agent.py    # Structured JSON routing decision maker
│   │   ├── retrieval_agent.py # Context retriever
│   │   ├── sql_agent.py       # postgresql metadata analyzer
│   │   └── orchestrator.py    # Orchestrator, stream synthesis
│   ├── memory/                # Semantic memories
│   │   ├── short_term.py      # Redis cache history manager
│   │   └── long_term.py       # Postgres preferences extractor
│   └── evaluation/            # Automated automated scoring
│       └── runner.py          # recall@K, faithfulness, and relevance evaluators
├── requirements.txt           # Active server package installations
└── docker-compose.yml         # Containerized local datastores
```

---

## 🔒 Multi-Tenant Security & Isolation

Multi-tenancy is treated as a top-priority security constraint in AstraRAG. No data leakage can occur between tenants.

1. **Relational PostgreSQL Isolation**: Every database table contains a `tenant_id` field. Every SQLAlchemy query filters results by checking `WHERE tenant_id = :tenant_id`.
2. **Vector Qdrant Isolation**: Ingested chunks are stored within a unified collection, but search queries utilize Qdrant's payload filtering to restrict searches:
   ```python
   # Inside vector_search.py
   filter=models.Filter(
       must=[
           models.FieldCondition(
               key="tenant_id",
               match=models.MatchValue(value=tenant_id),
           )
       ]
   )
   ```
3. **Graph Neo4j Isolation**: Every entity node and relationship edge stores a `tenant_id` property. When traversing or reading 1-hop subgraphs, the Cypher queries are fully locked to the active tenant:
   ```cypher
   MATCH (e:Entity {tenant_id: $tenant_id}) WHERE toLower(e.name) CONTAINS toLower($name)
   MATCH (e)-[r]->(neighbor:Entity {tenant_id: $tenant_id})
   RETURN e, r, neighbor
   ```

---

## 🧠 Multi-Agent Orchestration Flow

AstraRAG does not rely on a basic "retrieve-and-summarize" flow. Instead, a master orchestrator (`AgentOrchestrator`) delegates tasks to specialized query agents:

1. **Router Agent**: Analyzes the query using LLM structured outputs, classifying it as a semantic lookup, relational statistical query, graph linkage map, or a combination.
2. **Retrieval Agent**: Triggers parallel vector searches (Qdrant) and full-text keyword searches (PostgreSQL) and scores matches to extract high-relevance paragraphs.
3. **Graph Agent**: Recognizes entities inside the question, performs fuzzy matches on Neo4j indexes, and extracts the 1-hop neighborhood of matching nodes.
4. **Postgres SQL Agent**: Converts relational queries ("how many files have been uploaded?") safely into standard SQLAlchemy queries, restricting actions entirely to read-only statements filtered by the tenant UUID.
5. **Memory Injector**: Intercepts queries, loading recent history from Redis and matching user preferences from long-term memory to customize response synthesis.

---

## 🏎️ Dual-Engine LLM Fallback (Gemini + Groq)

To eliminate service down-times and circumvent Gemini rate limits, AstraRAG uses our unified `llm_client` wrapper:

- **Google Gemini**: Standard engine powering advanced text processing and 3072-dimensional embeddings.
- **Groq Cloud**: Lightning-fast fallback engine running production open-weight models (e.g. `llama-3.3-70b-versatile`).

```mermaid
sequenceDiagram
    participant App as Service Code
    participant Client as LLMClient Wrapper
    participant Gem as Gemini API (Primary)
    participant Groq as Groq API (Fallback)

    App->>Client: generate_content(prompt, response_schema)
    Client->>Gem: Execute GenAI Call
    alt Gemini succeeds
        Gem-->>Client: Return Response/Stream Chunks
        Client-->>App: Parse & Return data
    else Gemini fails (Quota Exceeded / 429 / Outage)
        Gem-->>Client: Throw Exception
        Client->>Client: Intercept Exception
        Client->>Groq: Generate alternative call (Inject schema in prompt)
        Groq-->>Client: Return structured response JSON
        Client-->>App: Parse & Return data (No service interruption!)
    end
```

Our structured output parsing automatically maps incoming JSON representations back to Pydantic objects, guaranteeing schema integrity regardless of which provider handles the prompt.

---

## 📊 Automated Evaluation Framework

AstraRAG features an automated testing and reporting suite (`EvaluationRunner`) to audit model performance and track model degradation:

- **Recall@K**: Measures context retrieval accuracy (checks if expected documents are matched).
- **MRR (Mean Reciprocal Rank)**: Assesses query rank optimization.
- **Faithfulness (Groundedness)**: Analyzes generated text to detect hallucinations by checking assertions against retrieved context paragraphs.
- **Answer Relevance**: Evaluates if the response addresses the prompt without straying or omitting key details.

---

## 📦 Backend Environment Checklist (`.env`)

To configure the backend server, create `backend/.env` with the following variables:

```ini
# Application Configurations
APP_NAME=AstraRAG
APP_VERSION=0.1.0
DEBUG=true
CORS_ORIGINS=["http://localhost:3000"]

# Database Configurations
DATABASE_URL=postgresql+asyncpg://astrarag:astrarag_secret@localhost:5432/astrarag
QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION=astrarag_chunks
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=astrarag_secret
REDIS_URL=redis://localhost:6379

# JWT Security Credentials
JWT_SECRET=your-super-secret-jwt-key-change-in-production
JWT_ALGORITHM=HS256
JWT_EXPIRATION_MINUTES=1440

# LLM & Resiliency Engine Credentials
GEMINI_API_KEY=AIzaSy...your-gemini-key...
GROQ_API_KEY=gsk_...your-groq-key...

# Primary Settings
LLM_PROVIDER=gemini                     # "gemini" or "groq"
LLM_MODEL=gemini-3-flash-preview
GROQ_MODEL=llama-3.3-70b-versatile
EMBEDDING_MODEL=gemini-embedding-2
EMBEDDING_DIMENSION=3072
```

---

## 🛠️ API Routes Reference

### Authentication Routing (`/api/v1/auth`)
- `POST /register`: Accepts `{email, password, tenant_name}`. Creates tenant profile, assigns user as `admin` role, and issues JWT token.
- `POST /login`: Validates user details and returns active tenant UUID + bearer access token.

### Chat & Agent Routing (`/api/v1/chat`)
- `POST /query`: Triggers full agent orchestration. Returns complete text answer, detailed agent execution latency traces, and citations.
- `GET /stream`: Server-Sent Events (SSE) token generator. Delivers trace stats early, streams response, and outputs citations.

### Ingestion Routing (`/api/v1/documents`)
- `POST /upload`: Drag-and-drop file multi-part upload. Starts parsing, embedding, and Neo4j graph extraction tasks in background worker pools.
- `GET /`: Lists all workspace documents, chunk counts, parsing statuses, and size metadata.

### Evaluation Routing (`/api/v1/evaluation`)
- `POST /run`: Triggers the automated evaluation dataset. Scores MRR, ground accuracy, and hallucination rates in the background.
- `GET /history`: Returns a detailed logs database of past evaluation runs, showing system quality logs.
