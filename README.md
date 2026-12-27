# FinBase AI

**A financial support assistant that lets you check each answer against the original policy.**

[Live application](https://f-inabase-ai.vercel.app/) · [Interactive API](https://finabase-ai.onrender.com/docs) · [Service health](https://finabase-ai.onrender.com/api/health) · [Evaluation results](finbase-ai/evaluation/results/results.json)

FinBase AI answers questions about fixed deposits, UPI payments, credit cards, savings accounts, personal loans and KYC. It searches six supplied policy PDFs, applies the relevant conditions and links each cited passage to its page. When the documents do not support an answer, the assistant says so.

## Try a conversation

Open [FinBase AI](https://f-inabase-ai.vercel.app/) and send these messages **one at a time in the same chat**. The example shows how a change in repayment duration changes the answer.

| Your message | Expected behavior |
| --- | --- |
| What are the personal loan foreclosure charges? | Explain the initial restriction and the two fee periods. |
| What if I close it after 18 months? | Apply 3% of the outstanding principal. |
| What about after completing 24 months? | Apply the reduced charge of 1.5%. |
| Can I close it within three months by paying the fee? | Explain that full foreclosure is prohibited during the first six months. |
| What is the mortgage refinance rate? | Decline to quote a rate because the supplied policies do not cover it. |

Expand the foreclosure citation and select **View original PDF** to check [Section 6.2 on page 3](https://finabase-ai.onrender.com/api/documents/sample_5?pdf=true#page=3).

> This is a demonstration based on the supplied FinBase documents. Use sample questions and avoid entering account numbers, passwords, PINs, OTPs or identity documents.

## How it works

```mermaid
flowchart TD
    PDFs[Six policy PDFs] --> Extract[PyMuPDF extraction]
    Extract --> Chunks[Section-aware chunks with page references]
    Chunks --> Dense[MiniLM embeddings and FAISS]
    Chunks --> Sparse[BM25 keyword index]
    Chat[React chat] --> Query[FastAPI resolves the current topic]
    Query --> Dense
    Query --> Sparse
    Dense --> Rank[Reciprocal rank fusion and reranking]
    Sparse --> Rank
    Rank --> Check{Sufficient evidence?}
    Check -->|No| Stop[Clarify or abstain]
    Check -->|Yes| Generate[Groq generates a cited answer]
    Generate --> Validate[Check citations, figures and conditions]
    Validate -->|Pass| Answer[Answer with PDF links]
    Validate -->|Fail| Excerpt[Labelled source excerpts]
    Check -->|Multiple questions| Excerpt
```

| Component | Implementation and rationale |
| --- | --- |
| Document ingestion | PyMuPDF extracts policy text. The indexer preserves headings, table labels, section numbers and page ranges. Token-aware windows keep long passages within the embedding model's input limit. |
| Semantic search | `sentence-transformers/all-MiniLM-L6-v2` produces 384-dimensional vectors. FAISS searches normalized vectors by inner product, equivalent to cosine similarity. Exact search is practical for this corpus. |
| Keyword search | BM25 helps retrieve precise terms such as UPI, NOC and foreclosure. Reciprocal rank fusion combines the two rankings without comparing their raw scores directly. |
| Conversation context | The React client sends bounded history and source identifiers. FastAPI resolves follow-ups against indexed metadata, keeps the current question separate and handles product changes. |
| Generation | Groq runs `openai/gpt-oss-120b` for the reported benchmark. The prompt requests structured answers with evidence IDs. The server builds citations from indexed metadata. |
| Validation | The backend checks source IDs, numerical units and policy conditions. It distinguishes a disputed figure in a question from a figure asserted in the answer. |

The indexer persists document embeddings and rebuilds them when relevant inputs change. A chat request only requires encoding the query. The browser stores conversation history locally, so no server-side chat database is required.

### What users see

- **Generated answer** — a validated response with expandable citations, excerpts and PDF links.
- **Source excerpts** — labelled passages when generation is unavailable or validation fails. Multi-question requests can return separate passages for each question to conserve quota.
- **Clarification or abstention** — a request for missing context or an explanation that the knowledge base lacks sufficient evidence.

The interface also includes a searchable conversation history, a document browser, an evaluation dashboard and a dark theme.

## Evaluation

The [benchmark](finbase-ai/evaluation/dataset.json) contains **46 cases**. Eight were used for threshold tuning. The remaining 38 include 34 supported questions and four unsupported questions.

### Retrieval comparison

| Retriever | Hit@1 | Hit@3 | Hit@5 | MRR |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 67.65% | **100%** | **100%** | 0.8186 |
| Dense | 50.00% | 91.18% | 94.12% | 0.6985 |
| Hybrid | **88.24%** | 97.06% | **100%** | **0.9289** |

Hybrid search ranked the required evidence first for **30 of 34** supported questions. BM25 found all required evidence within three results, while hybrid search needed five for one case. The application uses hybrid retrieval because it placed the right evidence first most often.

Hit@k requires every annotated target to appear within the first *k* passages. Mean reciprocal rank (MRR) uses the rank at which all required targets have been found, with zero for misses.

### Answer and citation checks

| Metric | Final resumed benchmark |
| --- | ---: |
| Answer correctness heuristic | 34/34 |
| Exact citation match | 33/34 (97.06%) |
| Citation coverage | 34/34 |
| Groundedness heuristic | 34/34 |
| Numerical and conditional checks | 100% each on applicable cases |
| Correct abstentions | 4/4 |
| Mean hybrid retrieval time | 25.44 ms |
| Mean generation time | 845.18 ms |

Coverage checks whether the answer cites all expected locations. Exact match also requires the citation set to contain no additional locations. One response covered the expected evidence but did not match the annotated set exactly.

**Scope of these results.** The benchmark resumed after provider rate limits and reused 33 previously generated answers that passed revalidation. The final run generated the remaining answer. These are automated checks on a small dataset, not a fresh end-to-end run of every case on the latest model prompt. Four negative cases provide limited evidence about unseen questions.

The separate [conversation suite](finbase-ai/evaluation/conversations.json) exercises 53 requests, including 32 follow-ups. Offline checks passed for retrieval, expected sources, topic switches, session isolation and unsupported questions. Live generation for the full conversation suite remains unverified.

The latest local verification reported **186 backend tests and 18 frontend tests passing**. These include mocked provider failures and UI interactions. The [evaluation code](finbase-ai/backend/evaluate.py) and [scoring rules](finbase-ai/backend/scoring.py) document how the benchmark is calculated.

## Run locally

Use Python 3.11, Node.js 22.15+ or 24, npm and Git. The first run downloads the embedding model. A Groq API key enables generated responses. Leave the key empty to explore retrieval and citations using source excerpts.

The PowerShell commands below use the **Git repository root** for the virtual environment. The application itself is inside `finbase-ai/`.

### 1. Clone and install

```powershell
git clone https://github.com/OMPRAKASHKARRI/FInabase-ai.git
Set-Location FInabase-ai
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\finbase-ai\backend\requirements.txt
Set-Location .\finbase-ai\backend
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

For generated answers, set `GROQ_API_KEY` in `finbase-ai/backend/.env` using a [Groq API key](https://console.groq.com/keys). Keep this value out of Git and frontend variables.

### 2. Build the index and start FastAPI

Continue in the backend directory.

```powershell
$python = (Resolve-Path ..\..\.venv\Scripts\python.exe).Path
& $python indexer.py
& $python -m uvicorn main:app --reload --port 8000
```

Check [backend health](http://localhost:8000/api/health) and [API documentation](http://localhost:8000/docs). The health endpoint reports whether a key is configured. A successful chat with mode `rag` verifies live generation.

### 3. Start React

Open a second terminal at the Git repository root.

```powershell
Set-Location .\finbase-ai\frontend
npm.cmd ci
npm.cmd run dev
```

Open [localhost:5173](http://localhost:5173). If Vite selects another port, add the exact browser origin to `CORS_ORIGINS` and restart the backend.

### Docker Compose

With Docker running and the backend environment file created, run the following from the Git repository root.

```powershell
Set-Location .\finbase-ai
docker compose up --build
```

Compose starts FastAPI on port 8000 and the Vite development server on port 5173. A named volume stores the indexes.

## Configuration

Start from the [backend example](finbase-ai/backend/.env.example) and [frontend example](finbase-ai/frontend/.env.example).

| Variable | Default or example | Purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | Empty | Server-side credential for generation |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Generation model |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated frontend origins without trailing slashes |
| `TOP_K` | `5` | Maximum retrieved passages |
| `CANDIDATES` | `40` | Candidate depth per retriever |
| `RRF_K` | `20` | Rank fusion constant |
| `MIN_SCORE` | `0.40` | Minimum best dense similarity for the retrieval gate |
| `EVAL_INTERVAL_SECONDS` | `10` | Delay between live evaluation questions |
| `VITE_API_URL` | `http://localhost:8000` | Frontend only. Use the backend origin without `/api` or a trailing slash. |

## API

[Swagger UI](https://finabase-ai.onrender.com/docs) · [OpenAPI schema](https://finabase-ai.onrender.com/openapi.json)

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Model, index and generation configuration |
| GET | `/api/stats` | Document, page, chunk and vector counts |
| GET | `/api/documents` | Indexed knowledge base |
| GET | `/api/documents/{document_id}` | Document metadata or the original PDF with `?pdf=true` |
| POST | `/api/chat` | Answer a question with optional session and conversation context |
| GET | `/api/evaluation/results` | Latest saved evaluation report |

Try a local request in PowerShell.

```powershell
$reply = Invoke-RestMethod -Uri 'http://localhost:8000/api/chat' -Method Post -ContentType 'application/json' -Body '{"question":"What is the annual fee for the FinBase Luxe card?"}'
$reply | Select-Object mode, answer, response_time_ms
$reply.sources | Select-Object filename, section_number, page_number
```

Inspect `mode` along with the HTTP status. A successful HTTP request can return `rag`, `retrieval`, `clarification` or `abstention`. During a provider cooldown, a response may also include `retry_after` in seconds.

## Tests and reproducibility

From the repository root, after installing both sets of dependencies, run the backend and frontend checks.

```powershell
Set-Location .\finbase-ai\backend
$python = (Resolve-Path ..\..\.venv\Scripts\python.exe).Path
& $python -m pytest -q
Set-Location ..\frontend
node --test history.test.js app.test.js
npm.cmd run lint
npm.cmd run build
```

Run evaluation commands individually from `finbase-ai/backend` using the same PowerShell session. Back up [saved results](finbase-ai/evaluation/results/) before rerunning because the scripts write reports to that directory.

| Command | Purpose |
| --- | --- |
| `& $python evaluate.py` | Compare retrieval methods without generation |
| `& $python audit_evidence.py` | Inspect evidence selection before generation |
| `& $python conversations.py` | Run offline multi-turn retrieval checks |
| `& $python evaluate.py --generate` | Start a fresh live benchmark using Groq quota |
| `& $python evaluate.py --generate --resume` | Continue an interrupted run from its saved generation snapshot |
| `& $python conversations.py --generate` | Evaluate live conversational generation separately |

Run live suites sequentially and respect provider cooldowns. For an independent comparison after changing prompts, model or evaluation data, start a fresh benchmark.

## Deployment

| Service | Configuration for this repository |
| --- | --- |
| Render | Docker web service on `main`. Root directory `finbase-ai`, Dockerfile `backend/Dockerfile`, build context `.`, health check `/api/health`. Configure the Groq key and allowed frontend origins in Render. |
| Vercel | Vite project rooted at `finbase-ai/frontend`. Build with `npm run build`, publish `dist`, and set `VITE_API_URL=https://finabase-ai.onrender.com`. |

The deployed frontend origin is `https://f-inabase-ai.vercel.app`. Include it in the backend's `CORS_ORIGINS`. When deploying a fork, replace both service URLs with your own.

## Project guide

- [Document indexer](finbase-ai/backend/indexer.py) and [RAG pipeline](finbase-ai/backend/rag.py)
- [Conversation resolution](finbase-ai/backend/context.py), [evidence selection](finbase-ai/backend/evidence.py) and [financial validation](finbase-ai/backend/facts.py)
- [React client](finbase-ai/frontend/src/) and [FastAPI routes](finbase-ai/backend/main.py)
- [Architecture](finbase-ai/docs/ARCHITECTURE.md) · [Conversation memory](finbase-ai/docs/CONVERSATION_MEMORY.md) · [Testing guide](finbase-ai/docs/TESTING.md)

## Author

**Omprakash Karri** · [GitHub](https://github.com/OMPRAKASHKARRI) · [LinkedIn](https://www.linkedin.com/in/omprakash-karri/)
