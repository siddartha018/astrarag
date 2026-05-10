# AstraRAG Frontend

**Premium Enterprise Multi-Agent Dashboard (Next.js 15, TypeScript & Tailwind CSS)**

The AstraRAG frontend is a premium, high-fidelity administrative panel built on top of **Next.js 15** and **TypeScript**. It features animations, micro-interactions, responsive design systems, and real-time visualization dashboards.

---

## 📸 Key UI Dashboards & Modules

AstraRAG's user interface is partitioned into clean, highly responsive functional modules accessible via a persistent workspace sidebar:

```
frontend/
├── src/
│   ├── app/
│   │   ├── dashboard/         # Main workspace layout and pages
│   │   │   ├── chat/          # Orchestrator streaming chat room & visual trace explorer
│   │   │   ├── documents/     # Ingestion logs, drag-and-drop parser upload
│   │   │   ├── evaluation/    # Metric logs, automated run trigger dashboards
│   │   │   ├── graph/         # Interactive Neo4j knowledge graph viewer
│   │   │   ├── layout.tsx     # Workspace shells, tenant switchers, status headers
│   │   │   └── page.tsx       # System summaries, latency logs, index gauges
│   │   ├── login/             # Clean tenant login portal
│   │   ├── register/          # Multi-tenant register and setup wizard
│   │   ├── globals.css        # Tailwind core design system configuration
│   │   ├── layout.tsx         # Root layout configuring styling & fonts
│   │   └── page.tsx           # Security router
│   ├── lib/                   # Utility helpers
│   │   └── api.ts             # Auth headers interceptor and API gateway endpoints
│   ├── store/                 # Zustand global client-side state managers
│   │   ├── authStore.ts       # Tenant authentication, credentials, and tokens
│   │   └── chatStore.ts       # Streaming message state, traces, citations, and channels
│   └── types/                 # Type declaration files for clean compiling
```

---

## 🎨 Visual Aesthetics & Component Features

AstraRAG's UI uses advanced design principles to deliver a polished experience:

- **Rich Palette**: Deep, curated slate color configurations, glowing teal accent borders, and dynamic dark-mode surfaces. No basic solid colors.
- **Glassmorphic Panels**: Sleek transparent background panels with high blur values (`backdrop-blur-md`) and light, clean borders.
- **Micro-Animations**: Hover-scaling cards, active button feedback, glowing processing loaders, and responsive sliding sidebars.
- **Google Fonts Typography**: Using the premium **Inter** typeface for layout readability and clean geometric styles.

---

## ⚡ Client Features Details

### 1. Agentic Chat & Streaming Trace Explorer (`/dashboard/chat`)
- **Token-by-Token Streaming**: Integrates native browser EventSource readers to parse FastAPI's Server-Sent Events (SSE). Streams tokens in real-time.
- **Interactive Tracing Visualizer**: Displays a visual breakdown of how the Multi-Agent system orchestrated the query. Renders timelines, indicating exactly which agents ran (e.g., Vector Retrieval, SQL Analysis, Neo4j Graph Lookup) and how many milliseconds each step consumed.
- **Citation Card Drawers**: Interactive drawers presenting matching passages and text snippets, complete with relevance scoring indicators and source document names.

### 2. Document workspace Manager (`/dashboard/documents`)
- **Drag-and-Drop Ingestion**: Interactive area for drag-and-drop file upload. Shows upload progress bars.
- **Real-time Status Trackers**: Displays document status updates (`queued`, `parsing`, `indexing`, `ready`, `failed`).
- **Granular Chunk Logs**: Allows administrators to inspect generated text chunks, view extracted dense embedding vectors (3072 dims), and verify metadata tags.

### 3. Interactive Graph Visualization (`/dashboard/graph`)
- **Entity Connection Maps**: Renders knowledge graph relationships extracted from Neo4j in an interactive canvas.
- **Node Classification styling**: Styles node colors dynamically according to entity classes (e.g., Organizations as blue, Persons as purple, Products as orange).
- **Interactive Inspection**: Allows users to click on any node to slide open its properties drawer, showing matching source files and metadata summaries.

### 4. Telemetry Evaluation Hub (`/dashboard/evaluation`)
- **Trigger evaluations**: Trigger system runs against the evaluation suite from the UI in a single click.
- **Performance Gauges**: Renders interactive graphs illustrating historical Faithfulness (Hallucination) levels, Relevance ratings, and Recall accuracy.
- **Relational Tables**: Compares the metrics and generation times of Naive RAG, Hybrid RAG, and Multi-Agent Graph RAG queries side-by-side.

---

## 💾 Global State Managers (Zustand)

The frontend avoids unnecessary prop-drilling or component re-renders by centralizing client state in lightweight **Zustand** stores:

### Auth Store (`src/store/authStore.ts`)
```typescript
interface AuthState {
  token: string | null;
  user: User | null;
  tenantId: string | null;
  login: (token: string, user: User, tenantId: string) => void;
  logout: () => void;
}
```
Manages active JSON Web Token sessions, persist keys securely in localStorage, and configures outgoing Authorization request headers dynamically.

### Chat Store (`src/store/chatStore.ts`)
```typescript
interface ChatState {
  conversations: Conversation[];
  messages: Record<string, Message[]>;
  currentConversationId: string | null;
  streamingText: string;
  activeTrace: Trace | null;
  citations: Citation[];
  // Actions...
}
```
Manages historical chat exchanges, captures real-time token events, updates trace components, and populates citation models cleanly on completion.

---

## ⚙️ Development Instructions

To start the frontend dashboard locally, ensure the FastAPI backend gateway is running, and then run:

### 1. Install Project Packages
```bash
cd frontend
npm install
```

### 2. Launch local Development Server
```bash
npm run dev
```

The app will compile and host the interface at [**http://localhost:3000**](http://localhost:3000).

### 3. Build Production Bundle
To compile production assets and verify type integrity:
```bash
npm run build
npm run start
```
